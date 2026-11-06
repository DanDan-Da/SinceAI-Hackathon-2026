#!/usr/bin/env python3
"""PreToolUse guard: Meyer design originals under designs/ are read-only.

Blocks Write / Edit / MultiEdit / NotebookEdit targeting designs/, and Bash
commands that would modify, move or delete anything under designs/.
Reads are always allowed (Read, Glob, Grep, `cat`, `cp designs/x work/`...).

Protocol (Claude Code hooks): JSON on stdin; exit 2 + stderr = block.
Fails CLOSED: if the input cannot be parsed for a guarded tool, it blocks.
Every block is appended to .claude/hooks/guard.log for the audit trail.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shlex
import sys
from datetime import datetime, timezone

GUARDED_FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}

# Commands where ANY path argument touching designs/ means modification.
MUTATING_ANY_ARG = {
    "rm", "rmdir", "unlink", "shred", "truncate", "touch", "chmod", "chown",
    "chgrp", "chattr", "setfacl", "mv", "ln", "tee", "mkdir", "mkfifo",
    "mknod", "srm", "trash", "trash-put", "gio",
}
# Commands where only the DESTINATION matters (reading from designs is fine).
COPY_LIKE = {"cp", "rsync", "install", "scp", "ditto"}
# In-place editors: block if -i/--in-place and a designs/ path is present.
IN_PLACE = {"sed", "perl", "ruby", "awk", "gawk"}
INTERPRETERS = {"python", "python3", "node", "perl", "ruby", "php", "deno", "bun"}
SHELLS = {"sh", "bash", "zsh", "dash", "fish"}
WRAPPERS = {"sudo", "env", "nice", "nohup", "time", "command", "builtin",
            "exec", "xargs", "timeout", "stdbuf", "ionice", "doas"}
GIT_MUTATING = {"rm", "mv", "clean", "checkout", "restore", "reset", "stash",
                "apply", "am", "switch", "lfs"}
WRITE_CODE_PATTERNS = re.compile(
    r"open\s*\([^)]*['\"][wax+]|write_text|write_bytes|\.write\(|unlink|"
    r"remove\(|rmtree|rename|replace\(|shutil\.(move|copy)|os\.(remove|rename)|"
    r"\.save\(|truncate|chmod|writeFile|appendFile|rmSync|unlinkSync|renameSync|"
    r"fs\.rm|File\.write|File\.delete|>\s*['\"]?designs"
)
OPERATORS = {";", "&&", "||", "|", "&", "\n", "(", ")", "|&"}
REDIRECTS = {">", ">>", ">|", "&>", "&>>", "1>", "2>", "1>>", "2>>", "<>"}


def project_dir() -> str:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return os.path.realpath(env)
    return os.path.realpath(os.path.join(os.path.dirname(__file__), "..", ".."))


PROJECT = project_dir()
DESIGNS = os.path.join(PROJECT, "designs")


def resolve(path: str, cwd: str) -> str:
    path = os.path.expanduser(os.path.expandvars(path))
    if not os.path.isabs(path):
        path = os.path.join(cwd, path)
    return os.path.realpath(path)


def touches_designs(path: str, cwd: str) -> bool:
    """True if path is designs/, inside it, or an ancestor of it
    (deleting/moving an ancestor would take designs/ with it)."""
    candidates = [path]
    if any(ch in path for ch in "*?["):
        expanded = glob.glob(os.path.join(cwd, path) if not os.path.isabs(path) else path)
        candidates = expanded or [path]
    for c in candidates:
        r = resolve(c, cwd)
        if r == DESIGNS or r.startswith(DESIGNS + os.sep):
            return True
        if DESIGNS.startswith(r.rstrip(os.sep) + os.sep):  # ancestor
            return True
    return False


def inside_designs(path: str, cwd: str) -> bool:
    r = resolve(path, cwd)
    return r == DESIGNS or r.startswith(DESIGNS + os.sep)


def block(reason: str, tool: str, detail: str) -> None:
    try:
        log = os.environ.get("GUARD_LOG") or os.path.join(PROJECT, ".claude", "hooks", "guard.log")
        with open(log, "a") as fh:
            fh.write(json.dumps({
                "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "tool": tool, "reason": reason, "detail": detail[:500],
            }) + "\n")
    except OSError:
        pass
    sys.stderr.write(
        f"BLOCKED by read-only guard: {reason}\n"
        "designs/ holds Meyer's original files and must never be modified, moved "
        "or deleted. Copy what you need into work/ and edit the copy, e.g. "
        "`cp designs/<file> work/`.\n"
    )
    sys.exit(2)


def split_segments(command: str) -> list[list[str]]:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    tokens = list(lexer)
    segments, cur = [], []
    for t in tokens:
        if t in OPERATORS:
            if cur:
                segments.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        segments.append(cur)
    return segments


def strip_wrappers(seg: list[str]) -> list[str]:
    i = 0
    while i < len(seg):
        tok = seg[i]
        base = os.path.basename(tok)
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", tok):  # VAR=x cmd
            i += 1
            continue
        if base in WRAPPERS:
            i += 1
            while i < len(seg) and seg[i].startswith("-"):
                i += 1
            if base == "timeout" and i < len(seg) and re.fullmatch(r"[\d.]+[smhd]?", seg[i]):
                i += 1
            continue
        break
    return seg[i:]


def check_segment(seg: list[str], cwd: str, raw: str) -> str | None:
    # Redirections anywhere in the segment: `> designs/x`, `>>designs/x`
    for i, tok in enumerate(seg):
        if tok in REDIRECTS and i + 1 < len(seg) and inside_designs(seg[i + 1], cwd):
            return f"shell redirection writes into {seg[i + 1]}"
        m = re.match(r"^(?:\d?>>?|&>>?)(.+)$", tok)
        if m and inside_designs(m.group(1), cwd):
            return f"shell redirection writes into {m.group(1)}"
    # Drop redirection tokens before analysing argv.
    argv, skip = [], False
    for tok in seg:
        if skip:
            skip = False
            continue
        if tok in REDIRECTS or tok == "<":
            skip = True
            continue
        argv.append(tok)
    argv = strip_wrappers(argv)
    if not argv:
        return None
    cmd = os.path.basename(argv[0])
    args = argv[1:]
    paths = [a for a in args if not a.startswith("-")]

    if cmd in MUTATING_ANY_ARG:
        for p in paths:
            if touches_designs(p, cwd):
                return f"`{cmd}` would modify {p}"
    if cmd in COPY_LIKE:
        dest = None
        for j, a in enumerate(args):
            if a in ("-t", "--target-directory") and j + 1 < len(args):
                dest = args[j + 1]
            elif a.startswith("--target-directory="):
                dest = a.split("=", 1)[1]
        if dest is None and paths:
            dest = paths[-1]
        if dest and inside_designs(dest, cwd):
            return f"`{cmd}` would write into {dest}"
    if cmd in IN_PLACE and any(a.startswith("-i") or a == "--in-place" or
                               (a.startswith("-") and "i" in a and not a.startswith("--"))
                               for a in args):
        for p in paths:
            if inside_designs(p, cwd):
                return f"`{cmd} -i` would edit {p} in place"
    if cmd == "dd":
        for a in args:
            if a.startswith("of=") and inside_designs(a[3:], cwd):
                return f"`dd` would write {a[3:]}"
    if cmd == "find" and any(a in ("-delete", "-exec", "-execdir", "-ok") for a in args):
        for p in paths:
            if touches_designs(p, cwd):
                return "`find` with -delete/-exec over designs/"
    if cmd == "git" and args:
        sub = next((a for a in args if not a.startswith("-")), "")
        if sub in GIT_MUTATING:
            rest = [a for a in args[args.index(sub) + 1:] if not a.startswith("-")]
            if sub in ("clean", "reset", "stash") or not rest or \
                    any(touches_designs(p, cwd) for p in rest if p != "--"):
                return f"`git {sub}` could alter files under designs/"
    if cmd in SHELLS and "-c" in args:
        inner = args[args.index("-c") + 1] if args.index("-c") + 1 < len(args) else ""
        return check_command(inner, cwd)
    if cmd in INTERPRETERS or cmd.startswith("python"):
        if "designs" in raw and WRITE_CODE_PATTERNS.search(raw):
            return f"`{cmd}` code mentions designs/ and performs file writes"
    return None


def check_command(command: str, cwd: str) -> str | None:
    try:
        segments = split_segments(command)
    except ValueError:
        if "designs" in command:
            return "unparseable shell command that mentions designs/"
        return None
    for seg in segments:
        if seg and seg[0] in ("cd", "pushd") and len(seg) > 1:
            cwd = resolve(seg[1], cwd)
            continue
        reason = check_segment(seg, cwd, command)
        if reason:
            return reason
    return None


def main() -> None:
    raw = sys.stdin.read()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        block("hook received unparseable input (failing closed)", "?", raw)
    tool = data.get("tool_name", "")
    tin = data.get("tool_input", {}) or {}
    cwd = os.path.realpath(data.get("cwd") or PROJECT)

    if tool in GUARDED_FILE_TOOLS:
        target = tin.get("file_path") or tin.get("notebook_path") or ""
        if not target:
            block(f"{tool} call without a file path (failing closed)", tool, json.dumps(tin))
        if inside_designs(target, cwd):
            block(f"{tool} targets {target}", tool, target)
    elif tool == "Bash":
        command = tin.get("command", "")
        reason = check_command(command, cwd)
        if reason:
            block(reason, tool, command)
    sys.exit(0)


if __name__ == "__main__":
    main()
