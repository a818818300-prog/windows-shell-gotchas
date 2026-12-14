#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows 环境体检：把「待会儿一定会踩的坑」提前查出来。

用法:
    python scripts/check_env.py
    python scripts/check_env.py <file_or_dir> [...]   # 额外检查指定文件的换行/编码/BOM

退出码: 0 无风险项；1 存在高风险项。
"""

from __future__ import annotations

import locale
import os
import platform
import subprocess
import sys
from pathlib import Path

RISK = 0
OK, WARN, BAD = "OK  ", "WARN", "RISK"


def emit(level: str, title: str, detail: str = "") -> None:
    global RISK
    if level == BAD:
        RISK += 1
    print(f"[{level}] {title}")
    if detail:
        for line in detail.splitlines():
            print(f"       {line}")


def check_python() -> None:
    enc = sys.getdefaultencoding()
    fs_enc = sys.getfilesystemencoding()
    detail = f"Python {platform.python_version()} | default={enc} | fs={fs_enc}"
    if enc.lower() != "utf-8":
        emit(WARN, "Python 默认编码不是 UTF-8", detail + "\n读写文件时显式传 encoding='utf-8'")
    else:
        emit(OK, "Python 编码正常", detail)


def check_console() -> None:
    try:
        pref = locale.getpreferredencoding(False)
    except Exception:
        pref = "unknown"
    detail = f"locale preferred = {pref}"
    if pref.lower() not in ("utf-8", "utf8", "cp65001"):
        emit(WARN, "控制台首选编码非 UTF-8",
             detail + "\n中文输出可能变乱码；脚本里避免依赖 stdout 编码，必要时先 chcp 65001")
    else:
        emit(OK, "控制台编码正常", detail)


def check_shell() -> None:
    msys = os.environ.get("MSYSTEM", "")
    shell = os.environ.get("SHELL", "")
    detail = f"SHELL={shell or '(unset)'} MSYSTEM={msys or '(unset)'}"
    if "bash" in shell.lower() or msys:
        emit(WARN, "当前是 Git Bash / MSYS，不是 cmd.exe",
             detail + "\n路径用 /c/Users/... 而非 C:\\Users\\...；/dev/null 而非 NUL；"
                      "where→which；批量文件仍要按 cmd.exe 的规则写 CRLF")
    else:
        emit(OK, "Shell 环境", detail or "非 MSYS 环境")


def check_git() -> None:
    try:
        out = subprocess.run(["git", "config", "--get", "core.autocrlf"],
                             capture_output=True, text=True, timeout=10)
        val = (out.stdout or "").strip() or "(unset)"
    except Exception as exc:
        emit(WARN, "未检测到 git", str(exc))
        return
    if val in ("true", "input"):
        emit(WARN, f"core.autocrlf = {val}",
             "签出时可能改写行尾；二进制文件请用 .gitattributes 固定 -text")
    else:
        emit(OK, f"core.autocrlf = {val}")


def inspect_file(path: Path) -> None:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        emit(WARN, f"无法读取 {path.name}", str(exc))
        return

    notes = []
    if raw.startswith(b"\xef\xbb\xbf"):
        notes.append("带 UTF-8 BOM，解析器可能把它当正文首字符")
    crlf = raw.count(b"\r\n")
    lf_only = raw.count(b"\n") - crlf
    if path.suffix.lower() in (".bat", ".cmd"):
        if crlf == 0 and lf_only > 0:
            notes.append("批次档是纯 LF，cmd.exe 的跨行块会静默失败 —— 必须转 CRLF")
    if lf_only and crlf:
        notes.append(f"混合行尾（CRLF {crlf} / LF {lf_only}）")
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        notes.append("不是合法 UTF-8，可能是 GBK/CP936")

    if notes:
        emit(BAD if any("批次档" in n for n in notes) else WARN, f"{path}", "\n".join(notes))
    else:
        emit(OK, f"{path}", "行尾与编码无明显问题")


def check_path(path: Path) -> None:
    s = str(path)
    problems = []
    if " " in s:
        problems.append("路径含空格 —— 所有命令里的路径都要加引号")
    if any(ord(ch) > 127 for ch in s):
        problems.append("路径含非 ASCII 字符 —— 某些工具会按 ANSI 处理，导致找不到文件")
    if len(s) > 200:
        problems.append("路径接近 Windows 260 字符上限 —— 考虑缩短或用长路径支持")
    if problems:
        emit(WARN, "路径风险", "\n".join(problems))
    else:
        emit(OK, "路径无空格/中文/超长问题", s)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    print("== Windows 环境体检 ==")
    print(f"系统: {platform.platform()}")
    print()
    check_shell()
    check_python()
    check_console()
    check_git()
    check_path(Path.cwd())
    print()

    targets = [Path(a).expanduser() for a in args]
    for target in targets:
        if target.is_dir():
            for f in sorted(target.rglob("*")):
                if f.is_file() and f.suffix.lower() in (".bat", ".cmd", ".sh", ".py", ".md"):
                    inspect_file(f)
        elif target.is_file():
            inspect_file(target)
        else:
            emit(WARN, f"路径不存在: {target}")

    print()
    print("—" * 46)
    print("结论: " + ("存在高风险项，先处理再动手" if RISK else "未发现高风险项"))
    return 1 if RISK else 0


if __name__ == "__main__":
    sys.exit(main())
