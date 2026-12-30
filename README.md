# Blake Skills

可复用、跨模型的 AI 技能库。当前正式版本 **blake-ui-motion v1.0.3**（大胆创意机制、证据关口和返工止损，保留进阶手势与性能验收）。

## blake-ui-motion

从产品目标出发设计、重构和打磨 UI/UX 与交互动效。并不要求 Apple、黑白或任何固定风格。

| 模式 | 最简调用示例 |
|---|---|
| 从 0 到 1 | 用 blake-ui-motion 设计这个产品，先给可操作的设计与动效方案，推荐最适合的一套。 |
| 现有项目重构 | 用 blake-ui-motion 大胆重构这个页面，保留全部业务，先展示高完成度交互预览与新旧对比。 |
| 已有定稿 | 用 blake-ui-motion 按已确认的设计与动效直接实现，保留业务并实测。 |

[主技能](skills/blake-ui-motion/SKILL.md) · [交互动效实验室（下载后本地打开）](skills/blake-ui-motion/assets/motion-lab.html) · [物质转移原语（下载后本地打开）](skills/blake-ui-motion/assets/material-transfer.html) · [项目经验（独立、按需引用）](projects/blake-checkin/README.md)

## 安装与更新

从 [正式 Release](https://github.com/HZ-hezh/Blake-Skills/releases/latest) 下载 `Blake-Skills-install.zip`，解压至稳定目录。Windows 双击 Install.cmd，后续双击 Update.cmd；macOS/Linux 运行 `bash install.sh`。需要 Python 3.9+（仅标准库，不自动安装运行时）。选定 AI、全局/项目安装、版本查询、卸载、回滚的完整说明见 [安装手册](INSTALL.md)。

在解压目录运行：

```powershell
.\install.ps1 -Action install
.\install.ps1 -Action update
.\install.ps1 -Action auto-enable
.\install.ps1 -Action auto-disable
```

```sh
sh install.sh install
sh install.sh update
sh install.sh auto-enable
sh install.sh auto-disable
```

- 更新器仅读取正式 Release 稳定版本和配套 SHA256 校验文件。安装前检查版本及内容，备份后替换；不默默覆盖用户修改，不访问账号凭据。
- 自动更新需主动启用，在系统支持的情况下每天至多检查一次，不在 AI 的每次对话里执行。离线仍可使用已安装内容。
- 已安装的其他副本不会因 GitHub 推送自动改变。完成安装后重启目标客户端、检查真实发现路径；避免同一个客户端加载多个同名版本。兼容环境以安装手册的官方目录依据和实际检测结果为准。
- ChatGPT 和其他支持技能上传的客户端直接下载 [技能 ZIP](https://github.com/HZ-hezh/Blake-Skills/releases/latest/download/blake-ui-motion.zip) 并导入。云端技能不由本机安装器自动写入。

## 开发与验证

源码在 `skills/blake-ui-motion/`，新技能放在 `skills/<name>/`，项目专属资料与通用入口分离。不要提交私人项目文件、真实照片、账号资料或缓存。

```bash
python tools/package.py                 # 重建确定性 ZIP 与 SHA256SUMS
python tools/package.py --check --bundle
```

修改后同步更新 VERSION、归档及发布说明；CI 验证成功后从 main 执行 Publish verified release 工作流。已有版本禁止覆盖，发布新版本。更新器消费 Release 资产而不是 main 中正在开发的版本。SHA256 能检查完整性，但不是独立的作者签名。

## 验收边界

“安装成功”不等于“任何模型都必然生成完美设计”。先以真实预览和实测行为验证审美与业务，再进入正式项目；未连接的设备和客户端不得写成已验证。
