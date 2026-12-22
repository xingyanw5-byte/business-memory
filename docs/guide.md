# Installation and everyday use

[Home](../README.md) · [Download the full package](https://github.com/xingyanw5-byte/business-memory/releases/latest/download/business-memory.zip) · [Release notes and checksum](https://github.com/xingyanw5-byte/business-memory/releases/latest)

## Choose a mode

| Goal | Windows menu | Terminal |
| --- | --- | --- |
| Install and enable automatic lookup and learning | 1 | `python -X utf8 install.py --auto` |
| Install only, keeping existing settings | 2 | `python -X utf8 install.py` |
| Check the installation and current mode | 3 | `python -X utf8 install.py --check` |
| Disable automatic mode and keep your data | 4 | `python -X utf8 automatic_mode.py off` |
| Try an isolated demo without installing | 5 | `python -X utf8 skills/business-memory/scripts/memory.py demo` |

Use `py -3` in place of `python` on Windows or `python3` on macOS and Linux if necessary. Run commands from the extracted directory containing `install.py`. Keep that directory for future checks and changes.

## First installation

1. Check that Codex can run local scripts. Run `python --version` or `python3 --version`. Install [Python 3.10 or newer](https://www.python.org/downloads/) if needed.
2. Download and extract the full release ZIP. Git and additional Python packages are unnecessary. Keep the scripts and references together. You can inspect the [installer](../install.py) and [automatic instructions](../automatic_mode.py) first.
3. On Windows, open the extracted folder, double-click `install.cmd`, type a menu number and press Enter. On other systems use a command from the table.
4. The installer checks files, verifies settings and exercises the scripts with a temporary store. It does not call a model or read your own records. Open a new chat after the check passes.

If you prefer, open the extracted directory in Codex and send this request.

> Review the Business Memory installation scripts here. Run install.py --auto with Python 3.10 or newer. I agree to add the removable Business Memory section to my personal Codex instructions. Preserve other settings, keep any customized installation intact and run install.py --check. Tell me the result.

Installing the skill folder by itself does not add automatic instructions. In manual mode try `$business-memory demo` in a new chat.

## Check real conversations

These examples write a preference to your own store. Use menu option 5 for a disposable demo.

| Step | Say this | Check |
| --- | --- | --- |
| Teach | “The weekly report columns for Harbor Support are wrong. Always use ticket ID, days waiting, then owner.” | Look for a saved ID or an existing matching preference. |
| Start a new chat | “Give me a blank Harbor Support weekly report.” | The three columns appear in the agreed order without you repeating them. |
| Make an exception | “Just this time, show only owner and ticket ID.” | The current output uses two columns. |
| Verify | “What column order and ID are saved for Harbor Support?” | The saved version still has three columns. |

Ask Codex to retire the demo preference by ID if you no longer want it. Retirement preserves the history.

## Common requests

- **Recall** · “Check this foot traffic report against the North Market definitions.”
- **Correct** · “For Harbor Support, a parcel marked delivered with no payment receipt means the refund still needs verification.”
- **Preview** · “Show the cases that would change under this proposal. Do not save it.”
- **Export** · “Export my business memory and link the local snapshot.” The HTML file reflects the export date. Export again after changes.
- **Back up** · “Back up my business memory and verify the copy.”
- **Opt out** · “Do not look up or save memory for this request.”

Note IDs start with K. Conditional rules start with R. Include a project name when different teams share the same terms. The assistant should answer in your language. You can keep original non-English names and evidence.

## Files and privacy

| Purpose | Location |
| --- | --- |
| Fresh [user skill](https://developers.openai.com/codex/skills/) | `~/.agents/skills/business-memory/` |
| Existing installation | The installer reuses `~/.codex/skills/business-memory/` if present. |
| Automatic instructions | The marked section of `~/.codex/AGENTS.md` |
| Custom Codex home | A separate `CODEX_HOME` uses its own `skills/business-memory/` and `AGENTS.md`. |
| Personal data | `~/.business-memory/rules.sqlite3`, created on the first write |
| Offline export and backups | `business-memory.html` and `backups/` in the data directory |

The tilde means your home directory. On Windows, enter `%USERPROFILE%` in File Explorer. Changing CODEX_HOME alone does not change your personal store. Set `BUSINESS_MEMORY_HOME` to a separate directory before starting Codex to isolate a store. Keep personal data outside source repositories.

Relevant facts may enter model context. Avoid sensitive information, internal access links and credentials. Filters can miss sensitive content. This is a single-user tool.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Python is missing | Install Python 3.10+, reopen the terminal and check `py -3 --version` or `python3 --version`. |
| Automatic mode is off | Run the installer with `--auto` from the full package and open a new chat. |
| No lookup after installing | Choose 3. Check your project instructions and script permissions. Try `$business-memory` to distinguish skill loading from automatic selection. |
| An override file is active | Review [Codex instruction precedence](https://developers.openai.com/codex/guides/agents-md/). The installer preserves your override file. Manual mode remains available. |
| Duplicate installations | Back up customized files and keep one skill directory. Personal data lives separately. |
| The marked section changed | Back up your instructions and compare just the Business Memory section against the installer. Preserve unrelated guidance. |
| Lookup works but saving fails | Check write permissions and read-only session settings. Conflicting, sensitive or temporary requests may be skipped. |
| No HTML file | Save an entry and request an export. |
| Incomplete setup | File installation and automatic configuration are separate steps. Choose 3 to check current settings or 4 to turn off automatic mode. |

## Upgrade, disable or remove

For unmodified v0.1, v0.2, v0.3 or v0.4.0 installations run `python -X utf8 install.py --upgrade --auto` from the new package. Omit `--auto` to keep existing settings. The installer backs up old program files under `business-memory-backups/` in your Codex home. Back up personal data separately. Existing category names from Chinese releases are recognized without rewriting your database. Export again for an English snapshot. To switch existing Chinese global instructions to English, disable and re-enable automatic mode.

To disable automatic mode choose 4 and start a new session. Only the managed section is removed. Option 2 alone does not disable automatic mode.

To uninstall, disable automatic mode first. Use the check output to locate the installed skill and remove only the `business-memory` folder. Your database and exports remain on disk. Removing your data directory affects every project in that store. Check your backups and other copies before deciding what to erase.

## Validation

Run `python -X utf8 -m unittest discover -s tests -v` from the extracted folder. Windows installation and menu behavior have been exercised directly. The macOS and Linux instructions use the same Python implementation and have not been tested on those operating systems.
