# Project overview

THE TRIBUNAL is a local research app for comparing homogeneous and heterogeneous model configurations on fictional case TRB-JS-001. It addresses moral and political justification, not criminal liability.

## Components

- `main.py`: FastAPI, provider adapters, seven-agent orchestration, paired runs, SQLite persistence, retries, catalog checks, analysis, and exports.
- `index.html`: responsive courtroom-themed application with configuration, simulation, evidence ledger, blind review, reports, and comparison views.
- `case_asset.txt` plus the original DOCX: authoritative case facts and profiles.
- `test_app.py`: structural and validation tests.
- `tribunal.sqlite3`: local runtime DB, ignored by Git.

## Research design

Strategy A uses one exact provider/model assignment for all agents. Strategy B requires seven unique model IDs. Paired repetitions randomize which condition runs first and retain a shared pair ID. Each model response stores prompt text, version, settings, timestamps, usage if provided, response, and error. Advocate and judge context isolation is preserved.

Blind evaluation stores individual reviewer ratings for six rubric dimensions. Analysis averages reviewers per response and agent scores per repetition before comparing paired runs. It provides descriptive summaries, paired t-tests, confidence intervals, and Cohen's dz, with warnings about small samples. These tests do not isolate heterogeneity from the selected provider/model capabilities.

## Remaining limitations

- Blind review supports separate `TRIBUNAL_ADMIN_TOKEN` and `TRIBUNAL_REVIEW_TOKEN` scopes and a reviewer-only deck route. Both tokens must be configured with distinct values for scoped review. If tokens are unset, local development is intentionally unauthenticated and blind review is not secure against a technically curious user.
- Progress is polled while jobs run and the job record is stored in SQLite. After a server restart, an unfinished job is marked interrupted; outputs persist when each strategy execution finishes rather than incrementally after each agent.
- The evidence ledger lists citation IDs but cannot automatically verify that a citation supports the surrounding claim.
- Statistical inference relies on a small number of repeated model calls and t-test assumptions. It is exploratory only.
- Printable report HTML can be saved as PDF through the browser print dialog; server-generated PDF output is not implemented. A radar comparison chart is present, but the full chart suite and detailed distribution plots are not.
- The complete multi-stage report structure, detailed replay timeline, cost pricing tables, automatic evidence-grounding scores, and broad provider failure-injection tests remain incomplete.
- Actual model/provider calls require configured credentials; no live results are included in the repository.
