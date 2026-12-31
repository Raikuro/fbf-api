# 012 - Evaluate Running the Application in Docker

- **Status:** done
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-31
- **Related:** D003, D005

## Motivation

Today only PostgreSQL runs in Docker. The owner asked on 2026-12-31 whether the application, or some of its repositories, should
too, and whether it would be slower. In earlier attempts the simulations lost the use of several processors. No record of them was
found in the decisions of `fbf-core` or this repository, so the cause is unknown.

## Proposal

Measure first, then decide. Compare the service on the computer with the service in a container, with the same study, data, and
workers. Starting point for each part:

| Part | Starting point |
|---|---|
| `fbf-core` | No image of its own: it is a library, installed inside the image of the service |
| `fbf-api` | The candidate: one image, with the server and the supervisor as two services |
| `fbf-ui` | Possible, and it gains little |
| `fbf-cli` | No: it reads and writes files of the user |

On Linux a container uses the processors directly, so by itself it should not lose them. Check what could cause it:

- The default number of workers is `os.process_cpu_count()`. It respects `cpuset`, but not a limit of `--cpus`: the service would
  start one worker for each processor and they would be slowed down.
- Half of the physical memory is the default limit, and it is read from the computer, not from the limit of the container.
- Docker Desktop runs a virtual machine with its own limits. Docker Engine on Linux does not.
- Each worker has one thread on purpose (D003). One busy thread for each worker is not a loss.

Also check:

- D005: the server listens only on 127.0.0.1, so a container needs `network_mode: host`, or that decision changes.
- The end of the workers with the supervisor (`prctl`), and signals when the supervisor is process 1.
- The cache of compiled Numba kernels, which is lost with the container unless it is in a volume or in the image.
- The base image: Numba has no packages for Alpine, so it needs a Debian one.

## Risks

- A second way to install and run, which must be tested and documented.

## Acceptance criteria

- [x] `ern_grid` and the largest study are measured in both ways, with 1, 8, and 16 workers: time, processors in use, and memory
- [x] The first run after a start, which compiles or loads the kernels, is measured too
- [x] The results are equal
- [x] A decision says which parts run in Docker and why. If the loss is above 3 %, the cause is known

## Resolution

Only PostgreSQL stays in Docker: D010.
