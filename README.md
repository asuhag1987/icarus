# Icarus

Icarus builds a growth team to get a product in front of new people and give them a reason to try it. In prelaunch mode it must show the exact material, a specific opportunity to place it and how someone gets to the product. A plan or an internal report alone cannot pass. No action is authorized by a rehearsal.

## Run locally

Use Python 3.10+ on Linux or macOS. The offline drill uses a fictional team, blocks one operation and tests a replacement against the same budget. It writes Drill.html under `runs/teams/`. No accounts, packages or model keys are required.

```sh
python3 crew.py drill
```

For development, run `python3 check.py start --show`, reread decisions with `python3 check.py review --show` at each checkpoint and run `python3 check.py finish --show` at handoff. The check rejects changed instructions and runs tests and the offline drill. Only use `--show` in a private terminal. For a private prelaunch brief, finish also verifies the current team’s reviewed invitation against the exported work. Public checks use fictional jobs.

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
python3 crew.py live --model "$MODEL" --count 2 --cash 0 --minutes 120 --allow-calls 30
```

The example sets a hard ceiling for one run. In prelaunch mode allow up to 29 calls for one job or 9 + 22 per job for two to five, including one possible replan. A smaller allowance can stop early. For operating runs the ceiling is 43. Each request caps output at 3,000 tokens. Provider calls have no automatic retries. Check the private usage log after interruptions.

## What a prelaunch team must deliver

1. An independent reviewer checks the proposed assignments and audition tasks against the brief. At least one funded job must reach people who have not already arrived.
2. Each worker investigates how practitioners do the job. Public search receives a topic and, when applicable, a medium from a fixed vocabulary. Only private synthesis sees the assignment and relevant learnings. The worker compares sources, explains limitations and writes a procedure for testing. An article, original experiment, practitioner guide, timestamped transcript or source file can contribute. No repository is required.
3. A method needs at least two credible sources. Otherwise the system abstains. Each derived method competes against the generalist and the proposed specialist on the same unseen assignments. A fresh judge receives anonymous answers. A method needs a five-point advantage over a qualified generalist. These grades measure work samples. They cannot prove market demand.
4. A separate reviewer inspects the actual material and source-supported route to reach someone. It must quote what that person would see or hear and locate the direct path to try, access conditions and fallback. A failed plan or deliverable can trigger one replan. A second failure closes the run on hold. No billing or customer data is required.

Open Team.html and the J files for the work. Run `python3 crew.py qualify` to reopen the acquisition comparison. Check the source links, locators, constraints and limitations in the worker details. The host must read the source. Automated mode verifies URLs against research results. These checks cannot certify expertise or prove the truth of a claim. Media scripts are text unless a producer separately renders them. Any simulated URL, voice or account must be replaced or cleared before launch.

## Rehearse the selected team

After a prelaunch run completes, use `python3 crew.py drill --current`. This runs a deterministic stress test. It denies the first eligible operation and simulates placement receipts for the others. Use `--scenario FILE` on the first invocation to substitute your own synthetic responses.

The file is a JSON object keyed by each reviewed job ID, including standby jobs. Each value has `status` (accepted, blocked or unknown) and `actual` (cash and whole minutes). Accepted jobs can also supply a synthetic `cohort` with `rows`, `as_of` and `horizon_days` using the subscription format below. Scenario IDs and receipts are local. There is no platform connection.

Workers rehearse individually before execution resources are reserved. Blocked operations release unused capacity. Unknown outcomes freeze the full reservation. Previously waiting jobs run only when both limits permit. A normalized duplicate action with the same access request is rejected. One closed run has one scenario. Running it again reopens the saved result.

The next prelaunch plan for the identical brief receives compact trial weaknesses and operational decisions. Identical blocked operations move behind alternatives for the next exercise. Fictional subscriber counts never enter live planning. Editing the mandate invalidates pending work. Start a new team after a change.

## Optional specialist analytics tests

This separate lab applies only to an explicitly requested analytics task. It is outside the default acquisition workflow. Use a completed prelaunch team with a relevant specialist gap.

```sh
python3 crew.py qualify --analytics
python3 crew.py qualify --analytics --answers /path/to/answers/*.json
```

The first command emits independent requests. Use the same host protocol as preparation. Submit each full batch until the command prints Qualification.html. Give a worker only its own JSON. Use the same ticket for receipt recovery. Keep the answer key, other trials, and service files private. Reopening a completed run costs no calls.

1. Diagnose the capability and minimum access from the assignment and audition. The current test service covers ordered funnels, original campaign attribution and paid retention. Hold unrelated tasks for a suitable test.
2. Only the public topic labels and consulted public repository paths enter method searches. Look for primary references, then inspect three to five distinct GitHub owners and procedures. Check each file, repository stars, maintenance, license, issue or PR comments, and practitioner reports including Reddit and X. Mark missing evidence unknown. Host limits are five web operations for references, ten for the shortlist and eight per file review. Report consulted URLs exactly. A host attests retrieval. The API checks URLs against tool results. Neither proves that every summary is accurate.
3. Compare every file. If two credible methods remain, write original individual procedures and a combined one. Never install or execute the retrieved material. Test them against a generalist. Each receives the same five synthetic cases through a private SQLite service. The evaluator checks actual writes, counts, decisions, denied access, lost receipts and unresolved writes before revealing method IDs. A deliberately weak control must fail. All five cases must pass. Ties favor the generalist, then a single file in shortlist order, then the combination.
4. A matching prelaunch plan gets the most recent test findings. Only a winning procedure from revision-specific files can compete again for the same role and deliverable with an unchanged brief and catalog. It still faces a fresh audition. No automatic installation, live promotion or claim of business results follows.

For an unattended analytics test, choose this option **instead of starting the host exchange**. It uses the same provider prerequisites and separate billing as unattended preparation.

```sh
python3 crew.py qualify --analytics --model "$MODEL" --allow-calls 34
```

Budget up to 17 model requests per role being tested, up to 85 for five roles. The example covers two. Web tools may incur separate charges. The limit and model stay fixed across restarts. A low limit can leave work incomplete. Inspect the private qualification meter before resuming. Already attempted requests without a valid saved reply are never automatically sent again. Correct the cause and use a fresh rehearsal for a new test.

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
