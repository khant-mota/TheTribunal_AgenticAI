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

- Blind review currently hides strategy and model in its UI/API card payload but is not an access-controlled reviewer environment; a person with general app API access could inspect experiment endpoints. Do not claim robust blinding for unsupervised external reviewers yet.
- Progress is polled from in-memory job state. Jobs are lost on server restart, and per-agent results persist when a strategy execution finishes rather than incrementally during each call.
- The evidence ledger lists citation IDs but cannot automatically verify that a citation supports the surrounding claim.
- Statistical inference relies on a small number of repeated model calls and t-test assumptions. It is exploratory only.
- Printable report HTML can be saved as PDF through the browser print dialog; server-generated PDF output is not implemented.
- The chart suite, full live verdict chambers, replay timeline, cost pricing tables, automatic evidence-grounding scores, and broad provider failure-injection tests remain incomplete.
- Actual model/provider calls require configured credentials; no live results are included in the repository.
