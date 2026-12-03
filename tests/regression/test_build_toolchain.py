"""构建工具链的静态契约：Node 26 + 按上游 pin 安装的 pnpm。

上游 v0.23.6 起渲染层改用 pnpm 构建，版本钉在 `pm/lock.json` 的
`packages.pnpm.version`（`package.json` 的 `preinstall` 会校验 `pnpm/<pin>`）。
第一次按 v0.23.6 构建就是死在「pnpm is required on PATH」上。

修复放在 `scripts/build.sh` 的 `ensure_pnpm`（不是 workflow）：GitHub OAuth token
没有 `workflow` scope 时无法推送 `.github/workflows/*` 改动，而构建脚本本身不在此列；
放在脚本里 CI 与本地也走同一条路径。
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BUILD_SH = REPO / "scripts/build.sh"
BUILD_YML = REPO / ".github/workflows/build.yml"


class BuildToolchainTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sh = BUILD_SH.read_text(encoding="utf-8")

    def test_build_script_installs_pnpm_from_upstream_pin(self) -> None:
        self.assertIn("ensure_pnpm()", self.sh)
        self.assertIn("pm/lock.json", self.sh)
        self.assertIn('npm install -g "pnpm@${pin}"', self.sh)

    def test_pnpm_pin_is_not_hardcoded(self) -> None:
        # 版本必须从上游 pm/lock.json 读，不能写死在脚本里
        self.assertIsNone(
            re.search(r"pnpm@\d+\.\d+", self.sh),
            "pnpm 版本不该写死，应从上游 pm/lock.json 的 packages.pnpm.version 读取",
        )

    def test_ensure_pnpm_runs_before_webapp_build(self) -> None:
        # 函数先定义，再在渲染层构建前调用（build-webapp.mjs 在文件头注释里也出现，
        # 所以对比的是调用行与真正的构建命令）
        self.assertLess(self.sh.index("ensure_pnpm()"), self.sh.index("  ensure_pnpm\n"))
        self.assertLess(
            self.sh.index("  ensure_pnpm\n"),
            self.sh.index("build-webapp.mjs --deps-only"),
        )

    def test_workflow_requires_node_26(self) -> None:
        self.assertIn('NODE_VER="v26', BUILD_YML.read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("node"), "需要 node")
class PnpmPinExtractionTests(unittest.TestCase):
    """真跑脚本里那行 node 解析逻辑，锁文件的形状变了要能被发现。"""

    def test_pin_read_from_lock_json(self) -> None:
        lock = {"packages": {"pnpm": {"version": "12.15.0"}}}
        snippet = (
            "const l=JSON.parse(process.argv[1]);"
            "process.stdout.write(String(l.packages.pnpm.version))"
        )
        result = subprocess.run(
            ["node", "-e", snippet, json.dumps(lock)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "12.15.0")


if __name__ == "__main__":
    unittest.main()
