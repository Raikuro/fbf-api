# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and always before
stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** `/runs/{uuid}/results` gives the mean final wealth and the drawdowns of each configuration.
- **In progress:** nothing.
- **Waiting for the owner:** nothing.
- **Next step:** nothing here. The clients use the new figures: card 010 of `fbf-ui` and card 010 of `fbf-cli`. The
  order of work is in `../fbf-core/docs/ROADMAP.md`.

## Known test failures

None.

## Environment notes

- The full gate takes about 40 seconds with `tools/check.sh -j 4`. It last passed on 2026-12-30.
- On the owner's computer a VPN takes the route to the ports that Docker publishes. This is why PostgreSQL uses
  the network of the computer and listens on 127.0.0.1.
- The version of Core does not change during development, so a run does not notice a change in its code. The
  comparison of outcomes in a trajectory does.
- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases.
