# Project rules (Since AI hackathon, Meyer's Challenge)

- Python 3.12 in `.venv/`.
- Compliance decisions come only from deterministic rules in `src/engine`.
  The LLM only extracts facts (`src/extract`) and explains findings (`src/explain`).
- Every finding needs a rule edition, a source reference and an evidence pointer.
  A missing fact is never a silent pass.
- Never modify anything in `designs/`. Work on copies in `work/`.
- Do not use Blender.
