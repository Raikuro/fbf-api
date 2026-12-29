"""HTTP routes of the service. No route contains SQL."""

from __future__ import annotations

import json
import logging
import threading
import traceback
from collections.abc import AsyncIterator, Iterator, Mapping
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime
from typing import Annotated, Any
from urllib.parse import urlsplit
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fbf.core import (
    CoreError,
    StudyDefinition,
    __version__ as core_version,
    estimate_memory,
    open_study,
    plan_workers,
    split_cohorts,
)
from fbf.core.domain import Currency, Money
from psycopg.conninfo import conninfo_to_dict
from psycopg_pool import ConnectionPool, PoolClosed, PoolTimeout
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from fbf.api import __version__
from fbf.api.database import prepare_schema
from fbf.api.runs import (
    ConfigurationSummary,
    ParameterValue,
    Run,
    RunNotFound,
    RunState,
    RunStateError,
    RunStudyChanged,
    RunSummary,
    cancel_run,
    create_run,
    get_cohorts,
    get_configurations,
    get_currency,
    get_definition_text,
    get_run,
    list_outcomes,
    list_runs,
    pause_run,
    resume_run,
    summarize_results,
)
from fbf.api.settings import Settings
from fbf.api.trajectories import (
    CohortTrajectory,
    TrajectoryOutcomeChanged,
    TrajectoryUnavailable,
    calculate_trajectories,
)

_MAX_BODY_BYTES = 1024 * 1024
_BODY_ROUTES = frozenset({"/estimates", "/runs"})
_DATABASE_ERRORS = (psycopg.OperationalError, psycopg.InterfaceError, PoolTimeout, PoolClosed)
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})

_log = logging.getLogger("fbf.api.app")


class ApiError(Exception):
    """An error with a status, a code, and a message for the JSON envelope."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class DatabaseUnavailable(ApiError):
    """The database does not answer."""

    def __init__(self) -> None:
        super().__init__(503, "database_unavailable", "the database does not answer")


def _error_code(status: int) -> str:
    return {
        400: "bad_request",
        403: "forbidden",
        404: "not_found",
        405: "method_not_allowed",
        409: "conflict",
        413: "payload_too_large",
        415: "unsupported_media_type",
        422: "validation_error",
        500: "internal_error",
        503: "database_unavailable",
    }.get(status, "error")


def _error_body(code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message}}


def _error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=_error_body(code, message))


def _is_local_host(value: str | None) -> bool:
    if value is None:
        return False
    host = value.strip().lower()
    if not host or host.startswith("["):
        return False
    if host.count(":") == 1:
        name, port = host.rsplit(":", 1)
        if not port.isdigit():
            return False
    elif ":" in host:
        return False
    else:
        name = host
    return name in _LOCAL_HOSTS


def _is_local_origin(value: str | None) -> bool:
    if value is None:
        return False
    try:
        parts = urlsplit(value.strip())
        port = parts.port
    except ValueError:
        return False
    if parts.scheme not in {"http", "https"}:
        return False
    if parts.username is not None or parts.password is not None:
        return False
    if parts.path not in {"", "/"} or parts.query or parts.fragment:
        return False
    if port is not None and not (1 <= port <= 65535):
        return False
    return parts.hostname in _LOCAL_HOSTS


def _is_json_content_type(value: str | None) -> bool:
    if value is None:
        return False
    return value.split(";", 1)[0].strip().lower() == "application/json"


async def _send_error(send: Send, status: int, code: str, message: str) -> None:
    body = json.dumps(_error_body(code, message)).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class LocalOnlyMiddleware:
    """Refuse foreign hosts and origins, and requests with a body over the limit."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers: dict[str, str] = {}
        for raw_name, raw_value in scope.get("headers", []):
            headers[raw_name.decode("latin-1").lower()] = raw_value.decode("latin-1")
        if not _is_local_host(headers.get("host")):
            await _send_error(send, 403, "forbidden_host", "the Host is not local")
            return
        method = scope.get("method", "GET")
        path = scope.get("path", "")
        if (
            method in {"POST", "PUT", "PATCH", "DELETE"}
            and "origin" in headers
            and not _is_local_origin(headers.get("origin"))
        ):
            await _send_error(send, 403, "forbidden_origin", "the Origin is not local")
            return
        if method == "POST" and path in _BODY_ROUTES and not _is_json_content_type(
            headers.get("content-type")
        ):
            await _send_error(
                send, 415, "unsupported_media_type", "Content-Type must be application/json"
            )
            return
        content_length = headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > _MAX_BODY_BYTES:
                    await _send_error(send, 413, "payload_too_large", "the body is too large")
                    return
            except ValueError:
                pass
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > _MAX_BODY_BYTES:
                await _send_error(send, 413, "payload_too_large", "the body is too large")
                return
            if not message.get("more_body", False):
                break
        replayed = False
        buffered = bytes(body)

        async def replay_receive() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": buffered, "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


def _sanitize(text: str, settings: Settings) -> str:
    """Remove the database URL and its password from a log text."""
    try:
        password = conninfo_to_dict(settings.database_url).get("password")
    except psycopg.Error:
        password = None
    if isinstance(password, str) and password:
        text = text.replace(password, "***")
    if settings.database_url:
        text = text.replace(settings.database_url, "***")
    return text


def _prepare_once(app: FastAPI, connection: psycopg.Connection) -> None:
    if app.state.schema_ready:
        return
    with app.state.schema_lock:
        if not app.state.schema_ready:
            prepare_schema(connection)
            app.state.schema_ready = True


def _ensure_schema(app: FastAPI) -> None:
    if app.state.schema_ready:
        return
    try:
        with app.state.pool.connection(timeout=3.0) as connection:
            _prepare_once(app, connection)
    except _DATABASE_ERRORS as error:
        raise DatabaseUnavailable() from error


@contextmanager
def _database(request: Request) -> Iterator[psycopg.Connection]:
    app = request.app
    try:
        with app.state.pool.connection(timeout=3.0) as connection:
            _prepare_once(app, connection)
            yield connection
    except _DATABASE_ERRORS as error:
        raise DatabaseUnavailable() from error


async def _definition_text(request: Request) -> str:
    data = await request.body()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ApiError(400, "invalid_definition", "the body is not UTF-8 text") from error


def _parse_definition(text: str) -> StudyDefinition:
    try:
        definition = StudyDefinition.from_text(text)
    except ValueError as error:
        raise ApiError(400, "invalid_definition", str(error)) from error
    if "\x00" in definition.config.name:
        raise ApiError(400, "invalid_definition", "the study name contains a NUL character")
    return definition


def _open_definition(definition: StudyDefinition, settings: Settings) -> Any:
    try:
        return open_study(definition, str(settings.data_dir))
    except (ValueError, CoreError) as error:
        raise ApiError(422, "definition_cannot_run", str(error)) from error


def _time(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _money(value: Money | None) -> str | None:
    return None if value is None else str(value.amount)


def _run_json(run: Run) -> dict[str, Any]:
    return {
        "uuid": str(run.uuid),
        "study_name": run.study_name,
        "definition_hash": run.definition_hash,
        "data_hash": run.data_hash,
        "core_version": run.core_version,
        "state": run.state,
        "units": run.units,
        "batches_total": run.batches_total,
        "batches_completed": run.batches_completed,
        "progress": {
            "units": run.units,
            "batches_total": run.batches_total,
            "batches_completed": run.batches_completed,
        },
        "estimate": {
            "units": run.estimate.units,
            "run_bytes": run.estimate.run_bytes,
            "batch_units": run.estimate.batch_units,
            "batch_bytes": run.estimate.batch_bytes,
        },
        "workers": run.workers,
        "created_at": _time(run.created_at),
        "started_at": _time(run.started_at),
        "finished_at": _time(run.finished_at),
        "times": {
            "created_at": _time(run.created_at),
            "started_at": _time(run.started_at),
            "finished_at": _time(run.finished_at),
        },
        "error": run.error,
    }


def _outcome_fields(outcome: Any) -> dict[str, Any]:
    return {
        "configuration_index": outcome.configuration_index,
        "cohort_index": outcome.cohort_index,
        "success": outcome.success,
        "failure_month": outcome.failure_month,
        "failure_state": outcome.failure_state,
        "final_wealth": str(outcome.final_wealth.amount),
        "max_drawdown": outcome.max_drawdown,
        "months_simulated": outcome.months_simulated,
    }


def _outcome_json(outcome: Any, cohort_date: date) -> dict[str, Any]:
    return _outcome_fields(outcome) | {"cohort_date": cohort_date.isoformat()}


def _results_json(
    summary: RunSummary,
    configurations: tuple[Mapping[str, ParameterValue], ...],
    currency: Currency,
) -> dict[str, Any]:
    saved: dict[int, ConfigurationSummary] = {
        item.configuration_index: item for item in summary.configurations
    }
    items = []
    for index, parameters in enumerate(configurations):
        item = saved.get(index)
        items.append(
            {
                "configuration_index": index,
                "parameters": dict(parameters),
                "simulations": 0 if item is None else item.simulations,
                "successes": 0 if item is None else item.successes,
                "lowest_final_wealth": None if item is None else _money(item.lowest_final_wealth),
                "median_final_wealth": None if item is None else _money(item.median_final_wealth),
                "highest_final_wealth": (
                    None if item is None else _money(item.highest_final_wealth)
                ),
                "currency": currency.value,
            }
        )
    return {"complete": summary.complete, "configurations": items}


def _trajectory_json(trajectory: CohortTrajectory) -> dict[str, Any]:
    return {
        "cohort_index": trajectory.cohort_index,
        "cohort_date": trajectory.cohort_date.isoformat(),
        "outcome": _outcome_fields(trajectory.outcome),
        "months": [
            {
                "date": month.date.isoformat(),
                "wealth": str(month.wealth),
                "withdrawal": None if month.withdrawal is None else str(month.withdrawal),
                "drawdown": month.drawdown,
                "equity_weight": (
                    None if month.equity_weight is None else str(month.equity_weight)
                ),
                "loan": None if month.loan is None else str(month.loan),
                "net_worth": None if month.net_worth is None else str(month.net_worth),
            }
            for month in trajectory.months
        ],
    }


def _parse_after(value: str | None) -> tuple[int, int] | None:
    if value is None:
        return None
    text = value.strip()
    try:
        if text.startswith("["):
            parts = json.loads(text)
            if not isinstance(parts, list) or len(parts) != 2:
                raise ValueError
            configuration, cohort = parts
        else:
            separator = "," if "," in text else ":"
            configuration_text, cohort_text = text.split(separator, 1)
            configuration, cohort = int(configuration_text), int(cohort_text)
        if (
            isinstance(configuration, bool)
            or isinstance(cohort, bool)
            or not isinstance(configuration, int)
            or not isinstance(cohort, int)
            or configuration < 0
            or cohort < 0
        ):
            raise ValueError
    except (ValueError, json.JSONDecodeError) as error:
        raise ApiError(
            422, "validation_error", "after must be configuration_index,cohort_index"
        ) from error
    return configuration, cohort


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    logging.getLogger("psycopg.pool").disabled = True
    pool: ConnectionPool[psycopg.Connection] = ConnectionPool(
        conninfo=settings.database_url,
        min_size=0,
        max_size=10,
        kwargs={"autocommit": True, "connect_timeout": 10},
        open=False,
        timeout=3.0,
    )
    app.state.pool = pool
    app.state.schema_ready = False
    app.state.schema_lock = threading.Lock()
    pool.open(wait=False)
    try:
        yield
    finally:
        pool.close()


def create_app(settings: Settings) -> FastAPI:
    """Build the application with its routes and lifespan."""
    app = FastAPI(title="fbf-api", version=__version__, lifespan=_lifespan)
    app.state.settings = settings
    app.add_middleware(LocalOnlyMiddleware)

    @app.exception_handler(ApiError)
    async def api_error(_: Request, error: ApiError) -> JSONResponse:
        return _error_response(error.status, error.code, error.message)

    @app.exception_handler(RunNotFound)
    async def run_not_found(_: Request, error: RunNotFound) -> JSONResponse:
        return _error_response(404, "run_not_found", str(error))

    @app.exception_handler(RunStateError)
    async def run_state_error(_: Request, error: RunStateError) -> JSONResponse:
        return _error_response(409, "run_state", str(error))

    @app.exception_handler(RunStudyChanged)
    async def run_study_changed(_: Request, error: RunStudyChanged) -> JSONResponse:
        return _error_response(409, "trajectories_changed", str(error))

    @app.exception_handler(TrajectoryUnavailable)
    async def trajectory_unavailable(_: Request, error: TrajectoryUnavailable) -> JSONResponse:
        return _error_response(409, "trajectories_not_available", str(error))

    @app.exception_handler(TrajectoryOutcomeChanged)
    async def trajectory_outcome_changed(
        _: Request, error: TrajectoryOutcomeChanged
    ) -> JSONResponse:
        return _error_response(409, "trajectories_changed", str(error))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        details = []
        for item in error.errors():
            location = ".".join(str(part) for part in item.get("loc", ()))
            details.append(f"{location}: {item.get('msg', 'invalid value')}")
        return _error_response(422, "validation_error", "; ".join(details))

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException) -> JSONResponse:
        message = error.detail if isinstance(error.detail, str) else "request failed"
        return _error_response(error.status_code, _error_code(error.status_code), message)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, error: Exception) -> JSONResponse:
        trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        _log.error("unexpected error:\n%s", _sanitize(trace, settings))
        return _error_response(500, "internal_error", "internal server error")

    @app.get("/health")
    def health(request: Request) -> dict[str, str]:
        with _database(request) as connection:
            connection.execute("SELECT 1")
        return {"version": __version__, "core_version": core_version}

    @app.post("/estimates")
    def estimate(text: Annotated[str, Depends(_definition_text)]) -> dict[str, Any]:
        definition = _parse_definition(text)
        study = _open_definition(definition, settings)
        try:
            plan = plan_workers(study, memory_limit_bytes=settings.memory_limit_bytes)
            estimate_value = estimate_memory(study, max_units=plan.max_units)
            batches = split_cohorts(study, max_units=plan.max_units)
        except ValueError as error:
            raise ApiError(422, "definition_cannot_run", str(error)) from error
        return {
            "study_name": study.definition.config.name,
            "simulations": estimate_value.units,
            "run_bytes": estimate_value.run_bytes,
            "batch_units": estimate_value.batch_units,
            "batch_bytes": estimate_value.batch_bytes,
            "batches": len(batches),
            "workers": plan.workers,
        }

    @app.post("/runs", status_code=202)
    def create_run_route(
        request: Request, text: Annotated[str, Depends(_definition_text)]
    ) -> JSONResponse:
        definition = _parse_definition(text)
        study = _open_definition(definition, settings)
        try:
            with _database(request) as connection:
                run = create_run(connection, study, settings)
        except ValueError as error:
            raise ApiError(422, "definition_cannot_run", str(error)) from error
        return JSONResponse(
            status_code=202,
            content=_run_json(run),
            headers={"Location": f"/runs/{run.uuid}"},
        )

    @app.get("/runs")
    def list_runs_route(
        request: Request,
        state: RunState | None = None,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        before: UUID | None = None,
    ) -> dict[str, Any]:
        with _database(request) as connection:
            rows = list_runs(connection, state, limit=limit + 1, before=before)
        next_value: str | None = None
        if len(rows) > limit:
            rows = rows[:limit]
            next_value = str(rows[-1].uuid)
        return {"runs": [_run_json(run) for run in rows], "next": next_value}

    @app.get("/runs/{uuid}")
    def get_run_route(request: Request, uuid: UUID) -> dict[str, Any]:
        with _database(request) as connection:
            return _run_json(get_run(connection, uuid))

    @app.post("/runs/{uuid}/pause")
    def pause_run_route(request: Request, uuid: UUID) -> dict[str, Any]:
        with _database(request) as connection:
            return _run_json(pause_run(connection, uuid))

    @app.post("/runs/{uuid}/resume")
    def resume_run_route(request: Request, uuid: UUID) -> dict[str, Any]:
        with _database(request) as connection:
            return _run_json(resume_run(connection, uuid))

    @app.post("/runs/{uuid}/cancel")
    def cancel_run_route(request: Request, uuid: UUID) -> dict[str, Any]:
        with _database(request) as connection:
            return _run_json(cancel_run(connection, uuid))

    @app.get("/runs/{uuid}/definition")
    def get_definition_route(request: Request, uuid: UUID) -> Response:
        with _database(request) as connection:
            text = get_definition_text(connection, uuid)
        return Response(content=text, media_type="application/json")

    @app.get("/runs/{uuid}/results")
    def get_results_route(request: Request, uuid: UUID) -> dict[str, Any]:
        with _database(request) as connection:
            summary = summarize_results(connection, uuid)
            configurations = get_configurations(connection, uuid)
            currency = get_currency(connection, uuid)
        return _results_json(summary, configurations, currency)

    @app.get("/runs/{uuid}/outcomes")
    def get_outcomes_route(
        request: Request,
        uuid: UUID,
        configuration_index: Annotated[int | None, Query(ge=0)] = None,
        after: str | None = None,
        limit: Annotated[int, Query(ge=1, le=10_000)] = 1000,
    ) -> dict[str, Any]:
        parsed_after = _parse_after(after)
        with _database(request) as connection:
            complete = get_run(connection, uuid).state == "completed"
            cohorts = get_cohorts(connection, uuid)
            outcomes = list_outcomes(
                connection,
                uuid,
                configuration_index=configuration_index,
                after=parsed_after,
                limit=limit + 1,
            )
        next_value: str | None = None
        if len(outcomes) > limit:
            outcomes = outcomes[:limit]
            last = outcomes[-1]
            next_value = f"{last.configuration_index},{last.cohort_index}"
        return {
            "complete": complete,
            "outcomes": [
                _outcome_json(outcome, cohorts[outcome.cohort_index]) for outcome in outcomes
            ],
            "next": next_value,
        }

    @app.get("/runs/{uuid}/trajectories")
    def get_trajectories_route(
        request: Request,
        uuid: UUID,
        configuration_index: Annotated[int, Query(ge=0)],
        first_cohort: Annotated[int, Query(ge=0)],
        cohorts: Annotated[int, Query(ge=1, le=100)] = 1,
    ) -> dict[str, Any]:
        try:
            _ensure_schema(request.app)
            trajectories = calculate_trajectories(
                request.app.state.pool,
                settings,
                uuid,
                configuration_index,
                range(first_cohort, first_cohort + cohorts),
            )
        except _DATABASE_ERRORS as error:
            raise DatabaseUnavailable() from error
        except ValueError as error:
            raise ApiError(422, "validation_error", str(error)) from error
        return {
            "configuration_index": configuration_index,
            "first_cohort": first_cohort,
            "cohorts": [_trajectory_json(item) for item in trajectories],
        }

    return app
