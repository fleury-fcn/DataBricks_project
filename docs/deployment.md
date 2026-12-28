# Deployment

## By hand

From any terminal where the Databricks CLI is signed in, including the web terminal of the workspace:

```bash
git clone https://github.com/fleury-fcn/DataBricks_project && cd DataBricks_project
scripts/first_deployment.sh dev          # the first time only
databricks bundle run -t dev lab         # hand-written layers, dev only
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
done, once, by an administrator of the workspace who can also register applications in Microsoft Entra ID.

1. **Create the technical identity in Azure.** In the portal, *App registrations, New registration*, name it
   `github-deploy-taxi`, for this directory only. Note its application (client) ID and the directory (tenant) ID.
   Do not create any secret.
2. **Trust this repository only**, and only its `prod` environment. In the registration, *Certificates & secrets,
   Federated credentials, Add credential, GitHub Actions deploying Azure resources*. The subject must read:

   ```text
   repo:fleury-fcn@202216438/DataBricks_project@1436315253:environment:prod
   ```

   The numbers identify the owner and the repository. GitHub adds them for repositories created since 15 July
   2026, so that nobody can take over the name of a deleted repository.
3. **Let it into the workspace, with few rights.** Put the application ID in the `deployer` variable of the `prod`
   target, in `databricks.yml`, then run this once by hand:

   ```bash
   databricks service-principals create --application-id <APPLICATION_ID> --display-name github-deploy-taxi --active
   # the right to enter the workspace: without it, every call is refused
   databricks service-principals patch <NUMERIC_ID> --json '{
     "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
     "Operations": [{"op": "add", "path": "entitlements",
                     "value": [{"value": "workspace-access"}, {"value": "databricks-sql-access"}]}]}'
   databricks bundle deploy -t prod           # CAN_MANAGE on the resources and the folder of this bundle
   databricks bundle run -t prod governance   # read access to Gold
   ```

4. **In GitHub**, *Settings, Environments*, create `prod`, allow only the `main` branch, and add the secret
   `ALERT_EMAIL`. Then in *Settings, Secrets and variables, Actions, Variables*, add three **repository** variables:
   `DATABRICKS_HOST` (the workspace address), `AZURE_CLIENT_ID` and `AZURE_TENANT_ID`. Do not put them in the
   environment: GitHub reads the condition that skips the job before it opens the environment.

Databricks can also hold the trust itself, without Azure. That needs its account console, which refuses personal
Microsoft accounts such as a Gmail address. This is why the identity lives in Azure here.

None of this is a password. `ALERT_EMAIL` is a secret only to stay out of the public logs. GitHub proves its
identity with a signed token that lasts a few minutes, so there is nothing to store, renew or leak.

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
