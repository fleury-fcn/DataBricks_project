# Test report

State on 28 December 2026. Three lists: what was run and passed, what was measured, what was not verified.

## Run and passed

| What | Where | Result |
| --- | --- | --- |
| Unit tests, Delta included | GitHub Actions, every pull request | 98 passed |
| Download of 34 monthly files, then again | Production | 34 files the first time, 0 the second |
| Schema change of January 2025 | Dev, by hand and with the pipeline | Column added, nothing rescued |
| Hand-written layers against the pipeline | Dev, 12.6 million trips | 10 tables and the zone history identical |
| End-to-end checks | Production, 34 months | 306 passed out of 306 (9 checks per month) |
| Failure on purpose (rejection limit set to zero) | Dev | Only the 4 targeted checks out of 32 failed, the next tasks did not start |
| Repair of that run | Dev | Failed tasks and the next ones restarted, the pipeline did not |
| Whole monthly chain in one run: pipeline, checks, metric view, training, predictions, dashboard | Production, 34 months | Passed in 10 min 51 s, row counts unchanged, no failed check |
| Deployment by GitHub Actions after a merge into `main` | Production | Signed in without any stored secret, deployed by an identity that is not an administrator. The first two attempts failed: see [lesson 12](../lecons/12-deploiement.md) |
| Rights | Dev and production | `taxi_analysts` can select from `gold` only, read in `information_schema` |
| Row filter and column mask | Dev | A user outside `taxi_engineers` sees Manhattan only, without the tips |
| Genie, "What is the average ticket in Manhattan?" | Dev | 22.87 USD, same as the control query |
| Documentation assistant | Dev | 7 right answers out of 8, right source 8 times out of 8 |

## Measured

| Production, 34 months | Value |
| --- | ---: |
| Source rows | 127,837,815 (2.18 GB in 34 files) |
| Valid trips | 122,675,354 |
| Rows in quarantine | 5,162,459 (4.0 %) |
| Duplicates removed | 2 |
| Download | 1 min 33 s |
| Load into Bronze | 1 min 04 s |
| First full run of the pipeline | 7 min 45 s |
| Refresh of the pipeline after the correction of Silver | 3 min 13 s |
| Forecast error (WAPE), September and October 2026 | 14.7 %, against 17.7 % for the best simple forecast |

122,675,354 + 5,162,459 + 2 = 127,837,815: every source row is accounted for.

The model was trained twice in production on the same months: 14.68 %, then 14.63 %. A new training moves the
error by a few hundredths of a point, so a gap that small between two models proves nothing.

The dashboard shows where the model is weakest: it expects too many trips from 1 to 7 September 2026, up to
Labor Day. The public holidays are not among its inputs.

| Dev, 4 months | Value |
| --- | ---: |
| Liquid clustering on the zone, same query | 0.551 s, against 0.668 s on shuffled rows |
| Forecast error with 5 weeks of history | 17.0 %, against 16.5 % for the simple forecast: not promoted |

## Not verified

- **Rights with a second user.** They were read in the catalog, not tried by signing in as an analyst.
- **Start on file arrival.** The trigger is active in production, but no new file has arrived since. The first
  real test will be the publication of the next month.
- **Freshness alert.** Deployed, not yet triggered.
- **Cost.** The billing tables are closed to this user. The amounts must be read in the Azure portal.
- **Power BI.** Not connected.
