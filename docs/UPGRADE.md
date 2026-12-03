# 升级清单（同步新上游版本时按此走）

本仓库的应用版本始终等于上游 hermes-agent 的 Release tag。升级不是「装个新包」这么
简单：`cmd/install_callback` 会重新 clone `$HERMES_HOME/src`，`cmd/upgrade_callback`
会 `git fetch && reset` 并 `uv pip install`，所以**上游的行为变化会直接落到用户在跑的
实例上**。下面按「前置 → 构建 → 验收 → 回滚」四段走。

## 1. 前置（改动不可逆之前）

- [ ] 记下现用 fpk 的版本和文件名，确认 Release 附件还在（回滚要用）。
- [ ] 备份 `/vol1/@appshare/hermes-desktop/config/config.yaml` 与 `/vol1/@appdata/hermes-desktop/.env`；
      `config.yaml` 是符号链接指向 `@appshare` 实体，别备份成链接本身。
- [ ] 记录在用的 Profile：`ls /vol1/@appdata/hermes-desktop/profiles/`；每个 Profile 有独立的
      `skills/`、`plugins/`、`cron/`、`memories/`。
- [ ] 读一遍目标 Release 的 notes，专门看「What this patch changes for some setups」。
      没读懂的条目不要跳过 —— 下面第 4 节就是一次没读清楚的代价。
- [ ] 本地 `node -v` 不是构建条件（`build.sh` 要 Node >= 26，构建全在 CI 里跑，当前 NAS 上是 v18）。

## 2. 构建

- [ ] 手动 dispatch `build.yml`，`upstream_ref` 填目标 tag（例如 `v0.23.6`）。
- [ ] 只有重建**已构建过**的版本才勾 `force`；普通新 tag 不要勾。
- [ ] 构建成功后确认 `.upstream-release` / `.upstream-sha` 已被工作流回写。

## 3. 验收（装完立刻做，别等出事）

- [ ] 应用中心状态不是「未启用」；`http://<NAS_IP>:9120` 能登录。
- [ ] 模型能回话（`fallback_providers` 是否仍被识别）。
- [ ] **每一个在用的消息渠道各发一条**：飞书、QQ、微信。渠道是最容易因上游重构断掉的部分。
- [ ] 定时任务列表完整，随机挑一个手动跑一次。
- [ ] 插件页：随包插件（`app-updater`、`fnos-auth`）仍在，且没有因上游插件机制变化而失效。
- [ ] MCP（`qqmusic_playlists`、`amap`、`movipilot` 等）连接正常。
- [ ] `~/.hermes`/`$HERMES_HOME/memories/` 下的记忆文件还在，`memory.provider` 指向的插件存在。

## 4. 专项：v0.23.6 的两个破坏性变化

上游 v0.23.6 的 notes 原文列了「会影响部分部署」的两条，都命中本仓库用户：

**(a) 消息渠道插件化**：Feishu/Lark、QQ Bot、钉钉、微信从 core 移出，改为插件。
已有 home 会自动装插件；飞书默认装好但「保持空闲直到被配置」。→ 升级后必须逐渠道发一条
消息确认，不要假设配置自动迁移。

**(b) 记忆提供器移除**：ByteRover 与 RetainDB 两个 provider 被删除。
本机的 `config.yaml` 当前是 `memory: provider: byterover`（内置 provider 的默认值是 `""`＝
只用内置记忆）。升级前改成空值或换一个还在目录里的 provider，否则启动会报 provider
不存在；`.brv/` 下的知识树数据不会被删除，但 `brv_*` 工具会消失。

> 这两条按 v0.23.6 Release notes 记录；具体到某个 home 的真实表现，以升级后第一次
> 启动的日志为准，不要凭 notes 断言。

## 5. 回滚

- [ ] 应用中心「手动安装」选旧版本 fpk 覆盖安装即可，`@appdata`（会话、配置、Profile）保留。
- [ ] 若新版把 `config.yaml` 写坏了，用第 1 步的备份覆盖实体文件后重启 gateway。
- [ ] 回滚后再跑一遍第 3 节的渠道验收。
