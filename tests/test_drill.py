"""Exercise the HTTP target and recovery logic without Docker."""
import contextlib
from http.server import ThreadingHTTPServer
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError

import lab
from opspulse.app import RequestHandler


class TestTarget(unittest.TestCase):
    def test_live_health_endpoint(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), RequestHandler) as server:
            url = f"http://127.0.0.1:{server.server_port}"
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                self.assertEqual(lab.get(url + "/healthz"), {"status": "healthy"})
                with self.assertRaises(HTTPError) as error:
                    lab.get(url + "/does-not-exist")
                self.addCleanup(error.exception.close)
                self.assertEqual(error.exception.code, 404)
            finally:
                server.shutdown()
                thread.join()

    def test_dashboard(self):
        board = json.loads((lab.ROOT / "grafana/dashboards/overview.json").read_text())
        self.assertEqual(board["uid"], "pulsewatch")
        self.assertEqual(len(board["panels"]), 6)
        for panel in board["panels"]:
            self.assertEqual(panel["datasource"]["uid"], "pw-prom")
            self.assertTrue(panel["targets"])


class TestDrill(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.report = Path(tmp.name) / "evidence" / "latest.md"
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(lab, "REPORT", self.report))
        self.enterContext(patch.object(lab, "get", return_value={"status": "healthy"}))
        self.enterContext(patch.object(lab.time, "sleep"))
        self.compose = self.enterContext(patch.object(lab, "compose"))
        self.state = self.enterContext(patch.object(lab, "state"))
        self.healthy = (1, 1, "inactive", "inactive")
        self.stop_start = [call("stop", "-t", "2", "opspulse"), call("start", "opspulse")]

    def test_success_writes_evidence_only_after_recovery(self):
        self.state.side_effect = [
            self.healthy, (1, 0, "pending", "inactive"),
            (1, 0, "firing", "inactive"), self.healthy,
        ]
        lab.drill()
        self.assertEqual(self.compose.call_args_list, self.stop_start)
        self.assertIn("Recovered", self.report.read_text())

    def test_interruption_restarts_service_without_report(self):
        self.state.side_effect = [self.healthy, KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            lab.drill()
        self.assertEqual(self.compose.call_args_list, self.stop_start)
        self.assertFalse(self.report.exists())

    def test_exporter_outage_is_not_a_healthy_baseline(self):
        self.state.return_value = (0, None, "inactive", "firing")
        self.assertFalse(lab.healthy())


if __name__ == "__main__":
    unittest.main()
