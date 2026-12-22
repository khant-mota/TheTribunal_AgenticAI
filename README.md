# THE TRIBUNAL

A locally runnable, seven-agent experiment on the moral and political justification for Jon Snow's killing of Daenerys. The DOCX asset pack is authoritative for case facts, evidence restrictions, agent profiles, and answer formats. The three fictional judge profiles apply ideas from their named thinkers; they do not claim to speak for them. This is not a criminal law exercise.

## Run

Python 3.10+ is required. Install dependencies and start the API/dashboard:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add provider credentials to your process environment (do not commit keys)
uvicorn main:app --reload
```

Open http://127.0.0.1:8000. SQLite data is stored in `tribunal.sqlite3` and persists between restarts. The application reads provider keys from process environment variables. It does not automatically load `.env`; set variables in your shell or use a dotenv launcher. API keys remain server-side.

## Seven agents and information flow

The four advocates receive the same charge sheet plus their own profile, in independent calls. After they finish, each judge receives the charge sheet and all four advocate submissions. Judge calls are independent and no judge output is included in another judge's context. All outputs, prompts' source context, model assignments, usage when returned, timing, and provider errors are persisted. The case source is retained in `case_asset.txt` and the original DOCX.

## Strategies and providers

Strategy A assigns one provider/model to all seven agents (default `openai/gpt-4o-mini`). Strategy B accepts a per-agent allocation JSON in Simulation. Providers: OpenAI, Anthropic, Gemini, and compatible OpenAI chat-completions endpoints. Environment variables: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `COMPATIBLE_API_KEY`, and `COMPATIBLE_BASE_URL`.

Example heterogeneous allocation:

```json
{"jon":{"provider":"openai","model":"gpt-4o-mini"},"tyrion":{"provider":"anthropic","model":"claude-3-5-haiku-latest"},"kant":{"provider":"gemini","model":"gemini-2.0-flash"}}
```

For fair comparisons, explicitly provide allocations for every agent and keep temperature/repetitions the same. Provider model names and pricing change; configure models supported by your account. Runs preserve partial results if some calls fail.

## Evaluation and exports

The dashboard reports measured call completion, latency, orchestration wall time, and provider usage fields when supplied. It does not fabricate token counts, costs, or quality scores. Human rubric evaluation (1–10 across argument quality, grounding, philosophy, diversity, consistency, counterargument handling, fairness, and verdict support) remains necessary. Repeated calls are not independent human samples, and three judges are too few for strong agreement claims. JSON and CSV exports are available per experiment. The report will not claim one strategy is superior from a single run.

## API

- `GET /api/agents`, `/api/status`, `/api/experiments`
- `POST /api/run` with `strategy`, `repetitions`, `temperature`, optional `models`
- `GET /api/export/{id}.json` or `.csv`
- `GET /api/report/{id}`

## Evidence constraints

Only the agreed facts and HBO events through Season 8, Episode 6 may support arguments. Predictions and alternatives must be labeled and grounded in what Jon could know then. Novels, interviews, fan theories, later events, and modern criminal law are excluded. Each advocate must provide a position, three fact-backed points, strongest counterpoint and response, doubt, and a closing no longer than 120 words. Each judge must provide one allowed verdict, principle, two fact-based reasons, objection and response, and doubt.
