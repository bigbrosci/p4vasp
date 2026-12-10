# Changelog / 版本记录

p4vasp-py3 uses [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`.
The number lives in one place, `lib/p4vasp/version.py`; About and `p4v --version` show it.
Detailed notes per day stay in `agent/update_history/`.

p4vasp-py3 使用语义化版本号 `主.次.修订`。版本号只写在 `lib/p4vasp/version.py`，About 窗口和 `p4v --version` 显示它；每日详细记录仍在 `agent/update_history/`。

## Rules / 规则

Every published update gets a new version. 每次发布更新都升一个版本号：

| Change / 改动 | Bump / 升级 | Example / 例 |
|---|---|---|
| Bug fix, wording, docs, tests / 修 bug、文字、文档、测试 | PATCH 修订号 | 1.0.0 → 1.0.1 |
| New feature or visible UI change the user asked for / 用户要求的新功能或可见界面变化 | MINOR 次版本 | 1.0.1 → 1.1.0 |
| Breaking: settings, saved files or commands no longer compatible / 不兼容：设置、保存文件或命令无法沿用 | MAJOR 主版本 | 1.1.0 → 2.0.0 |

Steps for each update / 每次更新的步骤:

1. Set `VERSION` and `RELEASE_DATE` in `lib/p4vasp/version.py`. 改 `lib/p4vasp/version.py`。
2. Add a section at the top of this file. 在本文件顶部加一节。
3. Write the update note and update `agent/memory.md`. 写更新记录、更新 memory。
4. Commit, then tag the commit `vX.Y.Z` and push the branch and the tag. 提交，打 tag `vX.Y.Z`，推送分支和 tag。
5. Windows packages built from a tagged commit carry `VERSION.txt`. 从该提交打的 Windows 包内含 `VERSION.txt`。

Several changes made together in one update share one version; use the highest bump among them.
同一次更新包含多项改动时只升一次，按其中最高的级别。

## [1.1.0] - 2026-12-10

- New sidebar button **AI chat** (between STM and Models): shows a summary of the current model in the main window with Copy and Refresh, to paste into ChatGPT, Claude or another chat. Replaces the Edit › Copy for ChatGPT... dialog (now Edit › AI chat). Nothing is uploaded.
  新增左侧 **AI chat** 按钮（STM 与 Models 之间）：主窗口显示当前体系摘要，带 Copy 与 Refresh，复制后粘贴到 ChatGPT、Claude 等对话；取代 Edit › Copy for ChatGPT... 对话框（菜单改为 Edit › AI chat）。不联网上传。

## [1.0.0] - 2026-12-10

First numbered release of p4vasp-py3 (Python 3 / GTK3), counting everything up to this date.
p4vasp-py3（Python 3 / GTK3）第一个正式编号版本，包含截至今日的全部改动。

- Modern look: gradient 3D view with cached sphere sprites, light/dark/follow-system theme, vector icons, macOS-style sidebar tiles, softer on-screen plots (exports unchanged).
  现代外观：渐变 3D 视图（球体缓存、流畅拖动）、浅色／深色／跟随系统主题、矢量图标、macOS 风格侧栏图标、屏幕图形柔和配色（导出不变）。
- Settings menu lists General and Elements; Help is renamed About. Settings 菜单直接列 General／Elements；Help 改名 About。
- Version number in About, `p4v --version`, and Windows `VERSION.txt`. About、`p4v --version` 及 Windows 包显示版本号。
- Earlier work in this release (see `agent/update_history/`): Python 3 port, GTK3 interface, Models (bulk, surface, gas phase, NEB, Materials Project import), DOS analysis, POTCAR generation, resource hub, command-line tools, Windows portable build.
  此前已有（见更新记录）：Python 3 移植、GTK3 界面、Models（体相、表面、气相、NEB、Materials Project 导入）、DOS 分析、POTCAR 生成、资源页、命令行工具、Windows 便携版。
