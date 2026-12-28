"""The only way for an uploaded file into the system.

The order matters: cheap checks first, then the virus check, and only then a program looks inside.
A file that fails one step never reaches the next one.
"""

from dataclasses import dataclass
from typing import BinaryIO

from app.config import get_settings
from app.files import isolation, policy
from app.files.reader import Reading
from app.services import malware_scanner
from app.utils.errors import FileTooLargeError
from app.utils.hashing import sha256_bytes


@dataclass(frozen=True)
class CheckedFile:
    content: bytes
    file_type: policy.FileType
    malware_scan: str
    reading: Reading
    sha256: str


def _read_limited(stream: BinaryIO) -> bytes:
    limit = get_settings().max_file_bytes
    content = stream.read(limit + 1)
    if len(content) > limit:
        raise FileTooLargeError(f"The file is larger than {limit // (1024 * 1024)} MB.", {"reason": "FILE_TOO_LARGE"})
    return content


def check(filename: str | None, declared_type: str | None, stream: BinaryIO) -> CheckedFile:
    content = _read_limited(stream)
    file_type = policy.check(filename, declared_type, content)
    scan = malware_scanner.check(content)
    reading = isolation.read_document(content, file_type.extension)
    if reading.reason:
        raise policy.refuse(reading.reason, reading.error or "The file was refused.")
    return CheckedFile(content, file_type, scan, reading, sha256_bytes(content))
