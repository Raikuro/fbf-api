# 016 - One Worker for Each Core, Not for Each Thread

- **Status:** proposed
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-31
- **Related:** D003, D010

## Motivation

By default the service starts one worker for each processor that the system shows, which on the computer of the owner is 16: 8 cores
with two threads each. Measured on 2026-12-31 (D010), 16 workers are not faster than 8 and use twice the memory:

| Study | 8 workers | 16 workers |
|---|---:|---:|
| `ern_grid`, 313,020 simulations | 3.8 s | 4.1 s |
| `ern_success_grid_2016`, 6,573,420 simulations | 43.3 s, 964 MiB | 42.3 s, 1,860 MiB |

## Proposal

Use the number of cores as the default of `max_workers`. First measure 10 and 12 workers, and find what limits 16: the cores
themselves, or the database.

## Risks

- A computer without two threads for each core must not change.
- The count of cores must respect the processors that the process may use.

## Acceptance criteria

- [ ] The largest study does not take more than 3 % longer with the new default
- [ ] The default is right with a limited set of processors
