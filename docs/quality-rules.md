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

## Rows kept and only counted

| Warning | Share | Why the row is kept |
| --- | ---: | --- |
| `known_passengers` | 10.9 % | The number of passengers is typed by the driver. The rest of the row is valid |
| `known_zones` | 0.95 % | The trip exists, only its place is unknown. It goes to zone 264 |

## What these rules do not solve

- **Corrected trips.** When a trip has a negative twin, the negative row goes to quarantine but the original
  stays. Revenue is therefore slightly overstated, by at most the amount of those trips.
- **Cash tips** are never recorded. Tip rates cover card payments only.
- **Thresholds are choices.** A real 3 h 10 trip to a distant airport is rejected. It can be found in
  `silver.trips_quarantine`.

## Alert threshold

The job stops when more than 10 % of a month goes to quarantine. The four months measured are between 3.1 %
and 4.4 %.
