"""随包 app-updater 插件的仓库指向与回退。

应用更新页查的是 GitHub Release：本仓库（用户的 fork）发版在这里，但接手初期
还没有自己的 Release，直接查会 404 并显示成「没有发布任何版本」。所以先查本仓库，
再回退到上游打包者 sfy2022 的 Release。

这些用例只做静态校验（不联网）：改错常量或把回退删掉都会失败。
"""

from __future__ import annotations

import py_compile
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
API = REPO / "packaging/fpk/app/plugins/app-updater/dashboard/plugin_api.py"


class AppUpdaterRepoTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = API.read_text(encoding="utf-8")

    def test_primary_repo_is_this_fork(self) -> None:
        self.assertIn('REPO = "hao93/fnos-hermes-desktop"', self.text)

    def test_upstream_packager_kept_as_fallback(self) -> None:
        self.assertIn("REPOS = (REPO,", self.text)
        self.assertIn('"sfy2022/fnos-hermes-desktop"', self.text)
        self.assertIn("for repo in REPOS:", self.text)

    def test_no_hardcoded_single_release_url(self) -> None:
        # RELEASES_API 是写死单仓库时代的常量，回退逻辑上线后不应再出现
        self.assertNotIn("RELEASES_API", self.text)

    def test_module_compiles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            py_compile.compile(str(API), cfile=str(Path(tmp) / "api.pyc"), doraise=True)


if __name__ == "__main__":
    unittest.main()
