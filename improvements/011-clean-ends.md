# 011 - End the Supervisor and the Test Processes Cleanly

- **Status:** done
- **Version:** unassigned
- **Priority:** low
- **Created:** 2026-12-31
- **Related:** 007

## Motivation

- A SIGTERM during a query kills the supervisor without its normal end, because other threads do not block the signal
  (7 of 7 times with a query held by a lock). The harm is small: the next start returns the batches.
- The servers and supervisors that the tests start survive if pytest is killed. Two were still running after eight hours.

## Proposal

A signal handler that sets a flag, and in the tests a parent-death signal, as the workers have.

## Acceptance criteria

- [x] A SIGTERM during a query ends with `stopped` in the log
- [x] Killing pytest leaves no process

## Resolution

Handlers set a flag, so a signal waits for the query to end, and a second one ends the process at once. The processes of the
tests die with pytest, also after SIGKILL.
