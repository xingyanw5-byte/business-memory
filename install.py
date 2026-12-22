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
FILES = (*V2, "scripts/auto.py", "references/automatic.md")


def same_text(left, right):
    """Ignore Git's Windows checkout line endings, but preserve every other byte."""
    return left.read_bytes().replace(b"\r\n", b"\n") == right.read_bytes().replace(b"\r\n", b"\n")


def install(home, upgrade=False):
    source = Path(__file__).resolve().parent / "skills" / "business-memory"
    target = mode.skill_path(home)
    parent = target.parent
    if target.is_symlink():
        raise FileExistsError("目标是链接，未覆盖")
    if target.exists():
        if all((target / f).is_file() and same_text(target / f, source / f) for f in FILES):
            return f"已安装相同版本，未修改 {target}"
        if not upgrade:
            raise FileExistsError("已存在版本，未覆盖。原始 v0.1 或 v0.2 可用 --upgrade 升级")
        prior = V2 if (target / "scripts/knowledge.py").exists() else V1
        for f in FILES:
            dest = target / f
            if dest.is_symlink() or dest.parent.is_symlink():
                raise FileExistsError(f"目标含链接，未覆盖 {f}")
            if f not in prior:
                if dest.exists():
                    raise FileExistsError(f"发现已有文件 {f}")
            elif (
                not dest.is_file()
                or hashlib.sha256(dest.read_bytes()).hexdigest().upper() != prior[f]
            ):
                raise FileExistsError(f"不是原始 v0.1 或 v0.2，已保留现有文件 {f}")
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp) / source.name
        for f in FILES:
            (stage / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / f, stage / f)
        if not target.exists():
            stage.rename(target)
        else:
            backup = home / "business-memory-backups" / ("v0.2" if prior == V2 else "v0.1")
            for f in prior:
                (backup / f).parent.mkdir(parents=True, exist_ok=True)
                if not (backup / f).exists():
                    shutil.copyfile(target / f, backup / f)
                if (backup / f).read_bytes() != (target / f).read_bytes():
                    raise FileExistsError("备份内容不一致，停止升级")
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
    return f"已安装到 {target}"


def check(home):
    """Check files, configuration and local scripts without querying any personal data."""
    target = mode.skill_path(home)
    source = Path(__file__).resolve().parent / "skills" / "business-memory"
    print(f"Skill 目录  {target}")
    missing = [f for f in FILES if not (target / f).is_file()]
    if missing:
        raise ValueError("当前版本尚未完整安装，缺少 " + ", ".join(missing))
    different = [f for f in FILES if not same_text(target / f, source / f)]
    if different:
        raise ValueError("与安装包不同，保留现有文件，请先检查 " + ", ".join(different))
    target_md = home / "AGENTS.md"
    text = target_md.read_text(encoding="utf-8") if target_md.is_file() else ""
    active = mode.START in text or mode.END in text
    print(f"全局指令  {target_md}")
    if active:
        if (
            text.count(mode.START) != 1
            or text.count(mode.END) != 1
            or mode.block(target) not in text
        ):
            raise ValueError("自动指令与路径或 Python 命令不一致，见安装指南")
        other = home / "AGENTS.override.md"
        if other.is_file() and other.read_bytes().strip():
            raise ValueError("自动指令被 AGENTS.override.md 覆盖")
    with tempfile.TemporaryDirectory(prefix="bm-install-") as temp:
        env = dict(os.environ, BUSINESS_MEMORY_HOME=temp, PYTHONDONTWRITEBYTECODE="1")
        for script, arguments in [
            ("memory", "demo"),
            ("knowledge", "overview"),
            ("auto", "lookup --query 试用"),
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
                raise ValueError(f"{script} 隔离自检失败，请检查 Python 和目录权限")
    print("自检通过 · 文件完整，隔离演示和检索正常，未读取个人知识。")
    print(
        "自动模式已启用。请新开 Codex 会话，发送“看看我的业务知识库”。"
        if active
        else "当前为手动模式。新会话中可发送 $business-memory 演示。"
    )
    return active


def main():
    parser = argparse.ArgumentParser(description="Business Memory · 安装与自检")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--auto", action="store_true", help="安装并在个人 AGENTS.md 中启用主动检索和学习"
    )
    group.add_argument(
        "--check", action="store_true", help="核验安装文件、自动指令并运行隔离测试"
    )
    group.add_argument("--menu", action="store_true", help="打开交互菜单")
    parser.add_argument("--upgrade", action="store_true", help="备份并升级未改动的 v0.1 或 v0.2")
    args = parser.parse_args()
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()
    if sys.version_info < (3, 10):  # noqa: UP036
        raise ValueError("需要 Python 3.10 或更高版本，请先更新 Python。")
    if args.menu:
        print("""Business Memory  /  Codex 个人业务知识库

  1    安装并开启自动检索与学习
  2    仅安装 Skill，保留已有自动设置
  3    检查安装与自动模式
  4    关闭自动模式，保留知识
  5    仅演示，使用临时库
  0    退出

选 1 会在当前用户的 Codex 全局 AGENTS.md 追加可移除的指令。
相关对话可查询本机资料并保存明确的新纠错，匹配内容会进入模型上下文。
请勿输入敏感资料。不会在后台监听，也不会导入任何人的知识。""")
        action = input("输入数字并回车 > ").strip()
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
            print("未做更改。")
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
        sys.exit(f"未完成 · {error}。请查看 docs/guide.md。")
