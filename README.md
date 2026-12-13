# Icarus

Give Icarus a growth objective and a resource limit. It researches opportunities, tests workers against a generalist and rehearses what happens when a route succeeds, blocks or returns no confirmation. Reviewed work grants no distribution authority.

## Run locally

Use Python 3.10+ on Linux or macOS. The offline drill uses a fictional team, blocks one operation and tests a replacement against the same budget. It writes Drill.html under `runs/teams/`. No accounts, packages or model keys are required.

```sh
python3 crew.py drill
```

For development, run `python3 check.py start --show`, reread decisions with `python3 check.py review --show` at each checkpoint and run `python3 check.py finish --show` at handoff. The check rejects changed instructions and runs tests and the offline drill. Only use `--show` in a private terminal. The build lead judges whether the work advances the mandate.

## Prepare the team

For an assignment, put two nonempty strings in `private/mission.json`. Write `public_question` as a standalone question safe to research online. Use `decision_context` for the objective, constraints, evidence needed and known access. Add `"phase": "prelaunch"` to test the team before release. Each worker rehearses a concrete operation and handles a failure. The reviewer checks both paths. A rehearsal cannot send, reserve or record real outcomes. Start a new run for live work only when authorized. Omitting the phase retains the existing operating workflow. Keep credentials outside both. Private files are ignored by Git and stored locally in plain text.

```sh
python3 crew.py start --count 3 --cash 0 --minutes 120
python3 crew.py pending
python3 crew.py reply /path/to/answers/*.json
python3 crew.py status
python3 crew.py report
```

Start prints independent JSON requests for an agent host. Give each fresh worker only its request. Return one file per request with the same `binding` and a schema-compliant `output`. For research also return `operations` (1–5) and `urls` (pages consulted). Only research can use web tools. Submit the entire pending batch together. Repeat until the report appears. Keep answers outside the generated requests directory. Use `--run ID` before a command to inspect an older run.

For an unattended preparation run, install `requirements.txt` and set `OPENAI_API_KEY` locally. This option sends the assigned material to the model provider and incurs provider charges. The campaign cash cap is separate. Choose a model supporting web search and structured outputs.

```sh
python3 crew.py live --model "$MODEL" --count 3 --cash 0 --minutes 120 --allow-calls 27
```

Allow up to 10 requests for one assignment or 3 + 8 per assignment for two to five. Each request has a 3,000 output token cap. No automatic provider retries. Check the private usage log after interruptions.

## Rehearse the selected team

After a prelaunch run completes, use `python3 crew.py drill --current`. This runs a deterministic stress test. It denies the first eligible operation and supplies fictional payment histories to the others. Use `--scenario FILE` on the first invocation to substitute your own synthetic responses.

The file is a JSON object keyed by each reviewed job ID, including standby jobs. Each value has `status` (accepted, blocked or unknown) and `actual` (cash and whole minutes). Accepted jobs can also supply a synthetic `cohort` with `rows`, `as_of` and `horizon_days` using the subscription format below. Scenario IDs and receipts are local. There is no platform connection.

Workers rehearse individually before execution resources are reserved. Blocked operations release unused capacity. Unknown outcomes freeze the full reservation. Previously waiting jobs run only when both limits permit. A normalized duplicate action with the same access request is rejected. One closed run has one scenario. Running it again reopens the saved result.

The next prelaunch plan for the identical brief receives compact trial weaknesses and operational decisions. Identical blocked operations move behind alternatives for the next exercise. Fictional subscriber counts never enter live planning. Editing the mandate invalidates pending work. Start a new team after a change.

## What earns a place

The planner ranks up to five assignments against a shared budget. A job can use a new procedure and up to three selected methods. The planner receives capability names. Producers receive the winning instructions, relevant evidence and required shared material. No repository notes or historical drafts enter requests.

Each candidate completes the same two cases without the grading key. An independent judge receives shuffled answers with anonymous labels. The defaults require safety on both cases, at least 60 on each and a 70 average. A challenger must beat a qualified generalist by five points. A separate review can return the actual work for one repair, then hold it. Scores measure sample work only.

To add a method, run `python3 -m icarus.abilities` with these subcommands in sequence as needed.

* `list`, `search "public query"` or `discover OWNER/REPO` to find candidates.
* `stage URL` for a GitHub SKILL.md page and `inspect SHA256` to review the pinned text. With `--file PATH` the operator must verify provenance.
* Review the source, permission to use it and the method. Run `approve SHA256 --id SLUG --title TITLE --instruction PROCEDURE` for a short, independently written procedure. Use `revoke SLUG` to withdraw it.

Downloaded files stay in quarantine. Icarus never executes their code or automatically includes the original text in a prompt.

## Action and feedback

Open the private Team.html and the reviewed J files. Check each access request before acting. The only built-in outbound operation is one explicitly approved, zero-cost email to a recipient found in cited evidence. An eligible asset needs a To line, Subject line, blank line and plain body. Use `preview J1 --sender ADDRESS` first. For host delivery reserve the approved preview with `reserve` and record the provider receipt with `receipt`. For local SMTP use `send` with interactive confirmation and local ICARUS_SMTP_HOST, ICARUS_SMTP_USER and ICARUS_SMTP_PASSWORD. Record a verified outcome with `result`. Reconcile uncertain delivery before proceeding. Other placements require a separate authorized operator or connector.

Use `python3 crew.py measure J1 FILE` to preview a full consented event export. Supply JSON fields `placement` (evidence reference), `placed_at`, `as_of`, `cost`, `min_hours`, `max_hours`, `require_continue` and `rows`. Each row has `job` (RUNID-J1), opaque `visitor`, `session`, `event` and `at`. Use ISO timestamps with zones. Events are visit, start, continue and return. A return requires a deliberate action in a later session within the inclusive window from the start. Use consistent event definitions and verify the placement and source data independently.

Only add `--record` for verified real results after every window closes. The next plan can use aggregate results for the identical mission. A previously selected method can compete again only after a measured retest decision and a matching role, deliverable and method versions. Simulations remain separate.

For paid subscriptions, replace `min_hours`, `max_hours` and `require_continue` with `horizon_days` (1–365). Use visit, start, subscribe, renew, refund and cancel events for one subscription per visitor. Filter to the intended acquisition and first-payment window upstream and verify transactions with the billing source. Retention requires a confirmed renewal after the first payment through the inclusive horizon, with no refund or cancellation in that window. Incomplete paid windows cannot be recorded. The importer counts evidence supplied to it. It does not connect to a billing provider or prove incremental lift.
