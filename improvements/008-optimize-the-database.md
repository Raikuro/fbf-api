# 008 - Optimize the Database

- **Status:** proposed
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
   5.9 s in the largest study (D002).
2. Let the owner delete a run and its outcomes. Today the database only grows (card 007).
3. Use binary `COPY`, about 15 % faster and with equal values.

## Discarded

- `double precision` for `final_wealth`: it saves 7 % of the space, and the sums would stop being exact (D002).
- No primary key: reading the outcomes and refusing a batch saved twice depend on it.

## Acceptance criteria

- [ ] The results of a completed run of the largest study are read in less than 0.1 s, and are equal to the current ones
- [ ] Deleting a run removes its outcomes, and is refused while the run is active
- [ ] Each change is measured with a database on disk
