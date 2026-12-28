"""Server log without secrets.

Every message of every library passes here before it is written: passwords, API keys, tokens and the
keys of this server are replaced. That also covers addresses in the access log and error traces.
LOG_FORMAT=json writes one JSON object per line, so that the host can search and count the fields.
"""

import json
import logging
from datetime import UTC, datetime
from typing import Any

from app.config import get_settings

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_make_record = logging.getLogRecordFactory()


def _own_secrets() -> list[str]:
    try:
        settings = get_settings()
    except Exception:
        return []  # the settings themselves are wrong, and exactly that message must stay readable
    values = [getattr(settings, name).get_secret_value() for name in (
        "jwt_secret", "openai_api_key", "anthropic_api_key", "supabase_service_key", "github_token")]
    return [value for value in values if len(value) >= 8]


def clean(text: str) -> str:
    from app.services.redaction import remove_secrets  # late: that file itself writes to the log

    for value in _own_secrets():
        text = text.replace(value, "[SERVER_KEY_REMOVED]")
    return remove_secrets(text)


def _clean_argument(value: Any) -> Any:
    return value if value is None or isinstance(value, int | float) else clean(str(value))


def _safe_record(*args: Any, **kwargs: Any) -> logging.LogRecord:
    record = _make_record(*args, **kwargs)
    try:
        if record.name == "uvicorn.access" and isinstance(record.args, tuple):
            record.args = tuple(_clean_argument(value) for value in record.args)  # its own format needs the parts
        else:
            record.msg, record.args = clean(record.getMessage()), ()
        if record.exc_info:
            record.exc_text = clean(logging.Formatter().formatException(record.exc_info))
    except Exception:
        # Never lose the program because of a log line, and never write the text unchecked.
        record.msg, record.args, record.exc_info, record.exc_text = "A log line could not be cleaned.", (), None, None
    return record


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname, "logger": record.name, "message": record.getMessage(),
            **getattr(record, "fields", {}),
        }
        if record.exc_text:
            entry["trace"] = record.exc_text
        return json.dumps(entry, ensure_ascii=False, default=str)


def _wants_json() -> bool:
    try:
        return get_settings().log_format == "json"
    except Exception:
        return False  # the settings are wrong: the message about that must still appear


def configure() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(FORMAT))
    if _wants_json():
        handler.setFormatter(JsonFormatter())
        web_server = logging.getLogger("uvicorn")  # has its own format otherwise
        web_server.handlers.clear()
        web_server.propagate = True
    # utils/request_log.py writes a better line: with the time and the request ID, without the computer of the visitor.
    logging.getLogger("uvicorn.access").disabled = True
    # These libraries write the full address of every request they send, for example the GitHub name of a team.
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    logging.setLogRecordFactory(_safe_record)
