# 随包内置说明（VENDOR）

本目录不是本仓库原创代码，而是从上游插件目录取回的 **ByteRover 记忆 provider**，
用于抵消「上游把 byterover 从 core 移出」带来的删除风险。

| 项 | 值 |
|---|---|
| 来源仓库 | https://github.com/NousResearch/hermes-labs-plugins |
| 来源子目录 | `byterover/` |
| 固定 commit | `12f341eeec7de7dda9d31f7d064cd700c779207a` |
| 插件版本 | `2.0.0`（`plugin.yaml`） |
| 对应目录条目 | `plugin-catalog/byterover.yaml`（hermes-agent v0.23.6 起） |
| `__init__.py` 的 SHA256 | `c1757a8e09899d4bf394edc1139f5034ece80b2aba13a1db96ec22919d0370fd` |
| 取回时点 | 2026-12-04 |

取回时这份 `__init__.py`（285 行）与 hermes-agent `v0.23.4` 内置的
`plugins/memory/byterover/__init__.py` **逐字节相同**，所以随包下发不会改变现有行为：
provider 名、`memory.byterover` 配置键、工具名（`brv_query` / `brv_curate` / `brv_status`）、
数据目录（`$HERMES_HOME/byterover`）全部沿用。

## 为什么放这里

上游 v0.23.6 把 byterover 从 `plugins/memory/` 删除，改成插件目录条目：已有 home 会在
`hermes update` 或 agent 启动时自动从目录安装。但这条自动迁移依赖 **GitHub 可达**
（按固定 sha 下载）并且受该 home 的 lazy-install 开关约束；本应用每次升级都会重新
clone 源码树，把 provider 随包分发可以彻底去掉这个网络依赖。

## 部署位置

`cmd/install_callback` / `cmd/upgrade_callback` 的 `deploy_bundled_plugins` 会把它复制到
`$HERMES_HOME/plugins/byterover`（用户插件目录）。

**只装用户插件目录，不进 `src/plugins/`**：记忆 provider 的发现顺序是
「bundled `plugins/memory/<name>` 优先，其次用户插件」，把它放进 `src/plugins/<name>`
会被当作普通 bundled 插件加载一次，而它没有桌面 half，没有意义。

## 如何刷新这份代码

```bash
SHA=<新的 commit>
for f in __init__.py plugin.yaml README.md; do
  curl -sL "https://raw.githubusercontent.com/NousResearch/hermes-labs-plugins/$SHA/byterover/$f" \
    -o packaging/fpk/app/plugins/byterover/$f
done
sha256sum packaging/fpk/app/plugins/byterover/__init__.py   # 更新本文件的记录
```

刷新后跑一次：`python3 -m unittest discover -s tests`（`test_bundled_plugins.py` 会校验
`plugin.yaml` 的 `name` / `config_keys` 没有被改掉）。
