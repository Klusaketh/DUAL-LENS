"""Starts the reading process for one document.

Documents come from strangers, and the libraries that open them are large. So they never run inside the API:
the separate process has a time limit and a memory limit, and its environment contains no key and no address.
Whatever happens there, the API goes on answering.
"""

import json
import logging
import os
import subprocess
import sys
import threading
import time
from dataclasses import fields
from pathlib import Path

from app.config import get_settings
from app.files.reader import Reading, Segment
from app.utils.errors import ServiceUnavailableError

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
PARALLEL_READERS = 2
WAIT_SECONDS = 20
# What Python itself needs to find its packages. Everything else of our environment stays here.
PASSED_ON = ("PATH", "HOME", "LANG", "LD_LIBRARY_PATH", "SYSTEMROOT", "USERPROFILE", "APPDATA")
START = "import sys; sys.path.insert(0, sys.argv.pop(1)); from app.files.reader import main; main()"

_places = threading.BoundedSemaphore(PARALLEL_READERS)


def _command(extension: str) -> list[str]:
    settings = get_settings()
    # -E, -P: ignore Python settings of the environment and the current folder. -B: write no cache files.
    return [sys.executable, "-E", "-P", "-B", "-X", "utf8", "-c", START, str(BACKEND_DIR), extension,
            str(settings.reader_memory_mb), str(settings.reader_seconds)]


def _too_complex(message: str) -> Reading:
    return Reading("failed", error=message, reason="TOO_COMPLEX")


def _run(content: bytes, extension: str) -> Reading:
    started = time.monotonic()
    try:
        result = subprocess.run(
            _command(extension), input=content, capture_output=True, timeout=get_settings().reader_seconds,
            env={name: os.environ[name] for name in PASSED_ON if name in os.environ}, check=False,
        )
    except subprocess.TimeoutExpired:  # the process is already stopped
        logger.warning("Reading a %s file was stopped after %.0f s", extension, time.monotonic() - started)
        return _too_complex("Reading this document takes too long. Please upload a simpler version of it.")
    if result.stderr:
        logger.warning("Reading a %s file: %s", extension, result.stderr.decode("utf-8", "replace")[-300:].strip())
    try:
        data = json.loads(result.stdout)
        data["segments"] = [Segment(**segment) for segment in data["segments"]]
        return Reading(**{item.name: data[item.name] for item in fields(Reading)})
    except (ValueError, KeyError, TypeError):
        logger.warning("The reading process for a %s file ended with code %s", extension, result.returncode)
        return _too_complex("This document could not be read safely. Please upload a simpler version of it.")


def read_document(content: bytes, extension: str) -> Reading:
    if not _places.acquire(timeout=WAIT_SECONDS):
        raise ServiceUnavailableError("The server is busy reading other documents. Please try again in a minute.")
    try:
        return _run(content, extension)
    finally:
        _places.release()
