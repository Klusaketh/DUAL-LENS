"""The evaluation worker as its own process, the way a server runs it."""

import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from app.config import BACKEND_DIR, get_settings
from tests.helpers import World, ok

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"), reason="PostgreSQL tests need TEST_DATABASE_URL"
)


def start_worker(log: Path) -> subprocess.Popen:
    with log.open("w") as output:
        return subprocess.Popen(
            [sys.executable, "-m", "app.worker"], cwd=BACKEND_DIR, env={**os.environ, "JOB_MODE": "worker"},
            stdout=output, stderr=output,
        )


def wait_until(condition: Callable[[], bool], what: str) -> None:
    end = time.monotonic() + 30
    while not condition():
        assert time.monotonic() < end, f"Waited too long: {what}"
        time.sleep(0.1)


def worker_state(world: World) -> tuple[str, int]:
    """What an admin sees on the security page."""
    worker = ok(world.client.get("/api/v1/security/overview", headers=world.admin))["worker"]
    return worker["state"], worker["jobs_finished"]


def test_a_new_worker_waits_for_the_old_one_and_takes_over(world: World, tmp_path: Path) -> None:
    """During a deployment both run for a moment. If the new one failed, the deployment would be cancelled."""
    hackathon_id = world.open_hackathon()
    submission_id = world.submitted(hackathon_id, "Rural Telehealth Connect")
    ok(world.set_status(hackathon_id, "closed"))
    old_log, new_log = tmp_path / "old.log", tmp_path / "new.log"
    workers = [start_worker(old_log)]
    try:
        wait_until(lambda: "is ready" in old_log.read_text(), "the old worker starts")
        workers.append(start_worker(new_log))
        wait_until(lambda: "Waiting until it stops" in new_log.read_text(), "the new worker waits")
        assert workers[1].poll() is None

        workers[0].terminate()
        workers[0].wait(timeout=30)
        wait_until(lambda: "is ready" in new_log.read_text(), "the new worker takes over")
        get_settings().job_mode = "worker"  # the web server only puts the job into the queue
        ok(world.evaluate(submission_id), 202)
        wait_until(lambda: world.submission(submission_id)["status"] == "auto_finalized", "the evaluation")
        wait_until(lambda: worker_state(world) == ("ready", 1), "the worker says that it has finished")
        workers[1].terminate()
        workers[1].wait(timeout=30)
        assert worker_state(world) == ("stopped", 1)
    finally:
        for worker in workers:
            worker.kill()
            worker.wait()
