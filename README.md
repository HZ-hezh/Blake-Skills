# Blake Skills

Blake 的 AI 技能集合。把可复用的方法整理为独立的 Agent Skills，按任务加载，避免重复规则与上下文。

## 技能列表

| 技能 | 用途 | 下载 |
| --- | --- | --- |
| [blake-ui-motion](skills/blake-ui-motion/SKILL.md) | 根据产品选择 UI 布局、视觉风格与动画；减少返工；用可视化证据验收 | [ZIP](blake-ui-motion.zip) |

## 使用方法

### ChatGPT / Dot

下载上面的技能 ZIP。在 ChatGPT 支持上传技能的工作区，打开 Skills → Add → Upload，选择 ZIP。当前 Dot 如果已安装该技能，直接使用，无需重复上传。手动调用或在聊天中提出 UI 设计、排版、动效需求即可让支持技能的客户端按匹配规则加载。

### Windows：Codex 与 Antigravity

在 PowerShell 执行（需要 Git；只安装这一项，不安装其他技能）：

```powershell
git clone https://github.com/HZ-hezh/Blake-Skills.git
$dest = Join-Path $HOME '.agents/skills'
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item -Path '.\Blake-Skills\skills\blake-ui-motion' -Destination $dest -Recurse
```

确认 `$HOME\.agents\skills\blake-ui-motion\SKILL.md` 存在。重新打开会话并检查技能列表。也可把整个技能目录放入项目的 `.agents/skills/`，仅给该项目使用。已有同名技能时，先备份并比对，再替换整目录，避免旧参考文件残留。不要重复安装到多个全局目录。

- Codex：在聊天输入 `$blake-ui-motion` 并描述任务，也可在技能选择器中选取。
- Antigravity：输入 `/blake-ui-motion` 并描述任务，或直接提出匹配的需求。
- 其他 Agent Skills 兼容工具：按工具的技能目录规则复制整个文件夹。

安装不等于执行成功；以目标客户端确实找到技能并在真实任务中采用为准。

### 示例

> 使用 blake-ui-motion 优化这个 App 的首页排版和动画。先保留功能与已确认的参考，做出可点击的预览。方向确认后再改正式项目，用录屏和测试验证。

> 使用 blake-ui-motion 设计仓储看板。优先信息密度和异常识别，不要套用打卡 App 的配色或动画。

## 仓库结构

```
Blake-Skills/
├── README.md
├── skills/
│   └── blake-ui-motion/
│       ├── SKILL.md
│       └── references/
│           ├── layout.md
│           ├── motion.md
│           ├── handoff.md
│           └── checkin.md
└── blake-ui-motion.zip
```

以后新增技能：在 `skills/` 下创建独立文件夹，保持 `SKILL.md` 与所引用文件完整，更新表格和对应 ZIP。每次更新源文件后同步重打 ZIP；已安装的客户端需要更新副本，不会因为 GitHub 提交自动同步。

官方文档：[ChatGPT Skills](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) · [Codex Skills](https://developers.openai.com/codex/skills) · [Antigravity Skills](https://antigravity.google/docs/skills/)
