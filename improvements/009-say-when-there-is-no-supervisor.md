# 009 - Say When There Is No Supervisor

- **Status:** proposed
- **Version:** unassigned
- **Priority:** high
- **Created:** 2026-12-31
- **Related:** 007, D003

## Motivation

If the supervisor dies during a run, nobody can see it. Reproduced on 2026-12-31 with SIGKILL: the run stayed `running`
with 2 of 7 batches, without workers and without an error, and `/health` answered as always. Closing its terminal does the
same. No result is lost: another supervisor finishes the run.

## Proposal

`/health` says whether some process holds the lock of the supervisor, which `pg_locks` shows. `fbf-cli` and `fbf-ui` then
say that no supervisor is running, next to a run that has not ended. Handle SIGHUP as SIGTERM.

## Acceptance criteria

- [ ] `/health` says it, with and without a supervisor
- [ ] Both clients show it
- [ ] Automated test
