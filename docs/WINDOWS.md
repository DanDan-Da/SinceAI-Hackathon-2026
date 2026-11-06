# Native Windows quick start

Use Windows PowerShell, PowerShell 7, or Command Prompt with Git and 64-bit Python 3.12 installed. No Node, Claude Code, WSL, Git Bash, API keys or PowerShell activation-policy changes are needed for the app.

## Fresh clone (before PR #1 is merged)

```powershell
git clone --branch codex/r1-dana-v https://github.com/DanDan-Da/SinceAI-Hackathon-2026.git
cd SinceAI-Hackathon-2026
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m src.app demo
```

Open `work\demo\report.html` in File Explorer. From PowerShell, use:

```powershell
Invoke-Item .\work\demo\report.html
```

If already cloned, save your local changes, fetch, and switch to `codex/r1-dana-v`. Cloning old main before the PR is merged gives the earlier skeleton, not the implemented app and its dependencies.

## Other commands

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m src.app ingest data\samples\dana-v.pdf
.\.venv\Scripts\python.exe -m src.app schema
.\.venv\Scripts\python.exe -m src.app demo --what-if-frame 101 --output-dir work/frame-101
```

The hypothetical frame-101 command deliberately exits 1 (FAIL); the ordinary demo exits 0 (PASS under its stated benchmark assumptions). General checking without the benchmark assumptions returns NOT_EVALUABLE, exit 2.

The research spike also runs with the installed environment and the working sample:

```powershell
.\.venv\Scripts\python.exe -I research\spike_dana_v.py data\samples\dana-v.pdf
```

## PDFs and Bash scripts

Dana V and the reviewed extraction are included on the implementation branch at `data/samples/dana-v.pdf` and `data/extracted/dana-v.json`. No fetch step is needed for R1. The `.sh` fetch/verification scripts are older, optional original-design maintenance tools, not app prerequisites; they require a Bash environment.

For an owner who has separately populated the protected originals, the existing Python checksum script has a read-only verification mode usable on Windows:

```powershell
.\.venv\Scripts\python.exe scripts\checksum_designs.py --verify
```

Always include `--verify`: its default mode writes a checksum manifest. Codex does not run it against the protected originals. For other documents such as PERSEUS, get a working copy from the source links in `docs/challenge/SOURCES.md` or obtain the owner's already-downloaded copy; keep generated work under `work/`. Do not run the old fetch script to populate protected originals from an agent.

## Troubleshooting and verification

- `py` is missing: install Python 3.12 with the Windows launcher, or use `python -m venv .venv` only after `python --version` reports 3.12.
- Imports fail: use this branch and the exact environment executable above, then reinstall `requirements.txt`. All three runtime dependencies are declared; a system Python outside `.venv` will not have them.
- The project and tests explicitly read/write UTF-8, including reports on Windows hosts using a legacy default encoding.
- A symlink-escape test is skipped only when Windows reports privilege error 1314; Developer Mode enables the test without administrator rights. Other tests still run.
- The Claude guard parses Bash commands. Testing that parser on Windows is not a security audit of native PowerShell commands or Windows ACLs. The app does not require Claude or that hook; its output is restricted to `work/`.
- A Windows/Ubuntu Python 3.12 workflow is prepared locally (`codex/windows-ci-workflow`), but GitHub rejected publication because the current OAuth token lacks `workflow` scope. Native Windows CI has not run yet. The local suite passes, including an emulated Windows cp1252 encoding regression. Authorize the workflow scope before publishing the prepared workflow.

Python reference: https://docs.python.org/3.12/library/venv.html
