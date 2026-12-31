# 010 - Run All the Batches with the Same Code of Core

- **Status:** discarded, see D002
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-31
- **Related:** 007, D002

## Motivation

A run compares only the version of Core, which is always `0.1.0.dev0` during development. If a run fails, Core is corrected,
and the run is resumed, its saved batches keep the old results and the others have the new ones. It ends `completed`
without a warning. Found by reading, not reproduced.

## Proposal

Save in the run a hash of the source files of Core, which takes 5 ms, and make the worker refuse another one. Trajectories
keep their comparison of outcomes, because otherwise every change of Core would block the old runs.

## Risks

It changes the schema, and there are no migrations.

## Acceptance criteria

- [ ] A worker with other code of Core fails the run and says why
- [ ] Trajectories of old runs still work when their outcomes are equal
