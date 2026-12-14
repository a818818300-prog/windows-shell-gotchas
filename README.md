# windows-shell-gotchas

Windows 上那些「命令返回 0、但什么都没发生」的坑。

Linux 报错，Windows 装没事。这些不是语法问题，是环境问题：换行、编码、路径、管道、文件锁。踩过一次会记一辈子，但每个人都在重新踩。

这份清单来自实际调试记录，十条，每条都有症状、原因、做法。

## 安装

```bash
git clone https://github.com/<your-name>/windows-shell-gotchas.git ~/.workbuddy-ai/skills/windows-shell-gotchas
```

## 十条

1. 含反引号、`$`、`!` 的内容不要塞进 `bash -c "..."` —— 命令替换会把内容吃掉且不报错
2. 工具写出的 `.bat` 一定是 LF，必须转 CRLF，否则 cmd.exe 的跨行块静默失败
3. 同一条消息里不要对同一个文件发两次编辑 —— 后写覆盖先写，两边都报成功
4. 别把长输出管进 `head` —— SIGPIPE 会打死 daemon，看起来像工具崩了
5. 路径：引号、`/c/...` 而非 `C:\`、`/dev/null` 而非 `NUL`、`which` 而非 `where`
6. Python 读写文件显式 `encoding="utf-8"` —— 默认可能是 cp936
7. `py_compile` + `NamedTemporaryFile` 会撞文件锁（`WinError 5`），语法检查用内存 `compile()`
8. 不要 `nohup` / `&` / `disown` —— 脱离任务管理，收不到完成通知
9. 行尾混用比纯 LF 更难查，用 `.gitattributes` 固定
10. 中文输出到终端可能变问号，先 `chcp 65001` 或写文件再看

完整说明见 [SKILL.md](SKILL.md)。

## 环境体检

动手前先查一遍当前环境有没有埋雷：

```bash
python scripts/check_env.py                 # 查 shell / 编码 / git 行尾 / 路径
python scripts/check_env.py ./src           # 额外检查目录内文件的换行与 BOM
```

输出示例：

```
== Windows 环境体检 ==
系统: Windows-11-10.0.26300-SP0

[WARN] 当前是 Git Bash / MSYS，不是 cmd.exe
       MSYSTEM=MINGW64
       路径用 /c/Users/... 而非 C:\Users\...；/dev/null 而非 NUL
[OK  ] Python 编码正常
       Python 3.13.14 | default=utf-8 | fs=utf-8
[WARN] core.autocrlf = true
       签出时可能改写行尾；二进制文件请用 .gitattributes 固定 -text
[WARN] 路径风险
       路径含空格 —— 所有命令里的路径都要加引号
```

退出码：`0` 无高风险项，`1` 存在高风险项（如 `.bat` 是纯 LF）。

检查项：shell 类型、Python 默认编码、控制台首选编码、`core.autocrlf`、当前路径的空格/非 ASCII/长度、指定文件的 CRLF-LF 混用与 BOM。

## 适用范围

针对 **Git Bash / MSYS2**（也就是 Windows 上大多数自动化脚本实际跑的环境）。纯 PowerShell 与 cmd 的部分差异未覆盖。

体检脚本只读不写，不会替你改任何东西。

## License

MIT
