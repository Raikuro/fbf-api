# 014 - Clients Without Core

- **Status:** done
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

1. `POST /definitions` reads the content of a study as JSON, with the capital, and returns its definition, its hash, the number of
   configurations, and the study with its defaults written. It can put the rates of a search, which today are in both clients.
   `/runs` and `/estimates` stay as they are. `GET /runs/{uuid}/study` gives the study of a run, for the exported YAML.
2. `fbf compare` orders the figures that the service gives, without the comparator of Core, which then has no use.
3. The clients read the YAML, send it, and no longer install Core. The UI shows the version of Core of the service.
4. Then `fbf-api` is the only user of Core, and both can share one repository with two packages, so that one change does not need
   two repositories. The tests of Core still run without Docker. It changes the repositories in GitHub: ask the owner before. Not done: the question is in `fbf-core/HANDOFF.md`.

## Risks

- Loading a study in the form would need the service running, and an invalid study would be refused only after contacting it.
- YAML values without a form in JSON, such as dates, need a rule.
- Joining the repositories must keep the history of both.

## Acceptance criteria

- [x] The clients do not install `fbf-core`, and read every shipped study with an equal definition
- [x] The form loads, edits, and exports as today with the service running, and says so when it is stopped
- [x] A decision records the order and why one package was rejected
