"""Real server and supervisor processes: send a study, wait, read, restart."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import httpx

from fbf.api.settings import Settings
from tests.support import DEADLINE_SECONDS, small_study, wait_until


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _environment(settings: Settings, port: int) -> dict[str, str]:
    return os.environ | {
        "FBF_API_DATABASE_URL": settings.database_url,
        "FBF_API_DATA_DIR": str(settings.data_dir),
        "FBF_API_MEMORY_LIMIT_MB": str(settings.memory_limit_bytes // 2**20),
        "FBF_API_MAX_WORKERS": str(settings.max_workers),
        "FBF_API_PORT": str(port),
    }


@contextmanager
def _process(
    command: str, environment: dict[str, str], log: Path
) -> Iterator[subprocess.Popen[bytes]]:
    output = log.open("ab")
    process: subprocess.Popen[bytes] = subprocess.Popen(
        [sys.executable, "-c", "from fbf.api.main import main; main()", command],
        env=environment,
        stdout=output,
        stderr=output,
    )
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=DEADLINE_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        output.close()


def _wait_for_health(base_url: str) -> None:
    def healthy() -> bool:
        try:
            response = httpx.get(f"{base_url}/health", timeout=0.5)
        except httpx.HTTPError:
            return False
        return response.status_code == 200

    wait_until(healthy, "the server to answer /health")


def test_end_to_end_with_real_processes(
    database_url: str, settings: Settings, tmp_path: Path
) -> None:
    port = _free_port()
    environment = _environment(settings, port)
    base_url = f"http://127.0.0.1:{port}"
    study = small_study("ern_grid.yaml", last=date(1928, 12, 1))
    text = study.definition.to_text()

    with (
        _process("serve", environment, tmp_path / "serve.log") as serve,
        _process("work", environment, tmp_path / "work.log") as work,
    ):
        _wait_for_health(base_url)
        with httpx.Client(base_url=base_url, timeout=10.0) as client:
            response = client.post(
                "/runs",
                content=text.encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            assert response.status_code == 202, response.text
            uuid = response.json()["uuid"]

            def completed() -> bool:
                state: str = client.get(f"/runs/{uuid}").json()["state"]
                assert state != "failed", client.get(f"/runs/{uuid}").text
                return state == "completed"

            wait_until(completed, "the run to complete")

            results = client.get(f"/runs/{uuid}/results")
            assert results.status_code == 200
            assert results.json()["complete"] is True
            assert len(results.json()["configurations"]) == len(study.param_configs)

            outcomes = client.get(f"/runs/{uuid}/outcomes")
            assert outcomes.status_code == 200
            assert len(outcomes.json()["outcomes"]) == len(study.param_configs)

            trajectory = client.get(
                f"/runs/{uuid}/trajectories",
                params={"configuration_index": 0, "first_cohort": 0, "cohorts": 1},
            )
            assert trajectory.status_code == 200, trajectory.text
            assert len(trajectory.json()["cohorts"]) == 1
            assert trajectory.json()["cohorts"][0]["months"]

            assert serve.poll() is None
            assert work.poll() is None
            serve.terminate()
            assert serve.wait(timeout=DEADLINE_SECONDS) is not None

        # Restart the server, and read the same run again.
        with _process("serve", environment, tmp_path / "serve-2.log") as restarted:
            _wait_for_health(base_url)
            with httpx.Client(base_url=base_url, timeout=10.0) as client:
                state = client.get(f"/runs/{uuid}")
                assert state.status_code == 200
                assert state.json()["state"] == "completed"
            assert restarted.poll() is None
    assert serve.poll() is not None
    assert work.poll() is not None
