# Work log

This log records work evidenced in the project and conversation. It does not imply that provider-backed experiments were run.

## 2026-12-21 — Initial implementation

- Inspected the initially empty workspace and confirmed Python, Node, and core Python web dependencies were available.
- Read the pasted project requirements and inspected the supplied DOCX asset pack.
- Extracted the DOCX paragraphs to `case_asset.txt`, preserving the charge sheet, evidence restrictions, and advocate/judge profile text.
- Implemented a FastAPI application, seven fixed agent definitions, OpenAI/Anthropic/Gemini/OpenAI-compatible provider adapters, and SQLite experiment persistence.
- Implemented four independent advocate calls followed by three independent judge calls, with judges receiving advocate submissions but no other judge output.
- Added an HTML dashboard for overview, agent configuration, simulation, reports, comparisons, and research summaries.
- Added JSON/CSV export endpoints, environment configuration template, README, and structural tests.
- Verification recorded: `python -m pytest -q` returned 4 passed; API agent/status endpoints returned seven agents; dashboard returned HTTP 200.
- No provider key was configured for a model-backed experiment, so no live model results, costs, or quality scores were recorded.

## 2026-12-22 — Submission preparation

- Checked Git status and remotes; the workspace was not initialized as a Git repository and had no remote configured.
- Added `.gitignore` to exclude `.env`, virtual environments, caches, and SQLite runtime data.
- Added this work log and `PROJECT_OVERVIEW.md` with component descriptions and known limitations.
- Git initialization, commit, push, and a public repository link remain pending until a remote is available.

## 2026-12-25 — Tribunal 2.0 experimental integrity pass

- Audited the current FastAPI/SQLite implementation, provider call path, tests, and single-file dashboard before modifying it.
- Enforced Strategy A as one provider/model assignment for all seven agents. Strategy B now requires all seven agent assignments and rejects duplicate model IDs, including duplicates across providers.
- Added paired A/B execution with five repetitions by default, randomized strategy order per pair, and shared pair IDs. Both configurations are validated before model calls begin.
- Expanded per-call records to include exact system/user prompts, temperature, start/end times, duration, status, output, usage, and failures.
- Added persistent blind review cards, shuffled anonymous scoring payloads, six rubric dimensions, draft/final scoring, locked finalized scores, and mapping reveal only after all cards have a completed score.
- Updated the simulation and blind review UI and documented current statistical/model-discovery limitations.
- Verification recorded: `python -m pytest -q` returned 8 passed; app import reported seven agents; local `/api/agents` and `/` returned successfully. No live provider experiment was run during this change.
