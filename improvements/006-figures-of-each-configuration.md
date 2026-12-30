# 006 - Drawdowns and Mean Wealth of Each Configuration

- **Status:** done
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-30
- **Related:** `fbf-ui` 010, `fbf-cli` 010

## Motivation

`/runs/{uuid}/results` gives the successes and the lowest, median, and highest final wealth of each configuration. The mean
final wealth and the drawdowns are not there, so `fbf compare` reads every simulation to calculate them, and the
comparator of the UI would have to do the same.

## Proposal

Add to each configuration of `/runs/{uuid}/results` the mean final wealth, and the worst and the mean of the maximum
drawdowns. The database calculates them in the query that it already runs.

## Risks

- Money is exact. The mean is a division, so its rounding must be the one that `fbf compare` shows today.
- A simulation can have no drawdown. The mean leaves it out, as `fbf compare` does, and is null if none has one.
- The answer may take longer for a run with millions of simulations. Measure it before and after.

## Tests

The figures are equal to those calculated from `/runs/{uuid}/outcomes`.

## Acceptance criteria

- [x] The three figures are in the answer, and equal to those of `fbf compare`
- [x] The time of the largest run is measured and written in the card or in the decision

## Resolution

`mean_final_wealth`, `worst_drawdown`, and `mean_max_drawdown`. For the 186 configurations of Parts 19, 42, and 49 they equal the
output of `fbf compare`. With the 6,573,420 simulations of the largest study the query takes 5.9 seconds, and took 4.5 (D002).
