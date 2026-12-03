"""随包内置插件的契约：记忆 provider 的 vendoring 与部署位置。

背景：上游 v0.23.6 把 byterover 从 `plugins/memory/` 移出，改为插件目录条目
（`plugin-catalog/byterover.yaml`，源码在 NousResearch/hermes-labs-plugins）。
自动迁移依赖 GitHub 可达，而本应用每次升级都会重新 clone 源码树，所以把 provider
随包分发，去掉这个网络依赖。

这些用例守住三件事：
  * 随包的 byterover 仍然是可用的记忆 provider，且配置键/名字没被改掉；
  * `VENDOR.md` 记录的 sha256 与实际文件一致（刷新代码但忘了记录会失败）；
  * install/upgrade 只把记忆 provider 部署到用户插件目录 —— 记忆 provider 的发现
    顺序是「bundled `plugins/memory/<name>` 优先，其次用户插件」，放进
    `src/plugins/<name>` 会被当成普通 bundled 插件重复加载。
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FPK = REPO / "packaging" / "fpk"
PLUGINS = FPK / "app" / "plugins"
CMD = FPK / "cmd"


def parse_plugin_yaml(path: Path) -> dict[str, str]:
    """Minimal ``key: value`` reader — the repo test suite is stdlib-only."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.+?)\s*$", line)
        if match:
            values[match.group(1)] = match.group(2).strip("\"'")
    return values


class BundledPluginTests(unittest.TestCase):
    def test_every_bundled_plugin_has_a_manifest(self) -> None:
        for plugin in sorted(p for p in PLUGINS.iterdir() if p.is_dir()):
            with self.subTest(plugin=plugin.name):
                manifest = plugin / "plugin.yaml"
                self.assertTrue(manifest.is_file(), f"{plugin.name} 缺少 plugin.yaml")
                values = parse_plugin_yaml(manifest)
                self.assertEqual(values.get("name"), plugin.name)
                self.assertTrue(values.get("version"), "plugin.yaml 缺少 version")

    def test_byterover_is_a_memory_provider(self) -> None:
        plugin = PLUGINS / "byterover"
        init = (plugin / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("MemoryProvider", init, "byterover 不再是 MemoryProvider 实现")
        values = parse_plugin_yaml(plugin / "plugin.yaml")
        self.assertEqual(values.get("name"), "byterover")
        self.assertTrue(
            values.get("version", "").startswith("2."),
            f"预期插件目录里的 2.x 版本，实际 {values.get('version')!r}",
        )

    def test_byterover_config_keys_are_unchanged(self) -> None:
        # 旧配置写的是 memory.byterover；键改名等于让用户静默丢配置。
        manifest = (PLUGINS / "byterover" / "plugin.yaml").read_text(encoding="utf-8")
        self.assertIn("memory.byterover", manifest)
        self.assertIn("memory.provider_config", manifest)

    def test_vendor_recorded_sha256_matches_file(self) -> None:
        vendor = (PLUGINS / "byterover" / "VENDOR.md").read_text(encoding="utf-8")
        recorded = re.search(r"\b([0-9a-f]{64})\b", vendor)
        self.assertIsNotNone(recorded, "VENDOR.md 缺少 __init__.py 的 sha256 记录")
        actual = hashlib.sha256(
            (PLUGINS / "byterover" / "__init__.py").read_bytes()
        ).hexdigest()
        self.assertEqual(
            recorded.group(1),
            actual,
            "byterover/__init__.py 与 VENDOR.md 记录的 sha256 不一致 —— 刷新代码后请更新记录",
        )

    def test_vendor_records_upstream_pin(self) -> None:
        vendor = (PLUGINS / "byterover" / "VENDOR.md").read_text(encoding="utf-8")
        self.assertIn("NousResearch/hermes-labs-plugins", vendor)
        self.assertRegex(vendor, r"\b[0-9a-f]{40}\b", "VENDOR.md 未记录上游 commit")

    def test_memory_provider_deploys_only_to_user_plugins(self) -> None:
        install = (CMD / "install_callback").read_text(encoding="utf-8")
        upgrade = (CMD / "upgrade_callback").read_text(encoding="utf-8")
        for name, text in (("install_callback", install), ("upgrade_callback", upgrade)):
            with self.subTest(script=name):
                self.assertIn("is_memory_provider_dir", text)
        # install 的落点是 ${dst}，upgrade 的落点是 ${DATA_DIR}/plugins/${name}
        self.assertIn('targets=("${dst}")', install)
        self.assertIn('targets=("${DATA_DIR}/plugins/${name}")', upgrade)


@unittest.skipUnless(shutil.which("bash"), "需要 bash")
class CallbackSyntaxTests(unittest.TestCase):
    def test_lifecycle_scripts_parse(self) -> None:
        for name in ("install_callback", "upgrade_callback", "main"):
            with self.subTest(script=name):
                result = subprocess.run(
                    ["bash", "-n", str(CMD / name)],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
