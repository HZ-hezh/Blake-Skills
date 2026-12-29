# 安装与自动更新

## 获取文件

从 [正式 Release](https://github.com/HZ-hezh/Blake-Skills/releases/latest) 下载完整安装包，解压为可长期使用的普通目录。ZIP、SHA256SUMS、install.ps1、install.sh、tools/install.py 必须保留在原相对位置。需要 Python 3.9+（标准库，无 pip 依赖）；Windows 自动寻找 py / python3 / python，不自动下载运行时、不提权、不绕过系统的 PowerShell 执行策略。只需要手动安装技能时，也可检查 Release 中独立 ZIP 的 SHA256SUMS，解压到明确的官方路径。

## Windows

首次安装双击 Install.cmd；以后双击 Update.cmd。也可在解压目录打开 PowerShell：

```powershell
.\install.ps1 -Action install
.\install.ps1 -Action update
.\install.ps1 -Action status
.\install.ps1 -Action auto-enable
.\install.ps1 -Action auto-disable
.\install.ps1 -Action rollback
.\install.ps1 -Action uninstall
```

只针对特定工具：添加 `-Target shared`、`-Target claude`、`-Target cursor-legacy`；安装项目技能：添加 `-Project 'D:\example-project'`。已知确切目录时，用 `-SkillsDir 'D:\example-project\.agents\skills'`（不与 Target / Project 同用）。

## macOS / Linux

```sh
sh install.sh install
sh install.sh update
sh install.sh status
sh install.sh auto-enable
sh install.sh auto-disable
sh install.sh rollback
sh install.sh uninstall
```

项目示例：`sh install.sh install --project /path/to/project --target shared`。明确目标：`--target shared`、`--target claude` 或 `--target cursor-legacy`。可用 `--skills-dir /exact/skills/root` 覆盖自动识别；请先核对工具的真实目录。支持 `--bundle /path/to/release-bundle` 指定本地安装包目录。

## 目录选择与检查

检测仅依据可执行文件和已知客户端配置目录，不代表成功调用。没有检测到客户端时不自动创建无关配置，请显式选择目标。Codex、Antigravity、当前支持共享目录的 Cursor/Grok Build 默认共用一个目录；Claude Code 使用其独立官方目录（独立副本由同一个发行源同步）。发现冲突的同名全局或项目副本时停止，显示路径，不删除用户文件。旧 Cursor 版本如果只识别专用目录，显式选择 cursor-legacy；不要同时安装共享和专用副本。其他标准兼容客户端显式指定其官方技能根目录。

| 客户端 | 用户范围 | 项目范围 | 官方文档 |
|---|---|---|---|
| Codex | ~/.agents/skills | .agents/skills | [Codex Build Skills](https://developers.openai.com/codex/skills) |
| Antigravity | ~/.agents/skills（跨工具） | .agents/skills | [Antigravity Skills](https://antigravity.google/docs/skills/) |
| Claude Code | ~/.claude/skills | .claude/skills | [Claude Code Skills](https://code.claude.com/docs/en/skills) |
| Cursor / 当前 Grok Build | ~/.agents/skills 或 ~/.cursor/skills | .agents/skills 或 .cursor/skills | [官方 Agent Skills 文档](https://cursor.com/docs/context/skills)（当前会跳转 Grok Build 文档） |

实际验证时重开会话：Codex 选择 `$blake-ui-motion`，Antigravity / Claude Code / Cursor 通过其技能列表或 `/blake-ui-motion`；要求它依据 SKILL.md 先给重构初稿和业务保留清单，再核对来源路径、行为。仅客户端文件存在不算调用验证。

## 更新机制、安全与故障处理

- 手动 update 查询固定仓库正式 Release，下载独立 ZIP 和 SHA256SUMS；校验稳定语义版本与内置 VERSION 一致、SHA256、ZIP 文件路径和技能名称；不运行 ZIP 内脚本。SHA256 与 ZIP 来自同一官方 Release，不等同作者离线签名。断网时已有技能不受影响；不降级、不接受同版本不同内容的替换。
- 每个目标的备份和状态放在技能根目录的同级 .blake-skills/managed-*；仅迁移经指纹识别的既有版本。修改过的本地副本、未知副本、链接或冲突目标均停止并保留。旧版 ab6e84e / 86dcfc2 有已验证指纹。安装/更换前准备完整临时目录，校验后同文件系统更名替换，失败时回到原状态。rollback 保留当前副本并恢复上一份未改动备份，同时暂停该目标自动更新，显式 update 恢复更新；uninstall 备份后移出技能目录，不清除其他技能。
- 自动更新默认关闭，auto-enable 仅对当前已安装且未修改的目标启用。为每个用户建立一个更新控制器 ~/.blake-skills/blake-ui-motion-auto，独立于模型会话，不在每次对话联网；达到 24 小时才检查一次，即使上一轮断网也不反复请求。Windows 使用当前登录用户的 Task Scheduler（每天 09:00，非管理员）；macOS 使用用户 LaunchAgent（每天 09:00）；Linux 使用 systemd 用户 timer（daily，随用户管理器可用）。操作系统调度缺失或权限受限会明确失败并建议手动 update，不冒充开启。电脑关闭或用户会话未运行时不保证准点执行。自动更新检测到修改、回滚保持或卸载后不会静默覆盖或重新装回。
- auto-disable 先停用配置中的自动联网，再撤销该用户的本技能调度任务。status 离线显示安装版本、备份数量和上次自动检查结果。若安装脚本发生重大结构变更，重新下载完整安装包；自动更新只替换技能内容，不远程执行新的安装器代码。
- 单独 ZIP 可用于支持导入 Agent Skill 的 ChatGPT / Dot 界面；本脚本不安装云端账号技能。

调度器参考：[Windows schtasks](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks-create)、[Apple launchd](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/ScheduledJobs.html)、[systemd timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)。
