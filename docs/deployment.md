# Deployment

## By hand

From any terminal where the Databricks CLI is signed in, including the web terminal of the workspace:

```bash
git clone https://github.com/fleury-fcn/DataBricks_project && cd DataBricks_project
scripts/first_deployment.sh dev          # the first time only
databricks bundle run -t dev lab         # hand-written layers, dev only
databricks bundle run -t dev forecast    # model and predictions
python scripts/create_groups.py          # once per account
databricks bundle run -t dev governance  # rights
```

The first deployment has an order of its own. The pipeline needs a catalog that the first job creates, and
Genie refuses tables that do not exist yet. The script takes care of it. In dev, `lakehouse` also compares its
tables with the lab: on a new environment, run `lab` before it, or accept that this last task fails once.

Later, one command is enough: `databricks bundle deploy -t dev`.

For production, replace `dev` with `prod`. There is no lab in production.

## Automatically, from GitHub

`.github/workflows/deploy.yml` deploys production after each merge into `main`. It is skipped until this setup is
done. It needs an account administrator, once.

1. **Create a service principal**, the technical identity that deploys. In the workspace: *Settings, Identity
   and access, Service principals, Add*. Note its application ID and its numeric ID.
2. **Give it the rights it needs**: use of the workspace, ownership or `ALL PRIVILEGES` on the catalog
   `taxi_prod`, and *Can manage* on the production jobs and pipeline.
3. **Trust this repository only**, and only its `prod` environment:

   ```bash
   databricks account service-principal-federation-policy create <NUMERIC_ID> --json '{
     "oidc_policy": {
       "issuer": "https://token.actions.githubusercontent.com",
       "audiences": ["<DATABRICKS_ACCOUNT_ID>"],
       "subject": "repo:fleury-fcn@202216438/DataBricks_project@1436315253:environment:prod"
     }
   }'
   ```

   The numbers identify the owner and the repository. GitHub adds them for repositories created since 15 July
   2026, so that nobody can take over the name of a deleted repository.
4. **In GitHub**, *Settings, Environments*, create `prod`. In *Settings, Secrets and variables, Actions,
   Variables*, add `DATABRICKS_HOST` (the workspace address), `DATABRICKS_CLIENT_ID` (the application ID) and
   `ALERT_EMAIL`.

None of these values is a secret. GitHub proves its identity with a signed token that lasts a few minutes, so
there is no password to store, renew or leak.

## After a change of quality rules

Silver keeps the rows accepted by the old rules. Rebuild it from Bronze:

```bash
databricks bundle run -t prod medallion --full-refresh 'taxi_prod.silver.trips taxi_prod.silver.trips_quarantine'
databricks bundle run -t prod lakehouse
```

Do not stop after the first command: it rebuilds only the tables it names, and Gold still shows the old rows.
We made that mistake, and the checks stopped the job with 46 failures out of 306.

## Going back

Code: revert the commit and deploy again. Data: `RESTORE TABLE ... TO VERSION AS OF ...`, or rebuild from Bronze.
