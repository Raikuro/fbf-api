# 007 - Review the Architecture and Its Weak Points

- **Status:** proposed
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-31
- **Related:** `fbf-core` 048, `ARCHITECTURE.md`, D002, D003

## Motivation

The owner asked for it on 2026-12-31. These are places to look at, not confirmed defects.

## Proposal

Review the service against its invariants. Each confirmed weak point becomes a card or a decision. Start with:

- No route deletes a run, so the database only grows.
- There are no migrations: a change of the schema needs an empty database (`ARCHITECTURE.md`, section 4).
- The version of Core does not change during development, so a run does not notice that the code has changed (`HANDOFF.md`).
- The server and the supervisor outlive the program that started them. On 2026-12-31 two of them were still running
  eight hours after a test, with their worktree and their database already deleted.
- `create_app` in `app.py` holds every route: its complexity is 31.
- There is one supervisor and nothing starts it again if it dies.

## Acceptance criteria

- [ ] Each point above is confirmed with evidence, or discarded with the reason
- [ ] The review looked for other weak points in failures, concurrency, and limits
- [ ] Each confirmed one has a card or a decision
