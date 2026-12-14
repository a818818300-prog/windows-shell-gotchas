---
name: windows-shell-gotchas
description: 在 Windows 上跑 bash / git / Python 自动化时那些「不报错但结果不对」的坑。当脚本在 Git Bash 里静默失效、命令返回成功但文件没变、中文变乱码、.bat 点下去闪一下就没、管道把进程打死、路径含空格或中文找不到文件、改完代码却像没改时使用。触发词：Windows、Git Bash、MSYS、MINGW、CRLF、LF、BOM、乱码、cp936、路径空格、bat 闪退、SIGPIPE、Edit 没生效、编码错误、autocrlf。
agent_created: true
---

# Windows 上的静默失败

Windows 上的坑和 Linux 不同：Linux 报错，Windows 装没事。下面十条都是「命令返回 0、什么都没发生」的类型，全部来自实际踩坑记录。

**动手前先跑一遍环境体检：**

```bash
python scripts/check_env.py <要改的目录>
```

它检查 shell 类型、Python 与控制台编码、`core.autocrlf`、路径里的空格与非 ASCII 字符、目标文件的换行与 BOM。

## 十条

### 1. 含反引号、`$`、`!` 的内容不要塞进 `bash -c "..."`

bash 会先做命令替换，把反引号里的东西当命令执行掉，**内容整段消失且不报错**。

```bash
# 错：反引号内容被吃掉
bash -c "python -c 'print(\`code\`)'"

# 对：写文件再执行
# 用 Write 工具生成 payload.py，然后 python payload.py
```

同理，任何含 `$VAR`、`!history` 的文本都不走 shell 字符串。含 `!` 时 Git Bash 的历史展开也会插一脚。

### 2. 工具写出的 `.bat` 一定是 LF，必须转 CRLF

`Write` / `Edit` 一律产出 LF。cmd.exe 处理 LF-only 批次档不稳定，`for /l ... do ( ... )` 这类跨行块最容易直接炸——症状是「双击后窗口一闪就关，什么都看不到」。

```bash
python -c "import pathlib;p=pathlib.Path('run.bat');b=p.read_bytes();p.write_bytes(b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))"
```

先归一再转，避免出现 `\r\r\n`。

### 3. 同一条消息里不要对同一个文件发两次编辑

两边都读到旧内容，后写的覆盖先写的，**但两边都回成功**。要到执行时才发现改动没生效。

规则：一次只改一个文件，改完立刻 `grep` 确认落点，再改下一处。

### 4. 别把长输出管进 `head`

`agent-browser`、daemon、长驻进程被 `head` 提前关闭管道会收到 SIGPIPE，整个调用以 SIGTERM 结束，**看起来像工具崩了**。

```bash
cmd > /tmp/out.txt 2>&1; head -40 /tmp/out.txt
```

### 5. 路径：引号、斜杠、空格

- 含空格或中文的路径，**所有**位置都加双引号，包括 `cd` 的参数。
- Git Bash 里用 `/c/Users/name/`，不要混 `C:\Users\name`——反斜杠在 bash 里是转义符。
- `/dev/null` 不是 `NUL`；`which` 不是 `where`。
- 不要为了省事 `cd` 到项目目录再执行相对路径；用绝对路径，少一层状态。

### 6. Python 读写文件显式指定编码

Windows 默认编码可能是 cp936/GBK。`open(path)` 读 UTF-8 文件会抛 `UnicodeDecodeError`，写出去则变乱码。

```python
path.read_text(encoding="utf-8")
path.write_text(text, encoding="utf-8", newline="\n")
```

需要兼容旧文件时按 `utf-8` → `gb18030` 顺序试，最后 `errors="replace"` 兜底，并把「用了兜底」当成问题报出来，不要静默吞掉。

### 7. `py_compile` + `NamedTemporaryFile` 会撞文件锁

Windows 上临时文件被打开时无法被改名覆盖，`py_compile.compile(..., cfile=tmp.name)` 抛 `PermissionError: [WinError 5] 存取被拒`。

只做语法检查时不需要落 `.pyc`：

```python
compile(source, filename, "exec")
```

### 8. 管道与后台进程：不要 `nohup` / `&` / `disown`

这些会脱离任务管理，shell 退出时被杀，且收不到完成通知。用工具自带的后台机制，否则表现为「跑着跑着没了」。

### 9. 行尾混用比纯 LF 更难查

一个仓库里同时存在 CRLF 和 LF 时，`git diff` 会显示整文件改动，`grep` 的 `$` 锚点也会失配。用 `.gitattributes` 固定策略：

```
* text=auto eol=lf
*.bat text eol=crlf
*.png binary
```

### 10. 中文输出到终端可能变成问号

控制台代码页不是 65001 时，Python 打印中文可能抛 `UnicodeEncodeError` 或输出 `????`。脚本里避免依赖 emoji 与框线字符；必须输出时先 `chcp 65001`，或写文件再用 `Read` 查看。

## 排查顺序

出现「做了但没生效」时，按这个顺序排：

1. 文件真的改了吗 → `grep` 关键字符串，别信编辑器
2. 执行的是这个文件吗 → 打印绝对路径与 mtime
3. 编码对吗 → 看 BOM、看是否 UTF-8
4. 行尾对吗 → `.bat` 必须 CRLF
5. 命令被 shell 吃了吗 → 把命令写成脚本文件再执行

## 边界

- 针对 Git Bash / MSYS2 环境；纯 PowerShell 与 cmd 的部分差异未覆盖。
- 环境体检只读不写，没有任何自动修改；要改什么一律手动。
