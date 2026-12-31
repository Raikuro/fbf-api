# 013 - Choose the Disk of the Database, and Copy It

- **Status:** proposed
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-31
- **Related:** D001, D002, 012

## Motivation

`compose.yaml` uses a named volume, so the database is wherever Docker keeps its data, which on the computer of the owner is
the system disk, an NVMe without memory of its own. The owner asked on 2026-12-31 whether the other disk, a SATA SSD, is better.
There is no backup.

Measured on 2026-12-31 on both disks, both with btrfs, in two rounds:

| | NVMe (system) | SATA SSD |
|---|---:|---:|
| Write 8 kB and wait for the disk, median | 0.75 ms | 1.95 ms |
| Write 1 GiB in sequence | 2,220 to 2,843 MiB/s | 480 MiB/s |

Workers save once for each batch of up to 20,000 simulations, so the largest study, of 6,573,420, needs a few hundred waits:
less than one second more in all. It writes about 759 MB, so the wear is not a reason either.

The NVMe has no media errors and 8 % of its life used, but the kernel logged two `IO_PAGE_FAULT` events for it that day, without
a known cause, and one of its sensors showed 79 °C. The health of the SATA SSD has not been read.

## Proposal

- A setting in `.env` for the directory of the database. Without it, the named volume, as today.
- On the computer of the owner, use the SATA SSD if its SMART data is good. No database exists now, so nothing has to be moved.
- A command or a documented step to copy the database with `pg_dump` to the other disk.

## Risks

- If the disk is not mounted when Docker starts, Docker could create an empty directory in its place. The service must refuse
  to start instead.
- The code is on the SATA SSD too, but it is also on GitHub.

## Acceptance criteria

- [ ] The directory can be chosen, and the default does not change
- [ ] The time of the largest study is measured on both disks
- [ ] A copy is restored in an empty database, and its results are equal
- [ ] Starting without the disk mounted fails with a clear message
