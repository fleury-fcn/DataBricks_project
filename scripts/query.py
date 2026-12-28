"""Run one SQL query on the project's SQL warehouse and print the result as a table.

Usage, from a terminal where the Databricks CLI is signed in:
    python scripts/query.py "SELECT count(*) FROM taxi_dev.gold.fact_trips"
"""

import json
import subprocess
import sys


def cli(*args: str) -> dict:
    done = subprocess.run(["databricks", *args, "-o", "json"], capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stderr)
    return json.loads(done.stdout)


def main() -> None:
    warehouses = [w for w in cli("warehouses", "list") if "taxi" in w["name"]]
    if not warehouses:
        sys.exit("No taxi warehouse: deploy the bundle first")
    body = {"warehouse_id": warehouses[0]["id"], "statement": sys.argv[1], "wait_timeout": "50s"}
    answer = cli("api", "post", "/api/2.0/sql/statements", "--json", json.dumps(body))
    while answer["status"]["state"] in ("PENDING", "RUNNING"):
        answer = cli("api", "get", f"/api/2.0/sql/statements/{answer['statement_id']}")
    if answer["status"]["state"] != "SUCCEEDED":
        sys.exit(answer["status"].get("error", {}).get("message", answer["status"]["state"]))
    header = [c["name"] for c in answer["manifest"]["schema"].get("columns", [])]
    lines = [header] + [
        ["" if v is None else str(v) for v in r] for r in answer.get("result", {}).get("data_array", [])
    ]
    widths = [max(len(line[i]) for line in lines) for i in range(len(header))]
    for line in lines:
        print("  ".join(value.ljust(width) for value, width in zip(line, widths, strict=True)).rstrip())


if __name__ == "__main__":
    main()
