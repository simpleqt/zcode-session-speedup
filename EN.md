# ZCode Session Speedup

[![CI](https://github.com/simpleqt/zcode-session-speedup/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/simpleqt/zcode-session-speedup/actions/workflows/tests.yml)

[中文说明](README.md)

An unofficial experiment for Windows 4.2.1.11467 and Linux x64 4.2.1. The tools accept exact file hashes only. Supply your own permitted installation. No application archives, credentials or session data are distributed.

The renderer mounts each child session or directory on its first visible selection. It keeps bounded, detached remote snapshots for up to ten minutes and uses the existing resume protocol when the server accepts the retained version. A renderer can keep up to 48 snapshots and 40,000 rows in total. The optional Linux override increases idle retention to 120 minutes and tries to reduce 49 or more resident sessions to 24. More retention can increase memory usage.

## Remote subagent models

Use the Windows tools from `main` for this fix. The v1.0.0 archives predate it. The optional Linux retention patch is independent.

Connect to the Linux host, open Settings → Subagents and choose its user or workspace scope. Change the model for a built-in or plugin agent, or select a model when creating or editing a custom agent. Save and reopen the scope to verify. Remote user settings read the selected device's catalog. Reconnect if it is offline. Agent files and credentials are not copied between devices.

To upgrade from v1.0.0, back up your data, quit the desktop app and run `python desktop.py install $archive` with the new tools. This requires the original backup created by the first install. Use the new restore command to return to the unmodified desktop app.

## Install from a release

Download the Windows ZIP or Linux x64 tar.gz and `SHA256SUMS` from [Releases](https://github.com/simpleqt/zcode-session-speedup/releases). Compare the checksum using `Get-FileHash .\zcode-session-speedup-windows.zip` or `sha256sum zcode-session-speedup-linux-x64.tar.gz`. Extract the package and open a terminal in the extracted directory. These kits contain patch scripts only. Follow the prerequisites and backup steps below. For the install step you can use `.\install.cmd $archive` on Windows or `./install.sh --unit "$unit" --source "$src"` on Linux. Use the Python commands below for rollback.

Maintainers can push a version tag such as `v1.2.3` to run both test suites and publish the two tested archives with their checksums. Branch pushes do not create releases.

## Try it

Use Python 3.10+ and Node.js 20+. Save drafts and wait for tasks to finish. Run `python backup.py` on each machine first. Keep the resulting private SQLite copies under your home directory out of source control. They exclude attachments and other external files. Copying the two databases is not a single transaction.

Quit ZCode from the Windows tray and substitute your own file path in PowerShell.

```powershell
$archive = 'C:\Programs\ZCode\resources\app.asar'
python desktop.py check $archive
python desktop.py install $archive
```

Start the app. Open a long conversation, switch away for over 30 seconds, and return. Open a child directory and select one item. Summarize timings with `python timings.py PATH_TO_DESKTOP_LOG`. Local timing starts after the UI action, so use a separate stopwatch for end-to-end comparisons. To restore the application, exit from the tray and run `python desktop.py restore $archive`. Restoration does not overwrite chat history. Restore before updating. Do not disable any required platform protections.

The optional Linux user-service override requires an idle maintenance window. Find the current release in `~/.zcode/server/current.json` and your unit using `systemctl --user list-units 'com.zhipu.zcode.server.*'`.

```bash
unit='com.zhipu.zcode.server.EXAMPLE.service'
src="$HOME/.zcode/server/releases/EXAMPLE/runtime/zcode.cjs"
python3 server.py install --unit "$unit" --source "$src"
"$HOME/.zcode/server/bin/zcode" running-tasks --json
```

When the task list is empty and clients can disconnect briefly, run `systemctl --user restart "$unit"`. To roll back, run `python3 server.py restore --unit "$unit"` and restart during idle time. The original release stays on disk.

## Verification

Run `python -m unittest discover -s tests` and `node tests/renderer.cjs`. The [Chinese guide](README.md) includes field observations. One long session opened in 696 ms with a warm server. Another workspace took 1.89 s. A fully cold backend alone took 1.74 s. Results vary with the workspace, history and server state.

MIT applies only to the original tools in this repository. This project is independent of the ZCode vendor.
