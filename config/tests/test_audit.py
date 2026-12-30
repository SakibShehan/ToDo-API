import json
import logging
import stat
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from config.audit import log_event
from config.logging_utils import JsonAuditFormatter, SecureRotatingFileHandler


class JsonAuditFormatterTests(SimpleTestCase):
    def make_record(self, audit):
        record = logging.LogRecord("todo_api.audit", logging.INFO, __file__, 1, "msg", None, None)
        record.audit = audit
        return record

    def test_output_is_one_json_line_with_a_utc_timestamp(self):
        line = JsonAuditFormatter().format(self.make_record({"event": "todo.create", "object_id": 5}))
        data = json.loads(line)
        self.assertEqual(data["event"], "todo.create")
        self.assertEqual(data["object_id"], 5)
        self.assertTrue(data["timestamp"].endswith("+00:00"))
        self.assertNotIn("\n", line)

    def test_new_lines_in_values_cannot_forge_log_entries(self):
        evil = 'bob\n{"event": "fake"}'
        line = JsonAuditFormatter().format(self.make_record({"event": "auth.login", "username": evil}))
        self.assertEqual(len(line.splitlines()), 1)
        self.assertEqual(json.loads(line)["username"], evil)


class SecureHandlerTests(SimpleTestCase):
    def test_log_file_and_folder_are_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "logs" / "audit.log"
            handler = SecureRotatingFileHandler(path, maxBytes=1000, backupCount=1, encoding="utf-8")
            try:
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
            finally:
                handler.close()


class LogEventTests(SimpleTestCase):
    def test_event_carries_ids_and_nothing_else(self):
        with self.assertLogs("todo_api.audit", level="INFO") as logs:
            log_event("todo.delete", object_type="todo", object_id=7)
        audit = logs.records[0].audit
        self.assertEqual(audit["event"], "todo.delete")
        self.assertEqual(audit["outcome"], "success")
        self.assertEqual(audit["object_id"], 7)
        self.assertIsNone(audit["user_id"])