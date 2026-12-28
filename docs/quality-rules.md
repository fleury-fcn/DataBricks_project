# Quality rules and their reasons

Every threshold comes from a measure on 13,030,004 source rows: January, February and March 2024, and
January 2025. The measures are produced by `notebooks/04_explore.py` and saved in `ops.source_profile`.

## Rows sent to quarantine

| Rule | Condition of a good row | Rows that break it | Share | Why it matters |
| --- | --- | ---: | ---: | --- |
| `positive_distance` | `trip_distance_mi > 0` | 306,657 | 2.35 % | No distance means no trip that can be analysed |
| `non_negative_total` | `total_amount >= 0` | 178,932 | 1.37 % | 88 % have an identical trip with the opposite amount: these are corrections, not trips |
| `plausible_duration` | `trip_duration_min <= 180` | 7,480 | 0.06 % | Mostly meters left on: 4,895 of the trips over 3 h last more than 23 h |
| `dropoff_after_pickup` | `dropoff_at > pickup_at` | 4,852 | 0.04 % | Impossible |
| `plausible_speed` | at most 80 mph on average | about 4,300 | 0.03 % | One row claims 312,722 miles |
| `pickup_in_file_month` | pickup in the month of the file | 78 | 0.001 % | Wrong clock, some dates are years away |

A row may break several rules. It is stored once, with all the reasons.

### Two rules were added after the exploration

The first four rules looked sufficient. Then we compared the averages with and without the extreme rows:

| Average | With the extreme rows | Without them |
| --- | ---: | ---: |
| Distance | 4.64 miles | 3.26 miles |
| Duration | 15.97 min | 15.29 min |

4,233 rows out of 12.5 million were enough to inflate the average distance by 42 %. A small share of bad rows
can do a lot of harm to an average, so the share alone is not a good reason to ignore them.

### One million real trips, almost lost

The four sample months did not show it. On the full history, `dropoff_after_pickup` rejected 0.81 % of the rows
instead of 0.04 %. Looking at the vendors gave the answer:

| Vendor | Rows, January 2024 to October 2026 | Dropoff equal to pickup |
| --- | ---: | ---: |
| 2 · Curb Mobility | 100,483,111 | 2,333 |
| 1 · Creative Mobile Technologies | 26,254,603 | 22,612 |
| 7 · Helix | 1,004,690 | **1,004,690** |
| 6 · Myle Technologies | 95,411 | 52 |

Every trip of vendor 7, since its first ones in December 2024, repeats the pickup time as dropoff time. Yet the
distances (2.7 miles on average) and the amounts (26.52 USD) are ordinary. These are real trips with a missing
time, not wrong trips.

What we changed:

- Their duration is now unknown (`duration_is_known = false`) and the trips are kept. Averages of duration and
  speed ignore them, all other indicators include them.
- Without a duration, the speed cannot be checked. A limit of 100 miles on the distance replaces it.
- The check `no_vendor_mostly_rejected` fails when more than half of the rows of one vendor are rejected in a
  month. The global limit of 10 % had not reacted: the rejected share had only moved from 4 % to 7 %.

The same defect from another vendor is still rejected, because it is rare there and looks like an error.

## Rows kept and only counted

| Warning | Share | Why the row is kept |
| --- | ---: | --- |
| `known_passengers` | 10.9 % | The number of passengers is typed by the driver. The rest of the row is valid |
| `known_duration` | 0.79 % | Vendor 7 does not send the dropoff time, on the full history |
| `known_zones` | 0.95 % | The trip exists, only its place is unknown. It goes to zone 264 |

## What these rules do not solve

- **Corrected trips.** When a trip has a negative twin, the negative row goes to quarantine but the original
  stays. Revenue is therefore slightly overstated, by at most the amount of those trips.
- **Cash tips** are never recorded. Tip rates cover card payments only.
- **Thresholds are choices.** A real 3 h 10 trip to a distant airport is rejected. It can be found in
  `silver.trips_quarantine`.

## Alert threshold

The job stops when more than 10 % of a month goes to quarantine, or more than half of the rows of one vendor.
Vendors with fewer than 1,000 rows in the month are ignored: a share of almost nothing means nothing.
The four sample months are between 3.2 % and 4.4 %.
