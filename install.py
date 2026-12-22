"""Install Business Memory. Upgrade only an unmodified prior release with explicit --upgrade."""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import automatic_mode as mode  # noqa: E402

V1 = {
    "SKILL.md": "081DBA58FA5F801246526B927AEEA70648A50F02D3DB6E1B27BEDD82F9AA5F37",
    "agents/openai.yaml": "BBD033F28A59B06A9891689F3D240CA6419E40E0773DD9B02F16B1682AE38296",
    "references/proposals.md": "A13FFC692280FF84233B52DAFA65F0EA0D3BFBB4AC7D2AECD878079500B0AC7F",
    "scripts/memory.py": "D32069FB26C3A259946398013941F1DC9422412941B4D3F6D70AE5B8584E4D19",
}
V2 = {
    "SKILL.md": "50513AADB15CE34D0344B843D992D85E7D13029925E9370A411C6C06FDEB71F3",
    "agents/openai.yaml": "6BE670D06DBCADDFDF6463CAD1C474205F042FF582DD4220B548F24514E0AB56",
    "references/knowledge.md": "1C02A62FF99308B40AB1A9FD969CB4F3DF65EE692B0959B9811DD99BF93AEED8",
    "references/proposals.md": "4633F2819197F91A6DD6B74D6784C02C0320C20320808F24869CBDBB261A72B2",
    "scripts/knowledge.py": "EDA78DFBFC3B844F969A379D8B42C2037530399A8D36E550068DA5CAF460834B",
    "scripts/library.html": "C23292757B1D8328D10BF6B09527797FFEF73282D036BAB6C4083F9DF98F5AB0",
    "scripts/memory.py": "7FC13791CA173CC78B60D267872D5069F9B9BD06E5A53CC1D6123899A4A35BEA",
}
V3 = {
    "agents/openai.yaml": "C4AEF31CAF668F9BB7E29BA2F1E7D5793484F2298FD8A19D23AADBA51FFA34B0",
    "references/automatic.md": "90D7B1F8A317EE2DBB3484AA1C3591AD063CD418A443A6A1F2B8C01D12585E37",
    "references/knowledge.md": "147421AEEED7770C7674E77F7150941083770A45AFFFCA09D677CB562D485B8B",
    "references/proposals.md": "69B8EA85E7DE4BACD6766CC9B95E0BC9281FC34CEF27666C270B328DF0D03FB0",
    "scripts/auto.py": "F8F082E39544C24E73F3AC1B1EF4F40A25A689D9F189A66E987D6238DA2EFEAD",
    "scripts/knowledge.py": "9BF3B89670D4B81B5F3652D0B910EC545DE59AC4C5CA406AD01B62819C72A2CA",
    "scripts/library.html": "91F5A9416AE46F50FC12C5B9338B519E13AE07C5653834365DBF6E8E3CE75F1E",
    "scripts/memory.py": "EE1D3E076686AAEA87FE53BC0AB0E27FA5E04CB375570196428FEEE8A174C52E",
    "SKILL.md": "D24D053700CFE89010754313A753FDEACB34A18537966A63790FB95651701FF5",
}
V4 = {
    "SKILL.md": "92A107E26EEE7AAA322D5657842CB69A72AFCEA92225FF584DA7B99FC49D1596",
    "agents/openai.yaml": "1B334C09450CE27AD3CF44C06C5BC647B4016B774542DDD0E523B931DC14A8F7",
    "references/automatic.md": "9DB5D53D7BA267BA5C00451B9F96C24AF7D7C225A2619C9292F94A5051D861D9",
    "references/knowledge.md": "8F6F10CD4152ED8A3DFA70F8B5135094FF291AC552B092CB1E57D1129AE04655",
    "references/proposals.md": "B7080A3178131DE8D44CA6092EFEF25B57ED25C00C929B00CE2A300D9CABE9D9",
    "scripts/auto.py": "3173EE90373DECB3B1841E0A8356F958AE1F8191A17851B4DA0578D2BC03D26A",
    "scripts/knowledge.py": "462B429B1C7C18B09425514B80E1852BBA7295705EEF588E52E49F65C9F55229",
    "scripts/library.html": "CD467E2DADD66B9DB4ED1151C0D2E41EE129B03C011E7DF25067F82E0FF8A94D",
    "scripts/memory.py": "FCB4E3BE9A149CF49CEC4C8FD6E5DE30ED9AC8E7074A803E7DD974124BD8C0F3",
}
FILES = tuple(V4)


def same_text(left, right):
    """Ignore Git's Windows checkout line endings, but preserve every other byte."""
    return left.read_bytes().replace(b"\r\n", b"\n") == right.read_bytes().replace(b"\r\n", b"\n")


def install(home, upgrade=False):
    source = Path(__file__).resolve().parent / "skills" / "business-memory"
    target = mode.skill_path(home)
    parent = target.parent
    if target.is_symlink():
        raise FileExistsError("Refusing to overwrite a linked directory")
    if target.exists():
        if all((target / f).is_file() and same_text(target / f, source / f) for f in FILES):
            return f"Same version already installed at {target}"
        if not upgrade:
            raise FileExistsError(
                "Existing installation preserved. Use --upgrade for an unmodified v0.1 through v0.4 installation."
            )
        prior = (
            V4
            if (target / "SKILL.md").is_file()
            and hashlib.sha256((target / "SKILL.md").read_bytes().replace(b"\r\n", b"\n"))
            .hexdigest()
            .upper()
            == V4["SKILL.md"]
            else V3
            if (target / "scripts/auto.py").exists()
            else V2
            if (target / "scripts/knowledge.py").exists()
            else V1
        )
        for f in FILES:
            dest = target / f
            if dest.is_symlink() or dest.parent.is_symlink():
                raise FileExistsError(f"Link detected. Preserved {f}")
            if f not in prior:
                if dest.exists():
                    raise FileExistsError(f"Existing file found {f}")
            elif (
                not dest.is_file()
                or hashlib.sha256(
                    dest.read_bytes().replace(b"\r\n", b"\n")
                    if prior is V3 or prior is V4
                    else dest.read_bytes()
                )
                .hexdigest()
                .upper()
                != prior[f]
            ):
                raise FileExistsError(f"Unrecognized or modified version. Preserved {f}")
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp) / source.name
        for f in FILES:
            (stage / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / f, stage / f)
        if not target.exists():
            stage.rename(target)
        else:
            backup = (
                home
                / "business-memory-backups"
                / (
                    "v0.4"
                    if prior is V4
                    else "v0.3"
                    if prior is V3
                    else "v0.2"
                    if prior is V2
                    else "v0.1"
                )
            )
            for f in prior:
                (backup / f).parent.mkdir(parents=True, exist_ok=True)
                if not (backup / f).exists():
                    shutil.copyfile(target / f, backup / f)
                if (backup / f).read_bytes() != (target / f).read_bytes():
                    raise FileExistsError("Backup mismatch. Upgrade stopped.")
            written = []
            try:
                for f in reversed(FILES):
                    os.replace(stage / f, target / f)
                    written.append(f)
            except OSError:
                for f in written:
                    if f in prior:
                        shutil.copyfile(backup / f, target / f)
                    else:
                        (target / f).unlink()
                raise
    return f"Installed in {target}"


def check(home):
    """Check files, configuration and local scripts without querying any personal data."""
    target = mode.skill_path(home)
    source = Path(__file__).resolve().parent / "skills" / "business-memory"
    print(f"Skill directory  {target}")
    missing = [f for f in FILES if not (target / f).is_file()]
    if missing:
        raise ValueError("Incomplete installation. Missing " + ", ".join(missing))
    different = [f for f in FILES if not same_text(target / f, source / f)]
    if different:
        raise ValueError("Local files differ from the package. Review " + ", ".join(different))
    target_md = home / "AGENTS.md"
    text = target_md.read_text(encoding="utf-8") if target_md.is_file() else ""
    active = mode.START in text or mode.END in text
    print(f"Global instructions  {target_md}")
    if active:
        if (
            text.count(mode.START) != 1
            or text.count(mode.END) != 1
            or not mode.recognized(text, target)
        ):
            raise ValueError(
                "Automatic instructions do not match this path or Python command. See docs/guide.md."
            )
        other = home / "AGENTS.override.md"
        if other.is_file() and other.read_bytes().strip():
            raise ValueError("AGENTS.override.md takes precedence over automatic instructions.")
    with tempfile.TemporaryDirectory(prefix="bm-install-") as temp:
        env = dict(os.environ, BUSINESS_MEMORY_HOME=temp, PYTHONDONTWRITEBYTECODE="1")
        for script, arguments in [
            ("memory", "demo"),
            ("knowledge", "overview"),
            ("auto", "lookup --query sample"),
        ]:
            cmd = [
                sys.executable,
                "-X",
                "utf8",
                str(target / "scripts" / (script + ".py")),
                *arguments.split(),
            ]
            result = subprocess.run(cmd, env=env, capture_output=True, timeout=20)
            if result.returncode:
                raise ValueError(
                    f"{script} failed its isolated check. Verify Python and directory permissions."
                )
    print("Checks passed. The demo and lookup ran in isolation without reading personal data.")
    print(
        "Automatic mode enabled. Open a new Codex chat and ask to see your business memory."
        if active
        else "Manual mode. In a new chat, try $business-memory demo."
    )
    return active


def main():
    parser = argparse.ArgumentParser(description="Business Memory · Setup and diagnostics")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--auto",
        action="store_true",
        help="Install and enable automatic lookup and learning via AGENTS.md",
    )
    group.add_argument(
        "--check", action="store_true", help="Verify files and settings and run isolated checks"
    )
    group.add_argument("--menu", action="store_true", help="Show the setup menu")
    parser.add_argument(
        "--upgrade",
        action="store_true",
        help="Back up and upgrade a stock v0.1 through v0.4 installation",
    )
    args = parser.parse_args()
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()
    if sys.version_info < (3, 10):  # noqa: UP036
        raise ValueError("Python 3.10 or newer is required.")
    if args.menu:
        print("""Business Memory  /  Setup for Codex

  1    Install and enable automatic lookup and learning
  2    Install the skill only, keeping existing settings
  3    Check installation and automatic mode
  4    Turn off automatic mode and keep saved data
  5    Run a demo in a temporary database
  0    Exit

Option 1 adds a removable section to your personal Codex AGENTS.md.
Codex can save direct corrections and include relevant notes in model context.
Keep sensitive data out. No background listener or sample data imports.""")
        action = input("Choose a number and press Enter > ").strip()
        if action == "4":
            print(mode.configure(home, False))
            return
        if action == "5":
            script = (
                Path(__file__).resolve().parent
                / "skills"
                / "business-memory"
                / "scripts"
                / "memory.py"
            )
            subprocess.run([sys.executable, "-X", "utf8", str(script), "demo"], check=True)
            return
        if action not in ("1", "2", "3"):
            print("No changes made.")
            return
        args.auto = action == "1"
        args.check = action == "3"
    if not args.check:
        print(install(home, args.upgrade))
        if args.auto:
            print(mode.configure(home, True))
    check(home)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, EOFError, subprocess.SubprocessError) as error:
        sys.exit(f"Setup incomplete. {error} See docs/guide.md.")
