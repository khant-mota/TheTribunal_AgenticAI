# Repository agent guidance

These instructions apply to work in this repository.

## Project purpose and source of truth

- THE TRIBUNAL is an academic experiment about moral and political justification in fictional case TRB-JS-001. It does not decide criminal liability or provide legal advice.
- Treat `The Tribunal_ the Jon Snow case asset pack.docx` as the authoritative case source. `case_asset.txt` is its extracted text used by the application.
- Preserve the asset pack's seven roles: Jon Snow, Tyrion Lannister, Daenerys Targaryen, Grey Worm, and three independent judge profiles based on Kant, Mill, and Arendt. Judges apply profile ideas; they must not claim to speak for those thinkers.
- Do not add fictional facts or change assigned positions. Use only agreed facts and HBO series events through Season 8, Episode 6. Exclude novel-only material, interviews, fan theories, later events, and modern criminal law.
- Clearly label predictions and counterfactual alternatives. Ground predictions in facts available to Jon at the time. Keep moral/political justification distinct from real-world legal standards.

## Agent execution and information boundaries

- Advocates receive the same case record and only their own profile; do not provide other advocate submissions before each has completed its independent call.
- Judges run after advocates. Each judge may receive all four advocate submissions, but must never receive another judge's prompt, reasoning, verdict, or intermediate output.
- Preserve all three individual judicial decisions. A majority may be an analytical observation but must not replace the separate judgments.
- Do not introduce an eighth Tribunal agent. Optional evaluation utilities must remain clearly separate from the seven case agents.
- Keep outputs reproducible: record model allocation, settings, prompt/context, response, timing, usage if available, and errors without exposing credentials.

## Engineering and security

- Keep provider credentials in server-side environment variables. Never commit `.env`, API keys, tokens, or secret-bearing logs. `.env.example` should contain names only, with blank values.
- Keep provider-specific request/response handling behind the common model-call boundary in `main.py` (or a future `providers/` module). Do not assume providers share API formats.
- Preserve partial results on failed calls. Do not report unavailable token counts, costs, or quality scores as measured facts.
- Persist experiment records in SQLite. Avoid committing local runtime databases, exports, virtual environments, or caches.
- Validate model/provider input and avoid returning secret values from API endpoints or error messages.

## Quality checks and documentation

- When changing orchestration, run `python -m pytest -q` and add tests for information isolation, evidence boundaries, and failure handling as appropriate.
- For UI or API changes, check that the app imports and that the affected route/page still works.
- Document setup, configuration, workflow, measured metrics, limitations, and any change to the evidence rules in `README.md` or the relevant project document.
- Do not claim the research hypothesis is supported until comparable repeated experiments and transparent evaluation results exist.
