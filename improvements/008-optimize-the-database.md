# 008 - Optimize the Database

- **Status:** done
- **Version:** unassigned
- **Priority:** low
- **Created:** 2026-12-31
- **Related:** D001, D002, `fbf-core` 047

## Motivation

The owner asked for it on 2026-12-31. The database is not what limits a run: saving takes about 3 % of the time of a batch of
`ern_grid`, and less than 1 % with `ern_part52`. Do `fbf-core` 047 first.

Measured on 2026-12-31 with 400,000 artificial outcomes, in a temporary server with its data in memory and without `fsync`,
so a real disk is slower:

| Way to store | Save | Table and index |
|---|---:|---:|
| Now: text `COPY`, `numeric` | 0.65 s | 41 MB |
| Text `COPY`, without the primary key | 0.42 s | 29 MB |
| Binary `COPY`, `numeric` | 0.56 s | 41 MB |
| Binary `COPY`, `double precision` | 0.48 s | 38 MB |

More `work_mem` did not make the summary of the results faster.

## Proposal

In this order:

1. Save the summary of each configuration when the run is completed. It is calculated again on each request, and takes
   5.9 s in the largest study (D002). It adds little: one row for each configuration, 600 kB for the 3,780 of that study
   (measured on 2026-12-31), next to about 700 MB of outcomes.
2. Let the owner delete a run and its outcomes. Today the database only grows (card 007), and the only way to clean it is
   to delete the whole volume or write SQL by hand.

## Discarded

- Binary `COPY`: it saves 15 % of the time to save, which is at most 3 % of a batch, so less than 0.5 % of a run.
- `double precision` for `final_wealth`: it saves 7 % of the space, and the sums would stop being exact (D002).
- No primary key: reading the outcomes and refusing a batch saved twice depend on it.

## Acceptance criteria

- [x] The results of a completed run of the largest study are read in less than 0.1 s, and are equal to the current ones
- [x] Deleting a run removes its outcomes, and is refused while the run is active
- [x] Each change is measured with a database on disk

## Resolution

Done on 2026-12-31, and described in D002. Measured with the largest study, 6,573,420 simulations, and PostgreSQL on disk:

| | Before | Now |
|---|---:|---:|
| Results of the completed run | 6.08 s | 0.04 s |
| Highest rates | not measured | 0.04 s |

The answers are equal. Until the last worker saves the summary, 6.7 s after the end of that run, they are calculated as
before. Deleting that run took 2.9 s.
