# Blake Skills

[blake-ui-motion](skills/blake-ui-motion/SKILL.md) 用于界面设计、排版、动效、原型评审与开发交接。根据受众、设备、信息密度和已有参考选择视觉方向。可以设计密集的仓储看板、活泼的活动页或克制的记录工具。

## Windows 安装与更新

1. [下载完整仓库](https://github.com/HZ-hezh/Blake-Skills/archive/refs/heads/main.zip)，解压后双击 **Install.cmd**。它使用同目录的技能 ZIP，支持离线安装，无需 Git、Python 或管理员权限。
2. 保留解压后的目录。以后双击 **Update.cmd**，按需从本仓库 main 下载最新的 blake-ui-motion.zip。只更新该技能，内容相同会跳过。启动器或包结构改变时重新下载完整仓库。
3. 默认安装到用户目录下的 `.agents/skills/blake-ui-motion`。新开会话，在 Codex 或 Antigravity 中查看技能列表，要求使用 blake-ui-motion 完成一次小任务。检查实际加载路径，避免在多个目录重复安装。

两个入口调用 install.ps1。若设备策略阻止 PowerShell 脚本，按组织要求处理，或将技能 ZIP 中的 blake-ui-motion 文件夹手动放到目标技能目录。自定义安装位置时，在 PowerShell 运行下列命令，将路径改为实际技能根目录。

```powershell
.\install.ps1 -SkillsDir 'D:\example\.agents\skills'
.\install.ps1 -Update -SkillsDir 'D:\example\.agents\skills'
```

- 替换已知旧版前，在技能根目录的同级目录 `.blake-skills` 保存备份和版本指纹。手工安装的旧版仅自动识别原始 ab6e84e 版本。未知副本或本地修改会停止更新，先比对并移出自定义副本。恢复时将当前副本移出扫描目录，再将备份目录改名为 blake-ui-motion 放回。
- 更新时仅从固定地址下载技能包，检查文件清单、大小和名称。指纹用于判断本地差异，不提供发布者签名验证。只安装信任的版本。
- [Codex 技能说明](https://developers.openai.com/codex/skills) · [Antigravity 技能说明](https://antigravity.google/docs/skills/)

## ChatGPT / dot

下载 [blake-ui-motion.zip](blake-ui-motion.zip)，在支持技能导入的客户端上传。已安装的云端副本需单独更新。Windows 启动器仅管理本机目录。

## 项目经验

[照片打卡项目](projects/blake-checkin/README.md) 独立保存，仅在相关项目中按需作为上下文提供。通用技能包不含项目案例、照片、业务数据或旧交接文档。

## 发布

以 skills/blake-ui-motion 下的文件为准。运行 `python tools/package.py` 校验目录并重建技能 ZIP。修改文件结构时同时调整打包清单和安装器。提交至 main 后，使用 GitHub Actions 自动重建有差异的 ZIP。若未启用 Actions、写入受限或分支受保护，请手工重建 ZIP 并将其与源文件一起提交。已有客户端仍需主动更新。
