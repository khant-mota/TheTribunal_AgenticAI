# THE TRIBUNAL

An academic, locally runnable seven-agent experiment on the moral and political justification for Jon Snow's killing of Daenerys. This is not a criminal law exercise. The supplied DOCX is the authoritative case source; `case_asset.txt` is the prompt source extracted from it. The three judge profiles apply philosophical ideas and do not claim to speak for Kant, Mill, or Arendt.

## Run locally

Python 3.10+:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set provider API keys in .env; .env is ignored by Git.
uvicorn main:app --reload
```

Open http://127.0.0.1:8000. The app loads `.env` server-side. SQLite records persist in `tribunal.sqlite3`, which is excluded from Git.

## Agents and information flow

The four advocates receive the same case record and only their own profile, and run independently. After advocate submissions complete, the judges each receive the charge sheet and all four advocate arguments. No judge output is passed into another judge's context. Partial advocate outcomes are retained if a call fails.

Only agreed facts and HBO series events through Season 8, Episode 6 are admissible. Label predictions and alternatives as such, ground them in what Jon could know then, and do not use novel-only information, interviews, fan theories, later events, or modern criminal law. Preserve the moral/political question.

## Architectures and providers

- Strategy A uses exactly one provider and model ID for all seven agents. Default: OpenAI `gpt-4o-mini`.
- Strategy B requires all seven agent assignments and rejects duplicate model IDs, even across providers.
- Paired runs default to five repetitions, randomize A/B execution order per pair, and save a shared pair ID.
- Provider adapters support OpenAI, Anthropic, Gemini, and OpenAI-compatible chat completions.

Set `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `COMPATIBLE_API_KEY`, and, for compatible APIs, `COMPATIBLE_BASE_URL`. Configure actual model IDs supported by your account. Model discovery is not currently automatic; the UI accepts explicit model IDs.

Example allocation shape (replace with seven distinct model IDs):

```json
{"jon":{"provider":"openai","model":"model-a"},"tyrion":{"provider":"anthropic","model":"model-b"},"dany":{"provider":"gemini","model":"model-c"},"greyworm":{"provider":"openai","model":"model-d"},"kant":{"provider":"anthropic","model":"model-e"},"mill":{"provider":"gemini","model":"model-f"},"arendt":{"provider":"openai","model":"model-g"}}
```

## Reproducibility and evaluation

Each individual call persists exact system/user prompts, temperature, start/end timestamps, duration, allocation, provider usage if returned, response, and error details. Blind review creates shuffled anonymous cards; the payload omits model, provider, strategy, and experiment ID. Reviewers can save drafts; finalization requires all six scores and locks that reviewer's record. Mapping is unavailable until every output has at least one finalized evaluation.

The six fixed 1–10 dimensions are evidence grounding, reasoning quality, philosophical alignment, counterargument handling, fairness, and internal consistency. The UI supports blind scoring, but statistical summaries and paired significance tests are not yet implemented. Tokens/costs are shown only when actual data is available; no unavailable metrics are invented. The heterogeneous condition measures the selected lineup as a whole and cannot isolate model diversity from provider and model capability differences. Five pairs are a small sample and repeated calls are not independent human samples.

## API routes

- `GET /api/agents`, `/api/status`, `/api/experiments`
- `POST /api/run` for a single strategy
- `POST /api/run-paired` for paired A/B experiments
- `GET /api/export/{id}.json` and `.csv`
- `GET /api/report/{id}`
- `POST /api/evaluations/{experiment_id}/blind`
- `POST /api/evaluations/{evaluation_id}/score`
- `GET /api/evaluations/{experiment_id}/mapping` after blind scoring is finalized

Run structural tests with `python -m pytest -q`. Never commit `.env`, runtime databases, model output secrets, or credentials.
