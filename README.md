# THE TRIBUNAL

An academic, locally runnable seven-agent experiment on the moral and political justification for Jon Snow's killing of Daenerys. This is not a criminal law exercise. The supplied DOCX is authoritative; `case_asset.txt` is the extracted source used by prompts. The judge profiles apply philosophical ideas and do not claim to speak for Kant, Mill, or Arendt.

## Run locally

Python 3.10+:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set provider API keys in .env. It is ignored by Git.
uvicorn main:app --reload
```

Open http://127.0.0.1:8000. SQLite persists in ignored `tribunal.sqlite3`. `.env` is loaded server-side.

## Agent isolation and evidence

Four advocates receive the same case record and their own profile in independent calls. After they finish, each of the three judges receives the charge sheet and all four advocate arguments. Judge outputs never enter another judge's context. Partial output is retained after provider errors.

Use only agreed facts and HBO series events through Season 8, Episode 6. Predictions and alternatives must be labeled and grounded in facts Jon could know at the time. Novels, interviews, fan theories, later events, and modern criminal law are excluded. The moral/political question stays distinct from real-world criminal liability.

Prompts now include fact IDs F01–F09. `/api/evidence/{id}` lists the markers used by each response. It does not prove that an agent's surrounding claim is supported by the cited fact; human review is still required.

## Experiment design

- Strategy A uses one provider and exact model ID for every agent.
- Strategy B requires seven agent allocations and rejects any repeated model ID, even across providers.
- In Agent Configuration, Approach A has one provider/model dropdown pair; Approach B has a provider/model dropdown pair on each of the seven agent rows. Load provider catalogs first to populate the model dropdowns. The Simulation page shows current assignments and runs a strategy or paired comparison.
- Paired experiments default to five repetitions and randomize strategy order in each pair. Both model conditions are validated before billable calls.
- Each call stores exact prompts, generation temperature, timestamps, duration, model assignment, usage when provided, response, status, and error.
- Calls are saved incrementally. `GET /api/experiments/{experiment_id}/executions` exposes already completed agent records while the experiment runs.
- Provider APIs support OpenRouter, OpenAI, Anthropic, Gemini, and OpenAI-compatible chat completions. Provider model catalogs can be queried from Agent Configuration; catalog visibility depends on account permissions.

Set `OPENROUTER_API_KEY` to use OpenRouter, or set `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `COMPATIBLE_API_KEY`, and for compatible APIs `COMPATIBLE_BASE_URL`. OpenRouter model IDs are loaded from its authenticated model catalog and sent to its OpenAI-compatible chat completions endpoint. Use IDs visible to your account. Never put keys into source or commit `.env`.

For reviewer isolation, configure distinct non-empty `TRIBUNAL_ADMIN_TOKEN` and `TRIBUNAL_REVIEW_TOKEN` values in the server `.env`. The main app prompts for the admin token; reviewers receive only a `/review/{deck_id}` URL and enter the reviewer token. Reviewer-scoped routes expose anonymous cards and scores, while experiment/model/export/mapping APIs require the admin token. If tokens are unset, the local app is unauthenticated for development and must not be presented as securely blinded to untrusted reviewers.

Create long random values and share the reviewer token separately from the deck URL. The reviewer page is `review.html`, served at `/review/{deck_id}`; it does not load experiment history or model assignments.

Example heterogeneous allocation shape (replace with seven actual distinct model IDs):

```json
{"jon":{"provider":"openai","model":"model-a"},"tyrion":{"provider":"anthropic","model":"model-b"},"dany":{"provider":"gemini","model":"model-c"},"greyworm":{"provider":"openai","model":"model-d"},"kant":{"provider":"anthropic","model":"model-e"},"mill":{"provider":"gemini","model":"model-f"},"arendt":{"provider":"openai","model":"model-g"}}
```

## Human evaluation and analysis

Blind review uses six fixed 1–10 dimensions: evidence grounding, reasoning quality, philosophical alignment, counterargument handling, fairness, and internal consistency. Cards have randomized anonymous IDs; scoring payloads hide strategy/model/provider. Drafts persist and can be resumed by reviewer ID. Finalization requires all six scores and locks the reviewer's score; mapping and score export wait until every output has at least one finalized score.

The analysis endpoint aggregates multiple reviewers within each output, then agent scores within each repetition; repeated pairs are the inferential units. It reports mean, median, standard deviation, min/max, paired differences, t-based 95% confidence intervals, paired t-test p-values, and Cohen's dz. Five repetitions are a small sample, assumptions may be weak, and statistical significance cannot establish general superiority. Results compare the selected lineup as a whole and cannot isolate heterogeneity from model/provider capability. Token counts and costs are never invented.

## API routes

- `GET /api/agents`, `/api/status`, `/api/experiments`
- `GET /api/experiments/{experiment_id}/executions` for incrementally persisted calls
- `POST /api/run` (single strategy); `POST /api/run-paired` (paired A/B)
- `POST /api/jobs` and `GET /api/jobs/{job_id}` for polled live progress; interrupted jobs remain recorded after restart
- `GET /api/providers/{provider}/models`; `GET /api/providers/{provider}/validate/{model}`
- `GET /api/evidence/{experiment_id}`
- `GET /api/analysis/{experiment_id}` (requires paired, finalized blind evaluations)
- `GET /api/export/{experiment_id}.json` and `.csv`
- `GET /api/dossier/{experiment_id}/{agent_id}.json` for a complete agent dossier
- `GET /api/replay/{experiment_id}` and `/replay/{experiment_id}` for stored replay; replay never regenerates outputs
- `GET /api/report/{experiment_id}` and `.html` (printable browser PDF)
- `POST /api/evaluations/{experiment_id}/blind`
- `GET /api/evaluations/{experiment_id}/blind?reviewer=...`
- `POST /api/evaluations/{evaluation_id}/score`
- `GET /api/review-decks/{deck_id}` and `POST /api/review-decks/{deck_id}/score` for reviewer-scoped access
- `GET /api/evaluations/{experiment_id}/mapping` and `/export.csv` after finalization

Run tests with `python -m pytest -q`. Live experiments need configured provider credentials.

## Publish a live app

The repository can be deployed as a Docker web service. The app listens on `0.0.0.0` and uses the host's `PORT` value. Its health check is `GET /healthz`.

### Render deployment

1. Push this repository to GitHub and sign in to Render.
2. Create **New + → Web Service**, connect `khant-mota/TheTribunal_AgenticAI`, and choose **Docker**.
3. Set the health check path to `/healthz`.
4. Add a persistent disk mounted at `/var/data`. Set `TRIBUNAL_DB_PATH` to `/var/data/tribunal.sqlite3` if you change the image default. SQLite experiment history is lost on restart/redeploy without persistent storage. Render documents persistent disks for paid services; check the current plan and price before creating one.
5. Add these environment variables in Render's service settings: `OPENROUTER_API_KEY`, `TRIBUNAL_ADMIN_TOKEN`, and `TRIBUNAL_REVIEW_TOKEN`. Use separate long random values for the two tokens. Add any other provider keys only if those providers will be used. Keep all values in the host's secret settings; never put them in GitHub or the browser.
6. Deploy. Render will show the public `onrender.com` URL after the service is live. Open that URL and enter the admin token when prompted. Share the reviewer token separately from any reviewer deck link.

The GitHub repository URL and the deployed app URL are different links. Use the repository URL for source code and the `onrender.com` URL for the running application. A public app is reachable from the internet, so configure both access tokens before sharing it. Provider calls can incur charges according to your model provider's pricing.

### Run the container elsewhere

Build and run with a persistent host directory mounted at `/var/data`:

```sh
docker build -t the-tribunal .
docker run --rm -p 8000:8000 \
  -v tribunal-data:/var/data \
  -e OPENROUTER_API_KEY \
  -e TRIBUNAL_ADMIN_TOKEN \
  -e TRIBUNAL_REVIEW_TOKEN \
  the-tribunal
```

Set the secret values in the hosting platform's environment settings before starting the container. The named Docker volume keeps SQLite data between container replacements.
