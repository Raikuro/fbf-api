# 004 - Run Withdrawal-Rate Searches

- **Status:** proposed
- **Version:** unassigned
- **Priority:** high
- **Created:** 2026-12-29
- **Related:** fbf-cli improvement 008; fbf-ui improvement 007; fbf-core D045

## Motivation
The service runs only studies. `optimize` in `fbf-cli` and `/optimize` in `fbf-ui` search for a withdrawal
rate, which has no `StudyDefinition` and no memory estimate in Core. Both cards ask that their repository stop
running anything itself, and they cannot be finished without this.

## Proposal
Decide first how a search is described and identified, as the study definition does for a study. Then run it
with the same queue: Core already splits a search by cohorts, with every iteration of a cohort in one batch.

## Risks
A search takes longer than a study: a default one in `fbf-ui` takes about 70 seconds.

## Tests
A search through the API gives the same rates as Core.

## Acceptance criteria
- [ ] A search returns a UUID at once, and can be paused, cancelled, and resumed
- [ ] Decision recorded
- [ ] Automated test
