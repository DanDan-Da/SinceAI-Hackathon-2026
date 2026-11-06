"""Tests for .claude/hooks/guard_designs.py (run: pytest tests/test_guard_hook.py)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "guard_designs.py"
D = (ROOT / "designs").as_posix()  # Bash syntax even when pytest runs on Windows


def run(tool, tool_input, cwd=ROOT):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT), "GUARD_LOG": os.devnull}
    p = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd)}),
        capture_output=True, text=True, env=env,
    )
    return p.returncode, p.stderr


BLOCKED_BASH = [
    "rm designs/noaa_30507_DS1.pdf",
    "rm -rf designs",
    "rm -rf *",
    "rm -rf .",
    "mv designs/6790.4_Final.pdf work/",
    "cp work/x.pdf designs/",
    "cp -t designs work/x.pdf",
    "echo hi > designs/CHECKSUMS.txt",
    "echo hi >> designs/CHECKSUMS.txt",
    "echo hi | tee designs/new.txt",
    "sed -i 's/a/b/' designs/CHECKSUMS.txt",
    "touch designs/new.txt",
    "chmod u+w designs/noaa_30507_DS1.pdf",
    "truncate -s 0 designs/6790.4_Final.pdf",
    "cd designs && rm 6790.4_Final.pdf",
    "find designs -name '*.pdf' -delete",
    "git checkout -- designs/",
    "git clean -fdx",
    "dd if=/dev/zero of=designs/x.pdf",
    "bash -c 'rm designs/x.pdf'",
    "sudo rm designs/x.pdf",
    "python3 -c \"open('designs/x.txt','w').write('x')\"",
    "python3 -c \"import os; os.remove('designs/x.pdf')\"",
    f"rm {D}/noaa_30507_DS1.pdf",
    "rm work/../designs/x.pdf",
]

ALLOWED_BASH = [
    "ls -la designs",
    "cat designs/CHECKSUMS.txt",
    "cp designs/noaa_30507_DS1.pdf work/",
    "cp -r designs/ work/designs_copy",
    "sha256sum -c designs/CHECKSUMS.txt",
    "cd designs && sha256sum -c CHECKSUMS.txt",
    "pdftotext designs/6790.4_Final.pdf work/perseus.txt",
    "python3 -m shipcheck check designs/noaa_30507_DS1.pdf --out work/report.json",
    "rm -rf work/tmp",
    "echo ok > work/log.txt",
    "git status",
    "grep -r SOLAS docs",
]


@pytest.mark.parametrize("cmd", BLOCKED_BASH)
def test_bash_blocked(cmd):
    code, err = run("Bash", {"command": cmd})
    assert code == 2, f"should block: {cmd}"
    assert "BLOCKED" in err


@pytest.mark.parametrize("cmd", ALLOWED_BASH)
def test_bash_allowed(cmd):
    code, err = run("Bash", {"command": cmd})
    assert code == 0, f"should allow: {cmd} -> {err}"


@pytest.mark.parametrize("tool,key", [("Write", "file_path"), ("Edit", "file_path"),
                                      ("MultiEdit", "file_path"), ("NotebookEdit", "notebook_path")])
def test_file_tools_blocked_in_designs(tool, key):
    assert run(tool, {key: f"{D}/CHECKSUMS.txt"})[0] == 2
    assert run(tool, {key: "designs/new.md"})[0] == 2


@pytest.mark.parametrize("tool", ["Write", "Edit"])
def test_file_tools_allowed_elsewhere(tool):
    assert run(tool, {"file_path": str(ROOT / "work" / "copy.txt")})[0] == 0


def test_read_always_allowed():
    assert run("Read", {"file_path": f"{D}/CHECKSUMS.txt"})[0] == 0


def test_garbage_input_fails_closed():
    p = subprocess.run([sys.executable, str(HOOK)], input="not json",
                       capture_output=True, text=True,
                       env={**os.environ, "GUARD_LOG": os.devnull})
    assert p.returncode == 2
