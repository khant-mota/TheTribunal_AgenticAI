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
- Progress is polled while jobs run and records are stored in SQLite. Agent outputs are written immediately as each call finishes; after a server restart, unfinished jobs are marked interrupted and completed agent records remain available.
- The evidence ledger lists citation IDs but cannot automatically verify that a citation supports the surrounding claim.
- Statistical inference relies on a small number of repeated model calls and t-test assumptions. It is exploratory only.
- Printable HTML reports open the browser print dialog and can be saved as PDF; direct server-generated PDF output is not implemented. A radar score chart and paired statistics are present, but the full latency/token/cost chart suite and model performance leaderboard are not.
- Detailed replay is available from stored calls. Automatic evidence-grounding scores, reliable cost pricing, and broad provider failure-injection tests remain incomplete.
- Actual model/provider calls require configured credentials; no live results are included in the repository.
