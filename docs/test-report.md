# Test report

State on 28 December 2026. Three lists: what was run and passed, what was measured, what was not verified.

## Run and passed

| What | Where | Result |
| --- | --- | --- |
| Unit tests, Delta included | GitHub Actions, every pull request | @@TESTS@@ passed |
| Download of 34 monthly files, then again | Production | 34 files the first time, 0 the second |
| Schema change of January 2025 | Dev, by hand and with the pipeline | Column added, nothing rescued |
| Hand-written layers against the pipeline | Dev, 12.6 million trips | 10 tables and the zone history identical |
| End-to-end checks | Production, 34 months | @@CHECKS@@ |
| Failure on purpose (rejection limit set to zero) | Dev | Only the 4 targeted checks out of 32 failed, the next tasks did not start |
| Repair of that run | Dev | Failed tasks and the next ones restarted, the pipeline did not |
| Rights | Dev and production | `taxi_analysts` can select from `gold` only, read in `information_schema` |
| Row filter and column mask | Dev | A user outside `taxi_engineers` sees Manhattan only, without the tips |
| Genie, "What is the average ticket in Manhattan?" | Dev | 22.87 USD, same as the control query |
| Documentation assistant | Dev | 7 right answers out of 8, right source 8 times out of 8 |

## Measured

@@MEASURES@@

## Not verified

- **Automatic deployment from GitHub.** The workflow is ready and skipped: it needs a service principal and a
  trust policy, created by an account administrator. Production was deployed by hand from `main`.
- **Rights with a second user.** They were read in the catalog, not tried by signing in as an analyst.
- **Start on file arrival.** The trigger is active in production, but no new file has arrived since. The first
  real test will be the publication of the next month.
- **Freshness alert.** Deployed, not yet triggered.
- **Cost.** The billing tables are closed to this user. The amounts must be read in the Azure portal.
- **Power BI.** Not connected.
