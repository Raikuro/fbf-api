# 003 - Limit the Configurations of a Study

- **Status:** done
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-29
- **Related:** D005; fbf-core D046

## Motivation
The server opens a study to validate it, and Core then builds every configuration, which is one combination of
its parameters. Nothing limits them before that. So a mistake in a study can leave the computer without memory
and end the server. The runs continue, because the supervisor is another process.

A configuration is not a simulation: a study has one simulation for each configuration and cohort. Measured on
2026-12-29, with 1,739 cohorts:

| Study | Configurations | Simulations | Memory to open it |
|---|---:|---:|---:|
| Every other study of `fbf-core` and `fbf-cli` | 1 to 450 | up to 782,550 | - |
| `ern_success_grid_2016`, the largest | 3,780 | 6,573,420 | 6 MiB |
| The same with more withdrawal rates | 25,200 | 43,822,800 | 21 MiB |
| The same with more withdrawal rates | 252,000 | 438,228,000 | 194 MiB |
| A mistake, from a definition of 54 KB | 11 million | - | more than 3 GiB |

## Proposal
Count the configurations without building them, in Core, and refuse a study above a limit with 422. The error
gives the number and the limit. The limit is a setting, `FBF_API_MAX_CONFIGURATIONS`, of 100,000 by default:
26 times the largest study. With 1,739 cohorts that is 174 million simulations, about 20 GB in the database
(D002), so no real study comes near it. Simulations are not limited.

## Risks
A limit that is too low would refuse a study that can run. The setting raises it.

## Tests
- A definition over the limit is refused at once and without using much memory.
- Every shipped study is accepted with the default limit.

## Acceptance criteria
- [x] A definition of 1 MiB cannot make the server use more than a fixed amount of memory
- [x] Every shipped study of `fbf-core` and `fbf-cli` is accepted
- [x] Automated test

## Resolution
Approved by the owner on 2026-12-29 with a limit of 10,000, in a configuration file: D007 and D008. Core also
limits the size of the parameters.
