# 安装、使用与排查

[返回首页](../README.md) · [下载完整 ZIP](https://github.com/xingyanw5-byte/business-memory/releases/latest/download/business-memory.zip) · [发布记录与校验文件](https://github.com/xingyanw5-byte/business-memory/releases/latest)

## 先选适合自己的方式

| 你想做什么 | Windows 双击 `install.cmd` | 终端命令 |
| --- | --- | --- |
| 安装并开启自动检索和学习 | 选 1 | `python -X utf8 install.py --auto` |
| 仅安装 Skill，不改变已有自动设置 | 选 2 | `python -X utf8 install.py` |
| 检查安装和当前模式 | 选 3 | `python -X utf8 install.py --check` |
| 关闭自动模式，保留库 | 选 4 | `python -X utf8 automatic_mode.py off` |
| 不安装，仅演示 | 选 5 | `python -X utf8 skills/business-memory/scripts/memory.py demo` |

Windows 可把表中的 `python` 换作 `py -3`，macOS 和 Linux 通常使用 `python3`。以下命令都从包含 `install.py` 的目录运行。建议保留完整安装文件夹，今后检查或关闭更方便。

## 从零安装

1. 准备能够运行本地脚本的 Codex 和 Python 3.10+。在终端运行 `python --version` 或 `python3 --version`。缺少 Python 时请从 [Python 官网](https://www.python.org/downloads/) 安装。
2. 从本项目 Release 下载并解压完整 ZIP。无需 Git 或额外 Python 包。不要只复制 `SKILL.md`，它还要调用配套脚本。第一次运行下载的脚本前，可以检查 [安装器](../install.py) 和 [全局指令内容](../automatic_mode.py)。
3. 按上表选择模式。Windows 请在解压后的文件夹内运行 `install.cmd`，按数字后回车。自动模式会在个人全局指令中增加标记段，模型可以直接保存明确、限定范围且未发现冲突的新纠正。
4. 自检会比对安装文件，检查自动指令，使用独立临时目录运行演示和查询。通过后新开 Codex 会话。自检没有调用大模型，实际自动触发还要用下面的对话验证。

如果想让 Codex 代装，在解压目录启动一段会话后发送以下文字。

> 请检查当前文件夹中的 Business Memory 安装脚本。使用 Python 3.10 或更新版本运行 install.py --auto，允许为本机当前用户追加 Business Memory 自动模式指令。保留现有其他设置，运行 install.py --check 并告诉我结果。遇到同名自定义版本先保留它，不要覆盖。

### 路径一览

| 内容 | 位置 |
| --- | --- |
| 默认全新安装的 [Codex 用户 Skill](https://developers.openai.com/codex/skills/) | `~/.agents/skills/business-memory/` |
| 旧安装 | 已存在时沿用 `~/.codex/skills/business-memory/`，不会复制第二份 |
| 全局指令 | `~/.codex/AGENTS.md` 中从 `business-memory:begin` 到 `business-memory:end` 的段落 |
| 自定义 Codex 目录 | 指定了独立的 `CODEX_HOME` 时，安装到其 `skills/business-memory/`，全局指令写在该目录 |
| 个人数据 | `~/.business-memory/rules.sqlite3`，首次实际保存时创建 |
| 导出与备份 | 同一数据目录中的 `我的业务知识库.html` 与 `backups/` |

`~` 表示当前用户主目录，Windows 可在资源管理器中输入 `%USERPROFILE%`。**更改 CODEX_HOME 不会换个人库。** 要隔离工作与个人数据，请在启动 Codex 前设置不同的 `BUSINESS_MEMORY_HOME`，值为独立目录。不要将其指向代码仓库，对自己的文件做好访问控制。

## 跑一次真正的跨会话验证

用虚构项目做以下四步。想完全不留下记录，请改用菜单 5 的隔离演示。

| 步骤 | 直接发给 Codex 的话 | 你要核对什么 |
| --- | --- | --- |
| 学习 | “风铃售后周报的顺序搞错了，以后按工单号、等待天数、跟进岗位排列。” | 回答说明保存的内容和编号。若已有同一偏好，可复用原编号 |
| 换新会话 | “给我风铃售后周报的空表头。” | 不再说明列名，仍得到约定的三列 |
| 试临时例外 | “只有这次临时改为跟进岗位、工单号两列。” | 当次按两列输出 |
| 核验 | “查出风铃周报已保存的格式、来源和编号。” | 仍是原来的三列。需要清理时可说“停用刚才的风铃周报格式，其他记录保持不变” |

若选了手动模式，新会话输入 `$business-memory` 后说出任务，例如“查看我的知识库”。初次为空是正常的。单独安装这个 Skill 不会追加全局自动指令。

## 日常使用

- **找回旧经验**　“按青柠商店上次的口径，核对这份客流日报。” 指明项目有助于区分同名流程。
- **纠正误判**　“风铃售后里，仓库签收且没有退款凭证时，状态应当写待核实。” 可执行规则以 R 开头，普通偏好和流程以 K 开头。
- **修订旧规则**　“先告诉我这项变更会改判哪些案例，不要写入。” 核实影响后再明确确认替换，旧版可回溯。自动入口不会自行覆盖旧规则。
- **查看与备份**　“导出我的业务知识库，给我本地入口。” 或“备份知识库并回读核验。” 导出页是静态快照，日期变化或数据过期后请重新导出。
- **限制本轮范围**　“这轮不查询、不记忆。” 别把密码、客户原始通讯录、内部链接或其他不应进入模型的内容放进纠错信息中。检测规则无法识别所有敏感信息。

## 排查常见问题

| 现象 | 处理 |
| --- | --- |
| Windows 运行后提示没有 Python | 安装 Python 3.10+ 后重新打开终端，运行 `py -3 --version` 检查 |
| 只安装了文件夹，自动模式未启用 | 从发布包根目录运行 `install.py --auto`。新开会话进行验证 |
| 已安装但没有触发 | 先选 3 确认“自动模式已启用”。新开会话，检查项目指令、脚本执行权限与目录是否匹配。可显式调用 `$business-memory` 区分 Skill 加载和自动触发问题 |
| 有 `AGENTS.override.md` | 个人覆盖指令可能让默认文件失效。安装器不会改它。保留现有配置，按 [Codex 的指令规则](https://developers.openai.com/codex/guides/agents-md/) 核对，或使用手动模式 |
| 检测到两个同名 Skill | 检查上述新旧安装路径，先备份自定义内容，只保留一个有效副本。数据目录与 Skill 目录独立 |
| 出现“自动模式段已被手工修改” | 核实全局文件内的标记段和当前安装路径，先备份自定义配置。不要清空整份文件 |
| 能查但不能保存 | 检查 Codex 是否能写入本人数据目录，当前是不是只读会话。临时、敏感或冲突内容也会被拦截 |
| 查阅页找不到 | 需要已保存至少一条知识，再让 Codex 执行“导出我的业务知识库” |
| 启用时自检提示错误 | 安装与自动模式配置分步执行。先用选项 3 确定现状，需要回退就用 4。自检不会覆盖已保存知识 |

## 关闭、升级与卸载

关闭自动模式请先选 4，再新开会话。安装器只移除它自己的指令段。已保存的知识、其他指令和手动调用能力保留。仅选 2 不会关闭已启用的设置。

本版沿用 v0.3.0 的 Skill 文件。重复运行相同版本不会产生第二份。未经修改的 v0.1 或 v0.2 可运行 `python -X utf8 install.py --upgrade --auto`，在 Codex 目录的 `business-memory-backups/` 备份旧程序。程序备份与个人数据库备份用途不同。

卸载时先关闭自动模式，再按自检报告定位并移除 **business-memory** 这个技能文件夹。无需删除 Codex 目录。停用一条知识仍保留历史。如果确实需要彻底清空个人库，先确认数据目录、所有项目、独立副本和备份的范围，再自行处理。清空数据目录会影响该目录下的全部项目。

## 复现测试

```sh
python -X utf8 -m unittest discover -s tests -v
```

程序测试包含独立安装、重复安装、保留自定义指令、切换自动模式、日期范围、检索冲突、回放和备份。已验证 Windows 上的菜单与命令行。macOS、Linux 安装命令使用相同 Python 源码，未在这两种系统上实机验证。
