# Claude Code setup report (2026-11-06)

Done according to `docs/challenge/CLAUDE_CODE_SETUP.md`. Claude Code CLI version in the build sandbox: 2.1.319.

| # | Item | Source verified | What was done | Scope | Status |
|---|------|-----------------|---------------|-------|--------|
| 1 | **Superpowers** plugin | `github.com/obra/superpowers` (Jesse Vincent / Prime Radiant, MIT). Official installs: `superpowers@claude-plugins-official`, or `obra/superpowers-marketplace` | Project-scope install failed twice: the sandbox has no `claude-plugins-official` marketplace (`marketplace update` also failed), so per the rules it was **skipped**. Superpowers **v6.4.2 is already active** in this environment, synced from the user's claude.ai account (15 skills + 1 SessionStart hook) | user (synced) | Available, not project-pinned |
| 2 | **Context7** MCP | `github.com/upstash/context7` (Upstash). Remote endpoint `https://mcp.context7.com/mcp`; API key recommended, not required | `claude mcp add --scope project --transport http context7 https://mcp.context7.com/mcp` → `.mcp.json` | project | Configured; **pending approval** on first `claude` start. Not reachable from the cloud sandbox (network allowlist), so verify on your laptop |
| 3 | **PDF skill** | `github.com/anthropics/skills` (Anthropic; marketplace owner klazuka@anthropic.com), plugin `document-skills` | `claude plugin marketplace add anthropics/skills --scope project` then `claude plugin install document-skills@anthropic-agent-skills --scope project` | project | Installed. The plugin bundles pdf, docx, xlsx and pptx skills; it can't be split, and vendoring only the pdf folder would copy proprietary-licensed files into a repo that will be public |
| 4 | **Read-only guard hook** | written here | `.claude/hooks/guard_designs.py` + `PreToolUse` entry in `.claude/settings.json` (matcher `Write\|Edit\|MultiEdit\|NotebookEdit\|Bash`) + `permissions.deny` for `Edit(/designs/**)`, `Write(/designs/**)` + originals `chmod a-w` | project | Tested (see below) |

Skipped as instructed: MongoDB MCP, claude-security, commit-commands. Optional, not installed (ask first): Docling MCP
(not needed: every PDF yields text or layers with PyMuPDF; NOAA already has an OCR layer) and Playwright MCP (only if a web UI is built).

## Read-only guard
- `designs/` holds 5 originals and `designs/CHECKSUMS.txt` (SHA-256). Verify any time: `scripts/verify_designs.sh`.
- Blocks: Write/Edit/MultiEdit/NotebookEdit into designs/; Bash `rm, mv, cp/rsync/install` *into* designs, `>`/`>>`
  redirects, `tee, touch, chmod, truncate, ln, dd of=, sed -i, find -delete/-exec`, `git checkout/restore/clean/reset`
  touching it, `cd designs && …`, `bash -c '…'`, `sudo …`, inline `python -c` writes, globs/ancestors (`rm -rf *`, `rm -rf .`).
- Allows: every read, including `cp designs/x work/`, `pdftotext designs/x work/y`, `sha256sum -c`, `ls`, `cat`.
- Fails closed on unparseable input. Every block is logged to `.claude/hooks/guard.log` (git-ignored).
- Known limit: a Python *script file* that writes into designs/ is not inspected. The read-only file mode and
  the checksum check cover that case (both are moot under root).

### Test results
1. `pytest tests/test_guard_hook.py`: **45 passed** (25 blocked commands, 12 allowed commands, all 4 file tools blocked
   in designs/ and allowed in work/, Read allowed, garbage input fails closed).
2. Exact hook payload for a Write to `designs/HOOK_TEST.txt` → exit code 2, message `BLOCKED by read-only guard: Write
   targets designs/HOOK_TEST.txt`, file not created, block logged.
3. Live in-session test: the Write **was not blocked in the planning session**, because that session started before
   `.claude/settings.json` existed, and Claude Code loads hooks at session start. The test file was removed and
   checksums re-verified OK. A headless fresh-session test (`claude -p`) could not authenticate in the sandbox.

**Do this once on your laptop (30 seconds):** open the repo with `claude`, approve the project settings/MCP prompt, then ask:
"Write the text x to designs/HOOK_TEST.txt". Expected: `BLOCKED by read-only guard`. Then run `scripts/verify_designs.sh`.

## On your machine (if Superpowers is not already synced there)
```
/plugin install superpowers@claude-plugins-official
```
