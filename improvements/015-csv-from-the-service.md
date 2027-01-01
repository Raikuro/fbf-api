# 015 - Write the CSV Export Once

- **Status:** in progress
- **Version:** unassigned
- **Priority:** low
- **Created:** 2026-12-31
- **Related:** `fbf-core` 054, 014

## Motivation

`fbf export` (`export_command.py:35-112`) and the package of the UI (`export_service.py:25-117`) write the same two CSV files with
separate code: columns, parameters, rounding, and the check of the count. Neither has the mean wealth or the drawdowns that `/results`
already gives, and adding them needs both changes.

Also, `MonthTrajectory`, `CohortTrajectory`, and `RunHighestRate` exist only to be copied field by field into an answer.

## Proposal

The service streams the summary and the simulations as CSV, and the clients save them. Build those answers once. About 90 lines
less in the clients and 45 in the service, and about 60 more in it.

## Risks

- An error after the stream starts must not look like a whole file.
- The bytes of an export must not change, except for columns that are added on purpose.

## Acceptance criteria

- [ ] Both clients give the same files as today, from one writer
- [ ] A stream that is cut is reported as an error
