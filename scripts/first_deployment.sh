#!/usr/bin/env bash
# First deployment of an environment, in the only order that works:
#   the catalog, then the pipeline that writes in it, then Genie, which refuses tables that do not exist.
# Usage, from the root of the repository: scripts/first_deployment.sh dev|prod
set -euo pipefail
target="${1:?give a target: dev or prod}"

echo "1. Catalog objects and source files"
databricks bundle deploy -t "$target" --select 'jobs.ingest'
databricks bundle run -t "$target" ingest

echo "2. Pipeline, checks and metric view"
databricks bundle deploy -t "$target" --select 'pipelines.medallion,jobs.lakehouse'
databricks bundle run -t "$target" lakehouse

echo "3. Everything else"
databricks bundle deploy -t "$target"
echo "Done. Next: databricks bundle run -t $target forecast"
