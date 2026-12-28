"""Summarise the last run of a job: one line per task attempt, with the first lines of any error.

Usage: python scripts/run_report.py taxi-lakehouse [dev|prod]
"""

import json
import re
import subprocess
import sys


def cli(*args: str) -> dict | list:
    done = subprocess.run(["databricks", *args, "-o", "json"], capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stderr)
    return json.loads(done.stdout)


def main() -> None:
    wanted, target = sys.argv[1], (sys.argv[2:] or ["dev"])[0]
    # In dev, the bundle adds a prefix such as "[dev your_name] " to every name.
    names = {j["settings"]["name"]: j for j in cli("jobs", "list")}
    jobs = [j for n, j in names.items() if n.endswith(wanted) and (n == wanted) == (target == "prod")]
    if not jobs:
        sys.exit(f"No {target} job named {wanted}")
    last = cli("jobs", "list-runs", "--job-id", str(jobs[0]["job_id"]), "--limit", "1")[0]
    run = cli("jobs", "get-run", str(last["run_id"]))
    state = run["state"]
    print(jobs[0]["settings"]["name"], state.get("result_state", state["life_cycle_state"]))
    for task in sorted(run["tasks"], key=lambda t: t.get("start_time", 0)):
        state = task["state"]
        seconds = (task.get("end_time", 0) - task.get("start_time", 0)) / 1000
        result = state.get("result_state", state["life_cycle_state"])
        print(f"  {task['task_key']:20} attempt {task.get('attempt_number', 0)}  {result:22} {max(seconds, 0):6.0f} s")
        if result == "FAILED":
            output = cli("jobs", "get-run-output", str(task["run_id"]))
            error = re.sub(r"\x1b\[[0-9;]*m", "", output.get("error", ""))
            print("    " + "\n    ".join(error.splitlines()[:6])[:900])


if __name__ == "__main__":
    main()
