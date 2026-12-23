# ZCode Session Speedup

[![CI](https://github.com/simpleqt/zcode-session-speedup/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/simpleqt/zcode-session-speedup/actions/workflows/tests.yml)

**给长会话和频繁切换工作区的用户。** 打开主会话时，隐藏的子会话标签不再一起请求正文。切回看过的会话时，桌面端会尝试从上次收到的位置继续。

Unofficial, version-pinned tools for ZCode 4.2.1. Lazy child views, bounded in-memory resume snapshots, optional Linux session retention and local timing reports. Bring your own installation. [English instructions](EN.md)

> 实验性第三方补丁。只支持下表中的指定构建。请在有权修改的本机副本上使用。仓库不提供 ZCode 客户端、服务端程序或用户数据。升级后如校验失败，请保留原版。

| 组件 | 适用范围 | 行为 |
| --- | --- | --- |
| Windows 桌面端 | 4.2.1.11467，使用原版 `resources/app.asar` | 子会话按需加载、增量恢复、记录打开耗时、远程子智能体模型选择 |
| Linux x64 远程端 | 4.2.1，systemd 用户服务 | 延长会话在内存中的保留时间，可选 |
| 诊断工具 | 本地日志与 SQLite 备份 | 只输出耗时统计或在本机生成私有备份 |

两个补丁可单独使用。**建议先尝试桌面端。** Linux 保留更多会话会增加内存占用，内存紧张时请保持默认值。

## 远程子智能体模型选择

这项修复已加入 `main` 分支，`v1.0.0` 安装包尚未包含。请在 Windows 使用本分支的工具，Linux 无需安装会话保留补丁。

1. 连接 Linux 主机，打开「设置 → 子智能体」，在作用域中选择目标设备的用户或工作区。
2. 为内置子智能体或提供子智能体的插件选择模型。新建或编辑自定义子智能体时，在表单中选择模型并保存。
3. 重新打开该作用域核对选择。模型来自所选设备，远程设备离线时请先重新连接。配置按作用域保存，不会自动同步两台机器的模型凭据或子智能体文件。

**从 v1.0.0 升级**时，先按下文备份并退出桌面端，再用新版工具执行 `python desktop.py install $archive`。安装器会校验并复用首次安装时保存的原版归档。缺少原版备份时会停止。升级后用新版工具执行 `restore` 可撤销全部桌面补丁。

## 为什么切换会卡

一次工作区恢复触发了 33 个子会话订阅。这些子会话来自多个主会话。侧栏把尚未显示的标签页也挂载了，于是界面还没打开，已经开始请求大量数据。

- **按需加载**。子会话和子任务目录第一次可见时才挂载。访问过的标签在所在组件存活期间保留状态。主会话状态、子任务执行和消息入库流程不变。
- **增量恢复**。保留原有的短期实时订阅。订阅释放后，最近的远程快照最多保留 10 分钟。重连时携带版本和序号，服务器确认可续传后才使用该快照。版本变化时走原有完整加载路径。
- **有界缓存**。每个渲染进程最多保留 48 个脱离订阅的快照、合计 40,000 行，单个不超过 18,000 行。未确认命令、恢复中的会话和无效快照不进入缓存。关闭应用会丢弃内存缓存。行数上限不能保证固定的内存占用。
- **远程服务**。空闲回收从 10 分钟改到 120 分钟。常驻会话超过 48 个时，尝试回收到 24 个。沿用原有的活跃任务保护条件。

## 下载安装包

从 [Releases](https://github.com/simpleqt/zcode-session-speedup/releases) 下载对应平台的压缩包和 `SHA256SUMS`，用下表命令核对校验值。解压后进入包内目录，按下文准备环境、备份并确认安装路径。安装包只含补丁工具，需要已有的 ZCode 和下文列出的运行环境。

| 平台 | 校验下载文件 | 可替代下文 Python 安装命令的快捷入口 |
| --- | --- | --- |
| Windows PowerShell | `Get-FileHash .\zcode-session-speedup-windows.zip` | `.\install.cmd $archive` |
| Linux x64 | `sha256sum zcode-session-speedup-linux-x64.tar.gz` | `./install.sh --unit "$unit" --source "$src"` |

快捷入口使用下文定义的变量。保留解压目录，撤销补丁时仍使用对应的 Python 命令。

## 安装前

需要 Python 3.10+。桌面端还需要可从终端调用的 Node.js 20+。所有脚本仅依赖标准库。也可以直接在源码仓库根目录运行命令。

先保存草稿、等待任务结束。在每台有本地历史记录的设备上运行 `python backup.py`（Linux 使用 `python3`）。它通过 SQLite 在线备份接口分别复制会话库和任务索引，执行快速检查，并在用户主目录的 `zcode-session-backups` 下写入校验清单。备份可能含敏感内容，请勿上传。它不包含附件、插件、凭据和所有工作区文件。两个数据库的备份时刻可能不同。

## Windows

从托盘退出 ZCode。将第一行换成你实际安装的文件路径。以下为 PowerShell 命令。

```powershell
$archive = 'C:\Programs\ZCode\resources\app.asar'
python desktop.py check $archive
python desktop.py build $archive --out "$env:TEMP\zcode-candidate.asar"
python desktop.py install $archive
```

`build` 是可选的离线验证步骤，需要一个尚不存在的输出路径。`install` 会独立重建候选文件，在用户主目录保存原版归档，验证 Node.js 语法、归档成员和最终文件，再替换应用资源。启动 ZCode 后检查主会话、子任务目录和历史消息。若平台要求签名或安装不允许修改，请停止并使用原版。

**撤销桌面补丁**时从托盘退出，再执行以下命令。它仅恢复程序文件，不覆盖更新后的会话库。

```powershell
python desktop.py restore $archive
```

## Linux 远程端（可选）

在运行 ZCode 的同一用户下操作。先确认实际服务和当前发行路径，避免选择旧版。

```bash
systemctl --user list-units 'com.zhipu.zcode.server.*'
python3 -c 'import json,pathlib; print(json.loads((pathlib.Path.home()/".zcode/server/current.json").read_text())["releaseDir"])'
```

将示例中的单元名和路径替换为上一步的输出。

```bash
unit='com.zhipu.zcode.server.EXAMPLE.service'
src="$HOME/.zcode/server/releases/EXAMPLE/runtime/zcode.cjs"
python3 server.py install --unit "$unit" --source "$src"
"$HOME/.zcode/server/bin/zcode" running-tasks --json
```

工具在 `~/.local/share/zcode-session-speedup` 生成独立副本，通过用户服务的配置片段选择启动入口。原发行文件保留。若已有自定义启动入口，安装会停止。工具不会自动重启。确认任务列表为空、客户端允许短暂断开后，执行 `systemctl --user restart "$unit"`。

**撤销服务端补丁**时执行 `python3 server.py restore --unit "$unit"`，再于空闲时重启同一服务。工具仅移除自己的配置片段。若发行路径或文件哈希变化，启动器将使用原版程序。更新前建议先撤销补丁。

## 怎么看速度

```powershell
$day = Get-Date -Format yyyy-MM-dd
python timings.py "$HOME\.zcode\v2\logs\$day.log"
```

统计工具只读取本机日志，按打开类型输出样本数、中位数和 P95。`cold` 表示桌面端重建会话对象，仍可能命中服务端缓存或增量恢复。`resume` 统计服务器确认续传的次数。`child_leases` 是子会话引用获取次数，可能包括复用。日统计可能混入安装前的日志。不要公开原始日志。

| 一次实机验证中的场景 | 结果 |
| --- | ---: |
| Windows 重启后首次打开目标长会话，远程服务已有缓存 | 696 ms |
| 跨工作区首次打开另一条会话 | 1.89 s |
| 切回长会话，增量恢复 | 1.30 s |
| 单独选中子会话，订阅完成 | 471 ms |
| 隔离环境中远程进程也完全冷启动，仅后端订阅 | 1.74 s |

前三项是 Windows 自动化触发到应用报告可交互的单次观察，包含进入会话对象之前的等待。`totalMs` 从应用内部计时点开始，无法度量全部点击延迟或真实滚动手感。测试中打开含 235 个子任务的目录没有订阅子会话正文，选择其中一个后新增一次订阅。33 个隐藏标签同时恢复的场景另用浏览器模拟验证。以上是开发版本实测，公开版保留原文件换行，未承诺所有会话都在一秒内打开。

## 开发与边界

```bash
python -m unittest discover -s tests
node tests/renderer.cjs
```

[patches.py](patches.py) 中的字节坐标按顺序应用，只适配指定文件哈希。修改任何版本或脚本时，必须重新验证完整输出。请勿只替换版本号或跳过校验。测试使用合成数据。[MIT](LICENSE) 仅覆盖本仓库原创代码，不授予第三方软件的分发权。

## 发布新版本

维护者在确认通过测试的提交上创建并推送正式版本标签，例如以下命令中的 `v1.2.3`。版本号属于补丁工具，与 ZCode 的版本号独立。

```bash
git tag -a v1.2.3 -m "ZCode Session Speedup v1.2.3"
git push origin refs/tags/v1.2.3
```

[Release 工作流](https://github.com/simpleqt/zcode-session-speedup/actions/workflows/release.yml) 会在 Windows 和 Linux 上重新测试、打包、解压并检查安装入口。两端都通过后，GitHub 才会发布这两个包和 SHA-256 清单。普通分支推送和预发布标签不会创建 Release。
