"""Hands out stored documents. While the virus check is switched on, a file that was never checked is held.

Such a file was uploaded while MALWARE_SCAN was off. It is checked now, before an evaluation or a person gets it. When
the scanner finds something, or does not answer, nobody gets the file. The stored file and its row do not change.
"""

from app.config import get_settings
from app.models import Submission, SubmissionFile
from app.services import file_storage, malware_scanner
from app.utils.errors import FileRejectedError, InvalidStateError


def _never_checked(file: SubmissionFile) -> bool:
    return get_settings().malware_scan != "off" and file.malware_scan != "clean"


def content_of(file: SubmissionFile) -> bytes:
    content = file_storage.read(file.storage_path, file.sha256)
    if _never_checked(file):
        try:
            malware_scanner.check(content)
        except FileRejectedError as error:
            raise InvalidStateError("The virus check found a problem in this document, so nobody can open it.",
                                    {"reason": "FILE_HELD"}) from error
    return content


def has_held_file(submission: Submission) -> bool:
    """Raises when the scanner does not answer: then no evaluation starts, and somebody can try again later."""
    for file in filter(_never_checked, submission.active_files):
        try:
            content_of(file)
        except InvalidStateError:
            return True
    return False
