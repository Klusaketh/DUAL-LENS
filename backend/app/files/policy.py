"""Which files may be uploaded. The only place with these rules."""

from dataclasses import dataclass
from pathlib import PurePath

from app.config import get_settings
from app.utils.errors import FileRejectedError

OFFICE_SIGNATURE = b"PK\x03\x04"  # DOCX and PPTX are ZIP archives
OPEN_XML = "application/vnd.openxmlformats-officedocument."


@dataclass(frozen=True)
class FileType:
    extension: str
    mime_type: str
    signature: bytes  # the first bytes of every file of this type


PDF = FileType("pdf", "application/pdf", b"%PDF-")
DOCX = FileType("docx", OPEN_XML + "wordprocessingml.document", OFFICE_SIGNATURE)
PPTX = FileType("pptx", OPEN_XML + "presentationml.presentation", OFFICE_SIGNATURE)
ZIP = FileType("zip", "application/zip", OFFICE_SIGNATURE)  # a project archive. Switched off until the team approves it


def allowed_types() -> dict[str, FileType]:
    types = (PDF, DOCX, PPTX, ZIP) if get_settings().zip_uploads_enabled else (PDF, DOCX, PPTX)
    return {file_type.extension: file_type for file_type in types}


# The browser takes the type from the settings of the computer, and every office program registers its own name
# there. So an unknown name is fine, and only a clear contradiction is refused.
OTHER_KINDS = (
    "text/", "image/", "audio/", "video/", "font/", "message/", "multipart/", "application/javascript",
    "application/x-msdownload", "application/x-msdos-program", "application/vnd.microsoft.portable-executable",
    "application/java-archive", "application/x-sh", "application/x-httpd-php",
)


def refuse(reason: str, message: str) -> FileRejectedError:
    return FileRejectedError(message, {"reason": reason})


def _contradicts(declared: str, file_type: FileType) -> bool:
    other_types = {PDF.mime_type, DOCX.mime_type, PPTX.mime_type} - {file_type.mime_type}
    return declared in other_types or declared.startswith(OTHER_KINDS) or "macroenabled" in declared


def check(filename: str | None, declared_type: str | None, content: bytes) -> FileType:
    """Name, type from the browser and first bytes must fit together. The reading process looks inside later."""
    types = allowed_types()
    file_type = types.get(PurePath(filename or "").suffix.lower().removeprefix("."))
    if file_type is None:
        *names, last = (name.upper() for name in types)
        raise refuse("UNSUPPORTED_TYPE", f"Only {', '.join(names)} and {last} files are accepted.")
    if not content:
        raise refuse("EMPTY_FILE", "The file is empty.")
    declared = (declared_type or "").split(";")[0].strip().lower()
    if _contradicts(declared, file_type) or not content.startswith(file_type.signature):
        raise refuse("TYPE_MISMATCH", f"The file is named .{file_type.extension}, but it is a different kind of file.")
    return file_type
