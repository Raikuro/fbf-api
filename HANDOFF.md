# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and always before
stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** CI also builds the package and checks the installed command.
- **In progress:** nothing.
- **Waiting for the owner:** approval of card [006](improvements/006-figures-of-each-configuration.md), which the comparators
  of `fbf-ui` and `fbf-cli` need.
- **Next step:** the order of work in `../fbf-core/docs/ROADMAP.md`.

## Known test failures

None.

## Environment notes

- The full gate takes about 40 seconds with `tools/check.sh -j 4`. It last passed on 2026-12-30.
- On the owner's computer a VPN takes the route to the ports that Docker publishes. This is why PostgreSQL uses
  the network of the computer and listens on 127.0.0.1.
- The version of Core does not change during development, so a run does not notice a change in its code. The
  comparison of outcomes in a trajectory does.
- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases.
