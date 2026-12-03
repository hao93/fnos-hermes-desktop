# 本地补丁（相对上游 hermes-agent）

这里存放**针对上游源码**的改动。注意区分两类修复：

| 位置 | 是否随包生效 | 升级上游后 |
|---|---|---|
| `packaging/fpk/cmd/main` 等打包脚本 | 随 fpk 一起分发，构建即生效 | 不需要重打，随本仓库演进 |
| `docs/patches/*.patch`（本目录） | **不自动应用**，仅供人工重打 | 每次同步上游 tag 后需重新 apply |

## 0001-gateway-status-sync-app-pid.patch

**上游问题**：`gateway/status.py:write_pid_file()` 只写 `state/gateway.pid`。Hermes
自行重启（Dashboard 重启、`/restart`、改配置后的重启、更新守护）时，替换进程由
detached watcher 拉起，从不回写 `$HERMES_HOME/app.pid`，于是 fnOS 应用中心的
`cmd/main status` 判定「未启用」，而 9120 其实在正常服务；用户点「启用」还会把
健康的 gateway 杀掉重开。

**改动**：`write_pid_file()` 成功后顺带把当前 PID 镜像写入同目录的 `app.pid`，
且只在打包层已经创建该文件时才写（`app.pid` 是符号链接或不存在时不动），普通
非打包安装不受影响。

**为什么放这里而不是构建时自动打**：上游 `gateway/status.py` 会随版本变化，
自动应用的补丁一旦冲突就会让构建失败。打包层已用 `cmd/main` 的
`adopt_live_gateway` 兜住同一症状（见 `docs/CURRENT-STATE.md` 的「本地补丁」一节），
所以这里按「记录 + 手动重打」处理。

**重打方式**（在上游源码根目录，须与目标 tag 对齐）：

```bash
patch -p1 --dry-run < docs/patches/0001-gateway-status-sync-app-pid.patch   # 先试
patch -p1 < docs/patches/0001-gateway-status-sync-app-pid.patch
```

**验证**：`patch --dry-run` 对 `v0.23.4` 无 offset，对 `v0.23.6` 有 4 行 offset
（hunk 偏移不影响语义）。打完后重启 gateway，确认 `$HERMES_HOME/app.pid` 与
`$HERMES_HOME/state/gateway.pid` 中的 pid 一致。
