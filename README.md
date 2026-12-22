# Business Memory for Codex

**Correct a mistake once. Start a new chat and check whether the correction sticks.**

[Download ZIP](https://github.com/xingyanw5-byte/business-memory/releases/latest/download/business-memory.zip) · [Setup guide](docs/guide.md) · [Test notes](docs/trial.md) · [Design decisions](docs/research.md)

Business Memory is a Codex skill that saves project preferences, workflows and decision rules in a local SQLite database. With automatic mode enabled, Codex can look up relevant notes and learn from direct corrections without a special command.

## Try it in two chats

**Chat 1** · “You reversed the columns again. For Harbor Support, always list ticket ID, days waiting, then owner.”

Codex can save the preference under Harbor Support and give you an entry ID.

**New chat** · “Give me a blank Harbor Support weekly report.”

| Ticket ID | Days waiting | Owner |
| --- | --- | --- |
| | | |

Now try “Just this time, show the owner first.” The current report should change while the saved order stays the same.

## Install

You need a local Codex client that can run scripts and [Python 3.10+](https://www.python.org/downloads/). The scripts use the standard library and the model already available in your Codex session. No extra API key is needed.

**Windows** · Extract the [full ZIP](https://github.com/xingyanw5-byte/business-memory/releases/latest/download/business-memory.zip), double-click **`install.cmd`**, and choose **1**. After the checks pass, open a new Codex chat. Choose **5** instead to run a temporary demo without installing anything.

**macOS or Linux** · From the extracted directory, run the installer.

```sh
python3 -X utf8 install.py --auto
```

On Windows you can also use `py -3 -X utf8 install.py --auto`. Omit `--auto` for a manual installation. For an existing installation, read the [upgrade instructions](docs/guide.md) first.

> [!IMPORTANT]
> Automatic mode adds a removable section to your personal Codex `AGENTS.md`. Matching notes enter model context. Avoid storing secrets, identifying customer details or confidential material you cannot share with the model.

## What gets remembered?

| Request | Expected behavior |
| --- | --- |
| “Include the owner in every handoff for this project.” | Save a project preference and return its ID. |
| “A signed delivery receipt alone cannot confirm a refund.” | Capture the decision with examples and ask for any missing evidence. |
| “Which earlier decisions would change if we used this rule?” | Preview affected cases before replacing a rule. |
| “Show me what changed since the first version.” | Trace previous versions and their sources. |
| “Export my business memory.” | Create a searchable HTML snapshot on this computer. |
| “Skip memory for this request.” | Skip lookup and learning for the turn. |

![A local snapshot with fictional support and retail notes, filters and a refund rule](docs/demo.png)

*The screenshot uses fictional projects in a temporary database. A fresh installation starts empty.*

## How it works

1. Codex extracts relevant facts from the conversation. Project names, tags and terms narrow the search.
2. The local scripts check conditions, duplicates and conflicts. A rule can include counterexamples that catch an overly broad change.
3. A preview shows which previous decisions would change. Approved replacements retain their history.

Automatic mode relies on [Codex instructions](https://developers.openai.com/codex/guides/agents-md/). The model, project instructions and tool permissions can affect whether it runs. There is no background listener or scan of earlier chats.

## Privacy and control

The scripts run locally. The default store is plaintext SQLite under `~/.business-memory/`. Snapshots and backups are private, too. Projects provide logical separation within one account. Use separate data directories when you need separate stores.

On Windows choose **3** to check setup or **4** to disable automatic mode. Saved entries remain available. See the [guide](docs/guide.md) for command-line alternatives, backups and removal.

## Development

[Skill instructions](skills/business-memory/SKILL.md) · [Automatic learning](skills/business-memory/references/automatic.md) · [Notes](skills/business-memory/references/knowledge.md) · [Decision rules](skills/business-memory/references/proposals.md)

```sh
python -X utf8 skills/business-memory/scripts/memory.py demo
python -X utf8 -m unittest discover -s tests -v
```

The demo uses predefined facts. The tests verify program behavior. Evaluating the model's interpretation of new text requires separate trials. Developed with AI assistance.

## What's new in v0.4.1

Lookup now includes matching aliases and gives higher retrieval priority to related identifier spellings such as AB-210 and AB210. Leading zeros stay distinct. A formatting match is a search hint. Always check the project policy before treating two codes as equivalent. See the upgrade option in the [setup guide](docs/guide.md).
