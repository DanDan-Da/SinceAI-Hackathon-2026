# Since AI Hackathon 2026: Meyer's Challenge

Compliance checking of designs. Decisions come only from deterministic rules
in `src/engine`; the LLM only extracts facts and explains findings. See `AGENTS.md`.

## How to run

Setup (Python 3.12):

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python pytest
cp .env.example .env   # then fill in your key
```

Tests:

```bash
.venv/bin/pytest
```

Design integrity (hash everything in `designs/`, then verify it is unchanged):

```bash
.venv/bin/python scripts/checksum_designs.py
.venv/bin/python scripts/checksum_designs.py --verify
```

The app itself is not built yet; its run command will be added here.

## Demo steps

TODO (the app is not built yet)
