# Project overview

## Purpose

THE TRIBUNAL is a local research application for comparing homogeneous and heterogeneous model configurations on one fictional moral and political judgment task, case TRB-JS-001. It is an experiment platform, not a legal advice tool.

## Application components

- `main.py`: FastAPI API, provider calls, experiment orchestration, persistence, exports, and report endpoint.
- `index.html`: browser dashboard served by FastAPI.
- `case_asset.txt`: extracted case pack text used to construct the authoritative case context.
- `The Tribunal_ the Jon Snow case asset pack.docx`: original supplied case asset.
- `test_app.py`: basic checks for agent count, case restrictions, information flow, and homogeneous model assignment.
- `tribunal.sqlite3`: local runtime database; ignored by Git.

## Agent workflow

Four advocates are invoked concurrently with independent prompts. On success, their submissions are collected and supplied to three separately executed judge calls. No judge output is added to another judge's prompt. Partial results are saved when calls fail.

## Experimental interpretation

Runtime and provider usage fields are measured when available. Costs and human quality scores are not fabricated. Compare strategies only under documented, comparable settings and report limitations alongside findings.

## Current limitations

- Provider/model availability and pricing depend on the user's account and change over time.
- Quality dimensions require human rubric scoring; the app does not implement an independent evaluator.
- The current rubric aggregation, agreement statistics, and full visual chart suite described in the original project prompt are not implemented yet.
- The DOCX case material is extracted into a text file for prompts; extracted tables are represented through their text order rather than a designed document layout.
- Automated tests cover basic structural invariants, not end-to-end provider calls.
