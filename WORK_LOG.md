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

## 2026-12-25 — Remaining research features

- Added provider-specific model catalog and model availability endpoints for OpenAI, Anthropic, Gemini, and compatible APIs; added a catalog-backed allocation UI.
- Added a paired analysis endpoint with descriptive summaries, paired t confidence intervals, paired t-tests, and Cohen's dz. Multiple reviewer scores are aggregated within outputs, and repetitions are the analysis units.
- Added evidence IDs F01–F09 to prompts and an evidence citation ledger that explicitly does not claim semantic validation.
- Added printable research report HTML, complete evaluation CSV export, transient retry handling, output-token caps, provider token usage normalization, and in-memory job progress polling.
- Added blind-review draft retrieval by reviewer ID and an analysis table in the comparison page.
- Verification recorded: `python -m pytest -q` returned 10 passed; JavaScript syntax parsed with Node; FastAPI imported with 22 routes. No live provider-backed experiments were run.
- Remaining incomplete items are documented in `PROJECT_OVERVIEW.md`, especially access-controlled blinding, durable live progress, server-generated PDF, full charts, richer replay, and semantic evidence validation.
- Continued the pass with configured-provider model catalog endpoints and availability checks, paired 95% intervals/t-tests/effect sizes, F01–F09 citation prompts/ledger, provider retry handling, normalized usage, max output token settings, and polled job progress.
- Added printable report HTML, finalized blind-score CSV export, agent dossier JSON export, blind draft retrieval, and a comparison analysis table.
- Verification recorded after those additions: 10 tests passed and the dashboard script passed Node syntax parsing. Provider-backed calls remain untested because no experiment was run.
- Follow-up: added persisted job-state records with restart interruption marking, provider output-token caps, retry/backoff for transient provider errors, a comparison radar chart, and a complete per-agent dossier endpoint.
- Blind review remains explicitly documented as UI-hidden rather than access-controlled. Server-side PDF generation and the broader comparison chart/report suite remain outstanding.
- Completed follow-up: added distinct admin/reviewer token scopes, reviewer-only deck URLs, restricted reviewer scoring APIs, and an isolated `review.html` scoring screen. The `.env.example` now includes both optional tokens.
- Added stored-output hearing replay endpoints/pages and persisted interrupted-job status. Updated documentation with secure-review setup and remaining limitations.
- Verification recorded: 13 tests passed, both browser scripts passed Node syntax parsing, and homepage/reviewer page returned HTTP 200 with seven agent definitions.
- Continued: each advocate/judge execution now persists immediately to `agent_executions`, with an admin-only endpoint for in-progress records and job UI polling for saved output count. Expanded printable reports to include abstract, hypothesis, architecture, methodology, model lineup, rubric, observed results, paired analysis where available, limitations, conclusion, and individual records.
- Verification after incremental persistence/report changes: 15 tests passed, both frontend scripts parsed, and API smoke checks passed. Provider-backed calls remain untested.

## 2026-12-29 — OpenRouter and model assignment UX

- Added OpenRouter as a first-class provider using `OPENROUTER_API_KEY`, OpenRouter's catalog, and its chat completions API; added optional `OPENROUTER_SITE_URL` attribution.
- Reworked Agent Configuration: Approach A has one shared provider/model choice; Approach B has a separate provider/model searchable field for each agent. Catalogs are provider-specific and the simulation consumes those saved assignments without JSON editing.
- Added an OpenRouter adapter test; all 16 tests passed. Both frontend scripts passed syntax parsing and the app still serves seven agents. No live OpenRouter key was used in tests.
- Follow-up correction: replaced the autocomplete text inputs with actual provider-specific `<select>` controls for the shared Approach A model and each Approach B agent. Added a UI regression test to prevent the free-text model entry from returning.
- Verification after the dropdown correction: all 17 tests passed, frontend scripts parsed, and the local app returned HTTP 200 with seven agents. No live model catalog request was made.
- Fixed report rendering for failed/empty agent responses with `text: null`; the report now falls back to the recorded error or a safe placeholder. Also hardened verdict and evidence parsing against null text.
- Added a regression test using a null agent response. All 17 tests pass after the fix.
- Fixed the printable report route collision with the generic report endpoint and added coverage that asserts the report includes research question, limitations, and conclusion sections.
# 2026-12-29 — Prepare live deployment

- Made the SQLite location configurable with `TRIBUNAL_DB_PATH` and ensured its parent directory exists at startup.
- Added `/healthz` for hosting platform health checks and a regression test.
- Added a Docker image definition and `.dockerignore`; excluded local secrets, databases, and generated PDF exports from the image context.
- Documented Render and generic Docker deployment, persistent storage, required server secrets, and the distinction between repository and live application URLs.
- Validation: `python -m pytest -q` — 18 passed; `git diff --check` clean.
