# Claude Code setup: Meyer Turku ship-compliance hackathon

Read this file first. Do the setup below, then report what you installed. Do not start building the project yet.

## Rules for installing anything
- Install only the items listed under "Install". Skip everything else.
- Before installing each item, confirm its official source (publisher or official repo) and read what it does. If a source looks unofficial or unclear, skip it and tell me.
- Use project scope where the tool supports it.
- Syntax varies by version. Check `claude plugin --help` and `claude mcp add --help` instead of guessing.
- If an install fails twice, skip it and move on.

## Install
1. **Superpowers** (plugin): planning, TDD, debugging and verification skills.
2. **Context7** (MCP server): current docs for ezdxf, Shapely, PyMuPDF, ifcopenshell, Pydantic, pytest.
3. **PDF skill** (Anthropic document skills): reading and extracting from PDFs.
4. **Read-only guard hook** (PreToolUse): see below.

## Optional (ask me before installing)
- **Docling MCP**: only if PyMuPDF/pdfplumber struggle with the rule documents.
- **Playwright MCP**: only if we build a web UI.

## Skip
MongoDB MCP (unless we use Atlas), claude-security, commit-commands.

## Read-only guard hook
Meyer's design files must never be modified.
- Create a `PreToolUse` hook that blocks Write, Edit and Bash commands that would modify, move or delete anything under `designs/` (create this folder if missing).
- Reads are always allowed. Work happens on copies in `work/`.
- Store a SHA-256 of each original in `designs/CHECKSUMS.txt` so we can prove it was untouched.
- Test the hook once: try a write to `designs/` and confirm it is blocked.

## Project constraints (keep in mind)
- Challenge: automated class and regulatory compliance checking of ship designs (DNV class rules, SOLAS, MARPOL, COLREG, Load Line, Tonnage, PVAG, ADA).
- Do NOT use Blender (Meyer said it damages their designs). Use read-only libraries (trimesh, cadquery, ifcopenshell, ezdxf) on copies.
- Python CLI core. Deterministic typed rule engine with clause IDs and evidence pointers. The LLM only extracts facts and explains.
- Start narrow: 5 to 10 rules on 2D general arrangement plans.
- Deliverables: short demo (YouTube link), code repository, and documentation covering deployment.

## When finished
Reply with: what you installed, what you skipped and why, and the result of the hook test.
