"""Catches the mistakes that would otherwise appear only at deployment time."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent
RESOURCES = sorted((ROOT / "resources").glob("*.yml"))


def resources(file: Path) -> dict:
    """Resources of a file, whether they are shared or declared for one target only."""
    content = yaml.safe_load(file.read_text())
    if "resources" in content:
        return content["resources"]
    return next(iter(content["targets"].values()))["resources"]


def notebook_tasks():
    for file in RESOURCES:
        for job in resources(file).get("jobs", {}).values():
            for task in job["tasks"]:
                if "notebook_task" in task:
                    yield pytest.param(task["notebook_task"]["notebook_path"], id=task["task_key"])


@pytest.mark.parametrize("file", RESOURCES, ids=lambda f: f.name)
def test_resource_files_are_valid_yaml(file):
    assert resources(file)


@pytest.mark.parametrize("path", list(notebook_tasks()))
def test_every_task_points_to_an_existing_notebook(path):
    assert (ROOT / "resources" / path).resolve().is_file()


def test_task_dependencies_exist():
    for file in RESOURCES:
        for job in resources(file).get("jobs", {}).values():
            keys = {t["task_key"] for t in job["tasks"]}
            for task in job["tasks"]:
                assert {d["task_key"] for d in task.get("depends_on", [])} <= keys


def test_resource_keys_are_unique_across_types():
    keys = [k for f in RESOURCES for kind in resources(f).values() for k in kind]
    assert len(keys) == len(set(keys))


def test_the_lab_never_reaches_production():
    content = yaml.safe_load((ROOT / "resources" / "lab.job.yml").read_text())
    assert set(content["targets"]) == {"dev"}


def test_every_production_job_names_its_owner():
    """Otherwise the deployment from GitHub tries to change the owner, and fails."""
    prod = yaml.safe_load((ROOT / "databricks.yml").read_text())["targets"]["prod"]["resources"]
    shared = [f for f in RESOURCES if "resources" in yaml.safe_load(f.read_text())]
    for kind in ("jobs", "pipelines", "sql_warehouses"):
        declared = {key for f in shared for key in resources(f).get(kind, {})}
        assert set(prod[kind]) == declared
        assert all(r["permissions"][0]["level"] == "IS_OWNER" for r in prod[kind].values())


def test_production_never_stops_at_a_fixed_month():
    """A fixed last month would let the monthly job succeed forever without loading anything new."""
    prod = yaml.safe_load((ROOT / "databricks.yml").read_text())["targets"]["prod"]
    assert prod["variables"]["months"].endswith(":now")


def test_the_dashboard_file_matches_the_script_that_builds_it():
    import json
    import sys

    sys.path.append(str(ROOT / "scripts"))
    from build_dashboard import build

    assert json.loads((ROOT / "dashboards" / "taxi.lvdash.json").read_text()) == build()
