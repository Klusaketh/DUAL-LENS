import argparse
import os
import sys
import time
from pathlib import Path

from app.backup import __doc__ as description
from app.backup import service
from app.backup.container import BackupError
from app.config import BACKEND_DIR
from app.utils import logs


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.backup", description=description,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("create", help="make a copy and test it")
    make.add_argument("folder", nargs="?", type=Path, default=BACKEND_DIR / "backups")
    commands.add_parser("verify", help="test a copy").add_argument("file", type=Path)
    back = commands.add_parser("restore", help="put a copy back into an empty database")
    back.add_argument("file", type=Path)
    back.add_argument("--keep-version", action="store_true",
                      help="do not add what is new since the copy, for going back to an older program")
    arguments = parser.parse_args()
    logs.configure()
    try:
        if arguments.command == "restore":
            service.restore(arguments.file, upgrade=not arguments.keep_version)
            return
        file = arguments.file if arguments.command == "verify" else service.create(arguments.folder)
        started = time.monotonic()
        if service.verify(file, os.environ.get("BACKUP_TEST_DATABASE_URL", "")):
            seconds = time.monotonic() - started
            print(f"The restore and all checks took {seconds:.1f} seconds.")
            service.record_success(file, seconds=seconds)
        if arguments.command == "create":
            print("Keep it encrypted and not only on this computer. It holds personal data of all participants.")
            for old in service.old_copies(arguments.folder):
                print(f"Older than {service.KEEP.days} days, please delete: {old}")
    except BackupError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
