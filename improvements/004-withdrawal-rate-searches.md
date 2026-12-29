# 004 - Run Withdrawal-Rate Searches

- **Status:** done
- **Version:** unassigned
- **Priority:** high
- **Created:** 2026-12-29
- **Related:** fbf-cli improvement 008; fbf-ui improvement 007; fbf-core D045

## Motivation
The service runs only studies. `optimize` in `fbf-cli` and `/optimize` in `fbf-ui` search for a withdrawal
rate, which has no `StudyDefinition` and no memory estimate in Core. Both cards ask that their repository stop
running anything itself, and they cannot be finished without this.

## Finding
Both clients look for one rate for all the cohorts: the highest with which a share of them succeeds. They try
rates between 0 and 10 %, and each attempt simulates every cohort, so such a search cannot be split by cohorts.
The search by cohort that Core splits (D045) is another one.

A study whose rates are 0, 0.001, ... 0.1 gives the same answer. It was compared with the `SWROptimizer` of Core
on 2026-12-29 in one process, for depletion and preservation, and targets of 95 % and 100 %. In the 11 cases
compared, both rates differed by less than the precision, and success never rose with the rate:

| Portfolio, horizon, precision | Simulations | Study | One search |
|---|---:|---:|---:|
| 75 %, 30 years, 0.001 | 211,999 | 16 s | 15 s |
| 50 %, 60 years, 0.001 | 175,639 | 14 s | 21 s |
| 75 %, 30 years, 0.0001 | 2,101,099 | 147 s | 19 s |

One study answers every target and gives the whole curve, while a search answers one target. The service also
divides a study among its workers.

## Proposal
A search is a study with an axis of withdrawal rates, so it needs no new kind of run: its definition, estimate,
queue, pause, and results exist. Add one answer: the highest rate of a run that reaches a target, for each
combination of its other parameters, calculated by Core from the successes of each rate. For a precision of
0.0001, the client sends a second study with the rates between the two of the first that surround the answer.

**Alternative:** a new kind of run, with its own definition, estimate, tables, and results.

## Risks
The rate is a multiple of the step, such as 0.043, and not a point of the bisection, such as 0.042969.

## Tests
A search through the API gives the same rates as `SWROptimizer`, within the precision.

## Acceptance criteria
- [x] A search returns a UUID at once, and can be paused, cancelled, and resumed
- [x] Decision recorded
- [x] Automated test

## Resolution
Approved by the owner on 2026-12-29 with a precision of 0.001, so there is no second study: D006.
