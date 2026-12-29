# 005 - Refuse a Study with a Capital That Is Not Positive

- **Status:** done
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-29
- **Related:** `fbf-cli` D009

## Motivation

A definition with an initial wealth of 0 or less is accepted by `POST /estimates` and `POST /runs`. The run
then fails in its worker; with -5, the error is `initial_wealth must be positive`. Reproduced on 2026-12-29. Such a run can
be resumed, and fails again. `fbf-cli` checks the capital itself; another client would not.

## Proposal

Check it where the study is opened, best in `StudyDefinition` or `open_study` of Core, so that the service
answers 400 or 422 before it stores anything.

## Tests

0 and a negative value in both routes, and no run is stored.

## Acceptance criteria

- [x] No run is created for a capital that is not above 0.

## Resolution

`StudyDefinition` of Core refuses it, so both routes answer 400 `invalid_definition` and store nothing.
