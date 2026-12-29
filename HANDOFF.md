# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and always before
stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** a study with a capital that is not above 0 is refused with 400 (card 005), because Core checks it in
  `StudyDefinition`.
- **In progress:** nothing.
- **Waiting for the owner:** nothing.
- **Next step:** the order of work in `../fbf-core/docs/ROADMAP.md`. `fbf-cli` already uses this service; `fbf-ui` is next.

## Known test failures

None.

## Environment notes

- The full gate takes about 40 seconds with `tools/check.sh -j 4`. It last passed on 2026-12-30.
- On the owner's computer a VPN takes the route to the ports that Docker publishes. This is why PostgreSQL uses
  the network of the computer and listens on 127.0.0.1.
- The version of Core does not change during development, so a run does not notice a change in its code. The
  comparison of outcomes in a trajectory does.
- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases.
