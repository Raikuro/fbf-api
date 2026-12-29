# 003 - Limit the Configurations of a Study

- **Status:** proposed
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-29
- **Related:** D005; fbf-core D046

## Motivation
The server opens a study to validate it, and Core then builds every combination of its parameters. Nothing
limits them before that. Measured on 2026-12-29: 450,000 combinations take 0.9 seconds and 221 MiB, and
11 million, from a definition of 54 KB, use more than 3 GiB. The largest article study has 3,780.
So a mistake in a study can leave the computer without memory and end the server. The runs continue,
because the supervisor is another process.

## Proposal
Count the combinations without building them, in Core, and refuse a study above a limit with 422.

## Risks
A limit that is too low would refuse a study that can run.

## Tests
A definition over the limit is refused at once and without using much memory.

## Acceptance criteria
- [ ] A definition of 1 MiB cannot make the server use more than a fixed amount of memory
- [ ] Automated test
