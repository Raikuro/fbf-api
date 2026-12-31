"""Monthly values of a run, calculated again on request.

Only one trajectory calculation runs at a time, because each one can take hundreds of megabytes.
A few requests may wait for it, so that they do not take all the threads of the server. The database
connection is released before the calculation starts.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

import psycopg
from fbf.core import UnitOutcome, run_trajectories
from fbf.core.domain import Allocation
from fbf.core.execution import MonthlyResult

from fbf.api.database import snapshot
from fbf.api.runs import get_cohorts, list_outcomes, open_run_study
from fbf.api.settings import Settings

MAX_WAITING = 2

_CALCULATION_LOCK = threading.Lock()
# One request calculates, and MAX_WAITING wait for it.
_SLOTS = threading.BoundedSemaphore(1 + MAX_WAITING)


class TrajectoriesBusy(Exception):
    """Too many requests are already waiting for the calculation."""

    def __init__(self) -> None:
        super().__init__("too many trajectory requests are waiting. Try again later")


class TrajectoryOutOfRange(ValueError):
    """The study has no such configuration or cohorts."""


class TrajectoryUnavailable(Exception):
    """One or more requested outcomes are not stored yet."""

    def __init__(self, missing: tuple[int, ...]) -> None:
        super().__init__(
            "there are no stored outcomes for cohorts " + ", ".join(map(str, missing))
        )
        self.missing = missing


class TrajectoryOutcomeChanged(Exception):
    """A recalculated outcome differs from the one stored."""

    def __init__(self, cohort_index: int) -> None:
        super().__init__(
            f"the recalculated outcome of cohort {cohort_index} differs from the stored one"
        )
        self.cohort_index = cohort_index


@dataclass(frozen=True, slots=True)
class MonthTrajectory:
    """The monthly values returned for one month."""

    date: date
    wealth: Decimal
    withdrawal: Decimal | None
    drawdown: float | None
    equity_weight: Decimal | None
    loan: Decimal | None
    net_worth: Decimal | None


@dataclass(frozen=True, slots=True)
class CohortTrajectory:
    """The outcome and monthly values of one cohort."""

    cohort_index: int
    cohort_date: date
    outcome: UnitOutcome
    months: tuple[MonthTrajectory, ...]


def calculate_trajectories(
    connect: Callable[[], AbstractContextManager[psycopg.Connection]],
    settings: Settings,
    run_uuid: UUID,
    configuration_index: int,
    cohorts: range,
) -> tuple[CohortTrajectory, ...]:
    """Calculate the trajectories of one configuration over a range of cohorts.

    ``configuration_index`` and ``cohorts``, a range of step 1, are not negative. ``connect``
    gives a connection for the time of a ``with`` block.

    Raises ``TrajectoriesBusy``, ``RunNotFound``, ``RunStudyChanged``, ``TrajectoryOutOfRange``,
    ``TrajectoryUnavailable``, or ``TrajectoryOutcomeChanged`` when the server, the run, or its
    stored data do not permit the calculation.
    """
    if not _SLOTS.acquire(blocking=False):
        raise TrajectoriesBusy
    try:
        return _calculate(connect, settings, run_uuid, configuration_index, cohorts)
    finally:
        _SLOTS.release()


def _calculate(
    connect: Callable[[], AbstractContextManager[psycopg.Connection]],
    settings: Settings,
    run_uuid: UUID,
    configuration_index: int,
    cohorts: range,
) -> tuple[CohortTrajectory, ...]:
    # Release the connection before the calculation, which can take a long time and much memory.
    with connect() as connection:
        study = open_run_study(connection, run_uuid, settings.data_dir)
        # Core checks them too, but only after the stored outcomes, which would be missing.
        if configuration_index >= len(study.param_configs):
            raise TrajectoryOutOfRange(
                f"configuration_index {configuration_index} is outside "
                f"0..{len(study.param_configs)}"
            )
        if cohorts.stop > len(study.cohorts):
            raise TrajectoryOutOfRange(
                f"cohorts range {cohorts} is outside 0..{len(study.cohorts)}"
            )
        with snapshot(connection):
            cohort_dates = get_cohorts(connection, run_uuid)
            stored = list_outcomes(
                connection,
                run_uuid,
                configuration_index=configuration_index,
                after=(configuration_index, cohorts.start - 1),
                limit=len(cohorts),
            )

    stored_by_cohort = {
        outcome.cohort_index: outcome for outcome in stored if outcome.cohort_index < cohorts.stop
    }
    missing = tuple(index for index in cohorts if index not in stored_by_cohort)
    if missing:
        raise TrajectoryUnavailable(missing)

    with _CALCULATION_LOCK:
        result: list[CohortTrajectory] = []
        for trajectory in run_trajectories(study, cohorts, configuration_index):
            index = trajectory.outcome.cohort_index
            if trajectory.outcome != stored_by_cohort[index]:
                raise TrajectoryOutcomeChanged(index)
            result.append(
                CohortTrajectory(
                    cohort_index=index,
                    cohort_date=cohort_dates[index],
                    outcome=trajectory.outcome,
                    months=tuple(_month(month) for month in trajectory.months),
                )
            )
    return tuple(result)


def _month(month: MonthlyResult) -> MonthTrajectory:
    debt = month.debt_snapshot
    withdrawal = month.withdrawal_decision
    return MonthTrajectory(
        date=month.date,
        wealth=_portfolio_value(month),
        withdrawal=None if withdrawal is None else withdrawal.nominal_amount.amount,
        drawdown=month.drawdown,
        equity_weight=_equity_weight(month.allocation),
        loan=None if debt is None else debt.loan_balance,
        net_worth=None if debt is None else debt.net_worth,
    )


def _portfolio_value(month: MonthlyResult) -> Decimal:
    prices = month.market_snapshot.index_levels
    value = Decimal(0)
    for holding in month.portfolio.holdings:
        value += holding.units * prices[holding.asset_class]
    return value


def _equity_weight(allocation: Allocation | None) -> Decimal | None:
    if allocation is None:
        return None
    for asset_class, weight in allocation.weights.items():
        if asset_class.id == "equity":
            return weight
    return None
