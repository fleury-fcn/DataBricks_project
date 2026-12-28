# Databricks notebook source
# MAGIC %md
# MAGIC # Step 15, option · Ask the documentation
# MAGIC A small assistant answers questions from the project's own documents and names its sources. Then it is
# MAGIC marked on questions whose answer is known.
# MAGIC
# MAGIC The passages and their vectors live in an ordinary Delta table, and the search is one SQL query. With a
# MAGIC few hundred passages this is enough, and nothing stays switched on. AI Search becomes useful with many
# MAGIC more passages, but its endpoint is billed all the time.

# COMMAND ----------

dbutils.widgets.text("catalog", "taxi_dev")
dbutils.widgets.text("embedding_model", "databricks-qwen3-embedding-0-6b")
dbutils.widgets.text("chat_model", "databricks-meta-llama-3-3-70b-instruct")

# COMMAND ----------

import glob
import os
import sys

sys.path.append(os.path.abspath("../src"))

from taxi.config import Lakehouse
from taxi.rag import split_markdown

lake = Lakehouse(dbutils.widgets.get("catalog"))
EMBEDDING, CHAT = dbutils.widgets.get("embedding_model"), dbutils.widgets.get("chat_model")
PASSAGES = f"{lake.ml}.doc_passages"

# COMMAND ----------

# The documents are in English and in French, so the embedding model must handle several languages.
passages = []
for path in sorted(glob.glob("../docs/*.md") + glob.glob("../lecons/*.md")):
    with open(path, encoding="utf-8") as file:
        passages += split_markdown(os.path.relpath(path, ".."), file.read())
spark.createDataFrame(passages, "source STRING, title STRING, text STRING").createOrReplaceTempView("passages")

spark.sql(f"""
CREATE OR REPLACE TABLE {PASSAGES} COMMENT 'Project documentation cut into passages, with their vectors' AS
SELECT source, title, text, ai_query('{EMBEDDING}', title || '\n' || text) AS vector FROM passages
""")
print(f"{len(passages)} passages")

# COMMAND ----------

# The question is a parameter, never pasted into the query: a quote inside it can do no harm.
ANSWER = f"""
WITH q AS (SELECT :question AS question, ai_query('{EMBEDDING}', :question) AS vector),
best AS (
  SELECT p.source, p.title, p.text,
         aggregate(zip_with(p.vector, q.vector, (a, b) -> double(a * b)), 0D, (s, x) -> s + x)
           / (sqrt(aggregate(transform(p.vector, a -> double(a * a)), 0D, (s, x) -> s + x))
            * sqrt(aggregate(transform(q.vector, b -> double(b * b)), 0D, (s, x) -> s + x))) AS similarity
  FROM {PASSAGES} p CROSS JOIN q ORDER BY similarity DESC LIMIT 5
),
context AS (
  SELECT array_join(collect_list('[' || source || '] ' || title || '\n' || text), '\n\n') AS text,
         collect_set(source) AS sources
  FROM best
)
SELECT ai_query('{CHAT}',
  'Answer the question in two sentences at most, in the language of the question, using only the passages. '
  || 'End with the file name in brackets. If the passages do not contain the answer, reply exactly: '
  || 'I do not know.\n\nPassages:\n' || context.text || '\n\nQuestion: ' || q.question) AS answer,
  context.sources AS sources
FROM context CROSS JOIN q"""


def ask(question: str):
    return spark.sql(ANSWER, args={"question": question}).first()


print(ask("Pourquoi les vitesses impossibles sont-elles rejetées ?"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Marking
# MAGIC Each question has words that a right answer must contain, and the file it must come from. The last two
# MAGIC questions have no answer in the documents: a good assistant says so instead of inventing.

# COMMAND ----------

UNKNOWN = "i do not know"
EXAM = [
    ("Above which average speed is a trip rejected?", ["80"], "quality-rules.md"),
    ("On which date did the congestion charge start?", ["5", "2025"], None),
    ("Which zone receives trips whose location is unknown?", ["264"], None),
    ("Pourquoi utilise-t-on une médiane exacte ?", ["ordre"], "08-gold.md"),
    ("Why do we download files without compression?", ["size"], "03-ingestion.md"),
    ("After how many days without new data does the alert fire?", ["100"], "14-restitution.md"),
    ("What is the phone number of the TLC?", [UNKNOWN], None),
    ("How many yellow taxis drive in Paris?", [UNKNOWN], None),
]
rows = []
for question, words, source in EXAM:
    result = ask(question)
    answer = result.answer.lower()
    rows.append(
        (
            question,
            result.answer,
            all(word in answer for word in words),
            source is None or any(s.endswith(source) for s in result.sources),
        )
    )
exam = spark.createDataFrame(rows, "question STRING, answer STRING, right_answer BOOLEAN, right_source BOOLEAN")
exam.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{lake.ml}.doc_assistant_exam")
display(exam)
right = sum(r[2] for r in rows)
print(f"{right} right answers out of {len(rows)}, right source {sum(r[3] for r in rows)} times out of {len(rows)}")
assert right >= 6, "Below the pass mark of 6 out of 8"
