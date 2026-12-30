import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path


class JsonAuditFormatter(logging.Formatter):
    """One JSON object per line. JSON escaping stops anyone forging extra log lines."""

    def format(self, record):
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "logger": record.name,
            **getattr(record, "audit", {}),
        }
        return json.dumps(entry, default=str, ensure_ascii=True)


class SecureRotatingFileHandler(RotatingFileHandler):
    """Rotating log file that only its owner can read (folder 700, file 600)."""

    def __init__(self, filename, *args, **kwargs):
        Path(filename).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        super().__init__(filename, *args, **kwargs)

    def _open(self):
        stream = super()._open()
        os.chmod(self.baseFilename, 0o600)       # also runs again after every rotation
        return stream