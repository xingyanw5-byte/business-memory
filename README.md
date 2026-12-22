# Business Memory · 让 Codex 记住你纠正过的事

**[下载安装包](https://github.com/xingyanw5-byte/business-memory/releases/latest/download/business-memory.zip)　·　[安装与使用指南](docs/guide.md)　·　[查看实测](docs/trial.md)　·　[设计与取舍](docs/research.md)**

你在一个会话里改过的周报格式，下次开新会话还得再教一遍吗？

Business Memory 是一个 Codex Skill。开启自动模式后，你照常说话，Codex 会按项目查找经验，也可以把明确、可复用的新纠正写进本机知识库。临时例外留在当次对话。遇到会改变旧结论的规则，先看哪些案例受影响，再决定是否替换。

## 第一次使用

需要支持本地 Skill 和脚本执行的 Codex，以及 [Python 3.10 或更高版本](https://www.python.org/downloads/)。只使用 Python 标准库，沿用当前会话的模型，无需再配 API Key。

**Windows**　下载并解压完整的 [business-memory.zip](https://github.com/xingyanw5-byte/business-memory/releases/latest/download/business-memory.zip)。打开解压后的文件夹，双击 **`install.cmd`**，选 **1** 安装并开启自动模式。看到自检通过后新建 Codex 会话。只想看看效果可先选 **5**，临时演示不写入个人库。

**macOS / Linux**　在解压目录的终端运行 `python3 -X utf8 install.py --auto`。也可以在 Windows 终端运行 `py -3 -X utf8 install.py --auto`。只安装 Skill 就去掉 `--auto`。

> [!IMPORTANT]
> 自动模式会给当前用户的 Codex 全局 `AGENTS.md` 追加一段可移除的指令，适用于该用户的新会话。只有安装 Skill 文件夹时，不会添加这段指令。开启后，相关知识会进入模型上下文。请勿输入密钥、个人身份信息或未经授权的工作资料。

## 用两次对话验证

**第一次，纠正一个长期做法**

> 风铃售后周报的列顺序你搞反了，以后统一按工单号、等待天数、跟进岗位这三列排。

成功写入时，回答会说明记住了什么并给出编号。这条示例会保存在你自己的库里。

**新建会话，不再提示列名**

> 给我做个风铃售后周报的空表头。

| 工单号 | 等待天数 | 跟进岗位 |
| --- | --- | --- |
| | | |

再试一句“只有这次临时改成两列，跟进岗位在前，工单号在后”。当次表头应改变，长期偏好仍为三列。可继续问“查一下风铃项目保存的周报格式和编号”确认。

## 它能学什么

| 当你这样说 | 预期行为 |
| --- | --- |
| “以后这份日报先写结论，再写跟进人。” | 记下该项目的工作偏好 |
| “包裹签收只能证明收到了货。没有退款凭证，状态应写待核实。” | 用条件和正反例保存判断，缺少证据时指出缺项 |
| “这条规则改了会影响哪些旧案例？先别保存。” | 预览会改变的判断，保留旧规则 |
| “查看知识库，按项目列出我纠正过的事。” | 检索有效经验，给出来源和编号 |
| “导出我的业务知识库。” | 在本机生成支持搜索和筛选的 HTML 快照 |
| “本次不用知识库，也不要记。” | 跳过本次检索和学习 |

![从临时库导出的虚构门店示例，展示周报顺序、访客定义、退款判断与库存流程](docs/demo.png)

*截图来自两个虚构项目的独立临时库。新用户从空库开始，已有用户继续使用本机数据。*

## 数据与边界

- 本地脚本不联网。知识以明文 SQLite 保存在 `~/.business-memory/`，导出页和备份同样属于个人资料。安装包只含工具、文档和虚构案例。模型仍会收到任务所需的内容。
- 自动检索由 Codex 按[全局指令](https://developers.openai.com/codex/guides/agents-md/)发起。没有后台常驻程序，不扫描旧对话。模型、项目指令、脚本权限可能影响触发，无法保证每轮都执行。
- 检索按项目、标题、标签和关键词筛选。模型判断语义，本地程序检查条件、重复项与案例。项目之间是逻辑隔离，同一系统账号下不提供多用户权限控制。
- Windows 再次运行 `install.cmd` 选 **3** 自检，选 **4** 关闭自动模式。关闭后保留已保存内容。其他平台见[使用指南](docs/guide.md)。

## 想了解实现

[Skill 入口](skills/business-memory/SKILL.md) · [自动学习](skills/business-memory/references/automatic.md) · [知识版本](skills/business-memory/references/knowledge.md) · [规则与案例](skills/business-memory/references/proposals.md)

```sh
python -X utf8 skills/business-memory/scripts/memory.py demo
python -X utf8 -m unittest discover -s tests -v
```

演示预置结构化事实，测试覆盖安装、检索、重复纠错、变更检查和回放。模型对未见文本的理解需单独验证。项目使用 AI 辅助开发。
