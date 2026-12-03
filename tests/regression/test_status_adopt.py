"""Regression tests for ``cmd/main status`` adopting a live gateway.

Background: Hermes restarts itself (dashboard restart, ``/restart``, a config
change, the update watcher). The replacement gateway is spawned by a detached
watcher and never rewrites ``app.pid``. ``cmd/main status`` used to trust only
``app.pid``, so the app centre reported 「未启用」 while the gateway was serving
port 9120 — and pressing 启用 killed a healthy instance.

``status`` now falls back to ``adopt_live_gateway``: a live ``gateway.pid``
entry, else the process holding the service port, but only when that process is
this app's own gateway (its cmdline mentions ``$TRIM_PKGVAR`` and ``gateway``).

These tests run the real script under a throw-away ``TRIM_PKGVAR`` and a fake
gateway process, so they need bash + /proc (Linux) and are skipped elsewhere.
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAIN = REPO / "packaging" / "fpk" / "cmd" / "main"

# A port no test should ever collide with, so the port-owner fallback in
# adopt_live_gateway never adopts a real service running on the CI host.
TEST_PORT = "19120"


def _can_run() -> bool:
    return bool(shutil.which("bash")) and Path("/proc/net/tcp").exists()


@unittest.skipUnless(_can_run(), "需要 bash 与 /proc（Linux）")
class StatusAdoptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="hermes-status-"))
        self.data = self.tmp / "var"
        self.data.mkdir()
        (self.tmp / "etc").mkdir()
        self.procs: list[subprocess.Popen] = []

    def tearDown(self) -> None:
        for proc in self.procs:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- helpers -----------------------------------------------------------
    def start_fake_gateway(self) -> int:
        """Start a process whose cmdline looks like this home's gateway."""
        fake = self.data / "venv" / "bin" / "hermes"
        fake.parent.mkdir(parents=True, exist_ok=True)
        fake.write_text("#!/bin/sh\nsleep 120\n", encoding="utf-8")
        fake.chmod(0o755)
        proc = subprocess.Popen(
            ["/bin/bash", str(fake), "gateway", "run"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.procs.append(proc)
        # /proc/<pid>/cmdline is populated before the exec finishes in practice,
        # but poll briefly so the assertion is not flaky on slow runners.
        for _ in range(50):
            if "gateway" in (Path(f"/proc/{proc.pid}/cmdline").read_bytes()
                             .replace(b"\0", b" ").decode(errors="replace")):
                break
            time.sleep(0.02)
        return proc.pid

    def start_foreign_process(self) -> int:
        proc = subprocess.Popen(["sleep", "120"])
        self.procs.append(proc)
        return proc.pid

    def status(self) -> int:
        env = dict(os.environ)
        env.update(
            TRIM_PKGVAR=str(self.data),
            TRIM_PKGETC=str(self.tmp / "etc"),
            TRIM_APPDEST=str(REPO / "packaging" / "fpk" / "app"),
            TRIM_PKGHOME=str(self.tmp / "home"),
            TRIM_SERVICE_PORT=TEST_PORT,
        )
        result = subprocess.run(
            ["/bin/bash", str(MAIN), "status"],
            env=env,
            cwd=str(self.tmp),
            capture_output=True,
            text=True,
            timeout=60,
        )
        return result.returncode

    def write_pid(self, name: str, pid: object) -> None:
        (self.data / name).write_text(str(pid), encoding="utf-8")

    def write_gateway_pid(self, pid: int) -> None:
        (self.data / "gateway.pid").write_text(
            '{"pid": %d, "kind": "hermes-gateway"}' % pid, encoding="utf-8"
        )

    def read_pid(self, name: str) -> str:
        path = self.data / name
        return path.read_text(encoding="utf-8").strip() if path.exists() else ""

    # -- cases -------------------------------------------------------------
    def test_stale_app_pid_adopts_live_gateway_pid(self) -> None:
        live = self.start_fake_gateway()
        self.write_pid("app.pid", 999999)
        self.write_gateway_pid(live)

        self.assertEqual(self.status(), 0, "运行中的 gateway 存在时 status 应返回 0")
        self.assertEqual(self.read_pid("app.pid"), str(live), "app.pid 应被改写为真实 PID")

    def test_dead_gateway_pid_reports_stopped(self) -> None:
        self.write_pid("app.pid", 999999)
        self.write_gateway_pid(999998)

        self.assertEqual(self.status(), 3, "没有任何运行中的 gateway 时应返回 3")
        self.assertEqual(self.read_pid("app.pid"), "", "失效的 app.pid 应被清理")

    def test_missing_app_pid_adopts_live_gateway_pid(self) -> None:
        live = self.start_fake_gateway()
        self.write_gateway_pid(live)

        self.assertEqual(self.status(), 0)
        self.assertEqual(self.read_pid("app.pid"), str(live))

    def test_no_pid_files_reports_stopped(self) -> None:
        self.assertEqual(self.status(), 3)
        self.assertEqual(self.read_pid("app.pid"), "")

    def test_foreign_process_is_not_adopted(self) -> None:
        foreign = self.start_foreign_process()
        self.write_pid("app.pid", 999999)
        self.write_gateway_pid(foreign)

        self.assertEqual(self.status(), 3, "非本 home 的 gateway 不得被采纳")
        self.assertEqual(self.read_pid("app.pid"), "")

    def test_invalid_app_pid_values_report_stopped(self) -> None:
        # `kill -0 0` signals the current process group and `kill -0 -1` signals
        # every signalable process, so both would look "alive" without the
        # valid_pid() guard — and a later stop would hit unrelated processes.
        for bad in ("0", "-1", "abc", "12x"):
            with self.subTest(pid=bad):
                self.write_pid("app.pid", bad)  # type: ignore[arg-type]
                self.assertEqual(self.status(), 3, f"非法 app.pid={bad!r} 应判定未运行")
                self.assertEqual(self.read_pid("app.pid"), "")

    def test_empty_app_pid_file_reports_stopped(self) -> None:
        (self.data / "app.pid").write_text("", encoding="utf-8")
        self.assertEqual(self.status(), 3)
        self.assertEqual(self.read_pid("app.pid"), "")


if __name__ == "__main__":
    unittest.main()
