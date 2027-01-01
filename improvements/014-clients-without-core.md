# 014 - Clients Without Core

- **Status:** approved
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-31
- **Related:** `fbf-core` 054, 015

## Motivation

The owner asked on 2026-12-31 whether `fbf-core` and `fbf-api` should be one repository. The first step is to know whether the clients need
Core. They use it to check a study, write its definition, count its configurations, rank strategies (CLI), and show its version (UI).
The review of 054 found no use that HTTP cannot carry.

Today each client interprets a study with its own installed Core, which may differ from the one that runs it, and installs NumPy
and Numba, which it does not use.

## Proposal

1. `POST /runs` and `POST /estimates` accept the content of a study as JSON, with the capital, and `/estimates` returns its
   definition and the number of configurations. The form of the UI needs nothing else from Core: it already applies the edits itself.
2. A route that compares the configurations of a run, for `fbf compare`.
3. The 101 rates of a search are in `optimize_command.py:16` of the CLI and `optimization_service.py:135-137` of the UI: the service gives them.
4. The clients read the YAML, send it, and no longer install Core.
5. Then `fbf-api` is the only user of Core, and both can share one repository with two packages, so that one change does not need
   two repositories. The tests of Core still run without Docker.

## Risks

- Loading a study in the form would need the service running, and an invalid study would be refused only after contacting it.
- YAML values without a form in JSON, such as dates, need a rule.
- Joining the repositories must keep the history of both.

## Acceptance criteria

- [ ] The clients do not install `fbf-core`, and read every shipped study with an equal definition
- [ ] The form loads, edits, and exports as today with the service running, and says so when it is stopped
- [ ] A decision records the order and why one package was rejected
