"""Tells somebody that something needs attention. Run it every few minutes: python -m app.alerts

It looks at the same points as the security page of the admins. Every point is one line in the server log, without names
and without content. The command ends with code 1 when something is broken, so the scheduler of the host can send its own
message about a failed run. Warnings are written too, but they do not count as broken.

Nothing runs by itself, and no mail or chat service is connected: the team has not decided about that (OD-92).
"""

import logging
import sys
from collections.abc import Callable

from app.database.session import read_session
from app.schemas.security import Finding
from app.services import security_overview
from app.utils import logs

logger = logging.getLogger("dual_lens.alert")
Sink = Callable[[Finding], None]


def to_log(finding: Finding) -> None:
    logger.log(logging.ERROR if finding.level == "problem" else logging.WARNING, "%s: %s", finding.level, finding.code,
               extra={"fields": {"alert": finding.code, "severity": finding.level}})


def current_findings() -> list[Finding]:
    try:
        with read_session() as db:
            return security_overview.build(db, your_address="").findings
    except Exception as error:  # without the database everything else is unknown, and exactly that must be told
        logger.error("The state of the server could not be read: %s", type(error).__name__)
        return [Finding(level="problem", code="database_unreachable")]


def run(sink: Sink = to_log) -> bool:
    """True when nothing is broken."""
    findings = current_findings()
    for finding in findings:
        try:
            sink(finding)
        except Exception:
            logger.exception("This alert could not be passed on: %s", finding.code)
    return all(finding.level != "problem" for finding in findings)


def main() -> None:
    logs.configure()
    if not run():
        sys.exit(1)


if __name__ == "__main__":
    main()
