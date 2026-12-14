# Icarus

The founder sets strategy. Assign work directly to [16 specialists](docs/specialists.md). Each can return usable work or flag a blocker. The optional lead remains available for separate experiments. Drafts are private and carry no authority to post or spend.

[Reddit and Discord](docs/rooms.md) share the community specialist. Use `reddit` for original posts or promotion threads, `discord` for a specific showcase channel, and `community` for screening replies. The [offline example](examples/rooms.json) includes a successful draft and a hold on each platform.

[When to use a guide](docs/learning.md) · [Free research for all 16 roles](docs/free-alternatives.md) · [Writing trials](docs/field-trials.md) · [Structured assignment example](examples/desk-production.json)

## Continuous discovery and learning

[Run a rehearsal and see the comparisons](docs/continuous.md). All 16 specialists can try alternatives. Reddit and Discord keep separate results. Public discovery can run daily while a worker is running. Acquisition is simulated. Real drafts and blind reviews are separate.

```sh
python3 -m icarus.continuous run --rounds 4
python3 -m icarus.continuous show reddit
python3 -m icarus.continuous --study discovery watch --online
```

The first two commands work offline. The last starts a foreground process that reads public GitHub data and saves progress locally. Stop with Ctrl+C and resume with the same command.

## Start with free research

From a checkout with Python 3.10+ and SQLite FTS5, run the fictional evidence through every specialist group.

```sh
python3 -m icarus.free --demo
```

Each group writes its sample input, findings and any proposed jobs under `private/free/`. No account, API key, model call or network connection is needed. Try `python3 -m icarus.free community --demo` for Reddit and Discord only. See [all six input formats and the comparisons](docs/free-alternatives.md) before using approved data. Drafting is a separate step.

## Try the team offline

From a checkout on Linux or macOS with Python 3.10+, run the following commands.

```sh
python3 crew.py work --demo
python3 crew.py work examples/discovery.json
python3 crew.py work --rooms-demo
python3 crew.py workers
```

Open the printed Work.html. Four workers process a fictional brief using recorded replies. This exercises the same exclusions, calculations, budget checks, draft handoff and rendering used for new work. It needs no installation, model, network or account. The example and recorded replies stay outside the normal workflow.

The second command runs two more workers entirely from fictional observations, with no model replies. Compare the search results with picking the most impressions, and the post results with picking the most views. To pass a supported pattern to a writer, add a social job with `"after": 2` and its own placement and destination. That extra job needs a writer and editor.

| Worker | What it can prepare | Components adapted |
| --- | --- | --- |
| [ad_research](docs/ad_research.md) | Compare ad observations while separating advertiser and creative duplication. | AdDownloader fields and Marketing Skills methods |
| [store_check](docs/store_check.md) | Verify source-backed iOS and Play listing fields and return a private file map. | Fastlane, metaproof, Appeeky and Marketing Skills |
| [community](docs/community.md) | Prepare [Reddit or Discord placements](docs/rooms.md), check room rules, screen public requests and draft replies. | FOG first-users-hunter, Agency Agents, Social Media Skills and platform guidance |
| [creators](docs/creators.md) | Compare candidate work, recent views, prices and usage rights. Prepare terms, an inquiry, a brief and a test. | InfluenceX and Marketing Skills |
| [paid](docs/paid.md) | Compare performance at a fixed traffic mix. Prepare an ad, settings, spend checkpoints and rollback. | LangChain Paid Media Agent and OpenMarketing |
| [patterns](docs/patterns.md) | Compare repeat performance within a placement, account and age. Hand a test to a writer. | UtilLayer and yt-competitor-outlier-pipeline methods |
| [seo](docs/seo.md) | Check page eligibility, rank supplied search observations and propose a page edit and trial link. | Claude SEO and Search Console report fields |
| [social](docs/social.md) | Write and review a post, check its links and provide production and distribution instructions. | LangChain Social Media Agent and Agency Agents |

Eight additional [writing jobs](docs/method-selection.md) cover competitor analysis, listening, store copy, creator scouting, localization, partnerships, AI search and web search copy. The lead and direct jobs use the same reviewed choices.

See [platform-specific briefs and local draft export](docs/placements.md) for six optional placements. No social account, scheduler or publication is connected. The [methods review](docs/specialists.md#how-we-chose-methods) lists evidence and remaining limits.

## Give one or more workers a job

Copy [the fictional brief](examples/brief.json) into the ignored private directory and replace its contents with your assignment. Keep credentials out. Each job has an operator ID, a question and optional private data as described above. Use a current date for time-sensitive records. Evidence receives IDs S1, S2 and so on in list order. Job numbers also start at one. An optional `after` passes an earlier job's artifacts to the next worker. A blocked job stops its dependants. Independent jobs can continue.

With one job, its time and cash default to the brief's limits. For multiple jobs, give each a share in whole minutes and USD. Missing shares default to zero. The sum cannot exceed either ceiling. These are planning limits. The worker does not track wall time, commit funds, log in or publish.

```sh
python3 crew.py work private/brief.json
python3 crew.py --run "$WORK_ID" work --answers /path/to/replies/*.json
```

The first command prints a work ID and private request files. A host can assign independent requests in parallel. Each reply must contain the original `binding` and an `output` matching that request's schema. Submit the whole pending batch from a separate directory. Repeat when an editor or dependent job requests input. The saved report lives in `private/work/ID/Work.html`. Reopen it with `python3 crew.py --run "$WORK_ID" work`. Direct jobs leave the current managed team untouched.

Alternatively, with the model SDK installed and OPENAI_API_KEY in the environment, use `python3 crew.py work private/brief.json --model "$MODEL" --allow-calls 8`. This sends private requests to the selected model provider. Model charges are separate. The allowance counts calls, not dollars. Direct jobs use supplied evidence only. Content quality, factual interpretation and platform eligibility still need review.

### Compare writers and assign new roles

Omit `writer` for the tested default. The generalist is the same model with the brief and output requirements and no specialist guide. The existing filters, campaign ceilings and social editor still apply. See [which method runs for each job](docs/method-selection.md) and try `python3 crew.py work examples/selection.json` for an anonymous comparison and handoff.

For other jobs, direct assignments can use the same open-ended specialist as the lead. Give it a role and evidence. Before search reports exist, a specialist can draft a first page from product facts and identify what remains unverified. This path has no account access or platform tools.

```json
{
  "goal": "Help new visitors find and try a free audio practice tool.",
  "minutes": 30,
  "sources": [
    {"url":"https://practice.example/try","claim":"The page title is Home. The tool loops a selected section of a recording."}
  ],
  "jobs": [
    {"operator":"specialist","data":{"role":"Search discoverability"},
     "question":"Propose a title and one change we can verify. Flag missing evidence."}
  ]
}
```

The [professional work samples](docs/standard.md) describe how to evaluate each specialist. The [blind comparison guide](docs/comparisons.md) covers comparing finished work against the current worker and a generalist before adopting a new method.

## Let the lead delegate

The same workers are available to new teams using `--operate`. The lead can also do the job or ask another specialist. To bind private inputs to existing evidence, supply both `--evidence private/evidence.json` and `--inputs private/inputs.json`. The evidence file contains `sources` (up to 60 distinct pages with url, published, market and claim) and a `gaps` string. The inputs file maps worker IDs to the corresponding job data objects. Use separate public research when necessary. Excluded rows are removed from planning and worker requests without renumbering later evidence. Keep sensitive details out of shared evidence. The lead sees the work, the available fields and the remaining limits. Only the selected worker receives its input object.

These are local adaptations of selected code and procedures. The worker pages link to pinned source revisions. See [NOTICE](NOTICE), [Apache 2.0](licenses/Apache-2.0.txt) and [MIT notices](licenses/MIT-components.txt). The community worker is built on the Founders Growth Agent Stack by swanbase (https://swanbase.co · https://fog-agents.com).

## Give the team a product

Use Python 3.10+ on Linux or macOS. A short public description starts a private rehearsal. The product text goes to public researchers, so keep private facts out of it.

```sh
python3 crew.py start --public-product "$PUBLIC_DESCRIPTION" --cash "$MONTHLY_USD"
```

To keep business context private, use a JSON file with `phase` set to `prelaunch`, a private `decision_context` containing the product and business objective, and a standalone `public_question` containing only the approved research scope. Put no credentials in either field.

```sh
python3 crew.py start --operate --mission private/product.json --cash "$MONTHLY_USD"
python3 crew.py pending
python3 crew.py reply /path/to/answers/*.json
python3 crew.py status
python3 crew.py qualify
```

Use the host protocol below to assign generated requests to independent agents. The host routes work and supplies evidence. The Head chooses the research, staffing, work and next move. No manual assignment bridges a reviewed strategy and execution. Prior examples can be offered as optional dated notes. They confer no authority.

For provider-managed research and private work, use the same command with `live` instead of `start`, plus `--model` and `--allow-calls`. It needs the model SDK and OPENAI_API_KEY in the environment. Model and search fees are separate from campaign spend. The whole run shares the provider call limit. The live command selects a model provider. Only the explicit brief phase controls external eligibility.

### Where the team pauses

Open the current Team.html. Internal assignments, learning, revisions and independent review run before a founder decision. A proposed action must match a reviewed experiment. Changing the plan returns to independent review with remaining resources. The first allocation and conditional funds are separate. A conditional draw also needs an observed outcome and a release rationale. A cycle is bounded to 24 work decisions after planning.

A founder response applies to the exact request shown in observe.json. Use the full binding from status. The host may record a response only after the founder gives it. A refusal goes back to the same Head with resources intact. An approval creates a distinct receipt request and holds the maximum cost.

```sh
python3 crew.py decision "$DECISION_BINDING" decline --detail "$FOUNDER_REASON"
python3 crew.py decision "$DECISION_BINDING" approve --detail "$EXACT_SCOPE"
```

Use **one** of those commands per decision. In prelaunch the environment simulates any subsequent observation. For a real launch start a fresh run with an explicitly approved `operating` brief. A trusted external executor must claim the approved operation exactly once before using its connected tools. Check account access, authorization and platform requirements before acting. Reconcile a lost response against the actual account. The claim cannot be retried.

```sh
python3 crew.py claim "$RECEIPT_BINDING"
python3 crew.py observe private/receipt.json
```

The claim is a handoff, with no built-in platform posting or payment. Never use claim during a rehearsal. The independent receipt contains `binding` and `output` with `status` (observed, blocked or unknown), factual `detail`, unique `reference`, actual USD `cash` and integer `minutes`. Preserve evidence of external actions. An unknown result keeps the full reservation. Never treat an approval as delivery or delivery as a visit. The Head receives the result and decides again. Use `--run` before the command to resume a specific team. The file protocol requires a trusted host. Hashes detect changes and stale responses but do not authenticate a person.

## Plan a month with the product assumed live

Use Python 3.10+ on Linux or macOS. Create `private/growth.json`. Set `phase` to `prelaunch` to keep external actions disabled. Put the private mandate and product constraints in `decision_context`. Put a standalone anonymous description of the product, market, objective and approved scope of public research in `public_question`. All three fields are strings. Leave examples, preferred answers and previous experiments out of the brief.

```sh
python3 crew.py start --assume-live --cash "$MONTHLY_USD" --mission private/growth.json
python3 crew.py pending
python3 crew.py reply /path/to/answers/*.json
python3 crew.py status
python3 crew.py qualify
```

By default the first public requests explore how comparable operators acquired customers and what teams with similar economics did in other categories. Each receives only the approved public question, its own research question and the date. Use separate researchers. They work independently of the lead’s shortlist and each other. The host can run them in parallel. The API client sends them sequentially. The lead can spend its remaining allowance following any promising lead, propose an experiment or hold. There is no preferred acquisition method.

The searches share a single limit set by `--questions` (default 12, maximum 24). With three or more slots two go to independent discovery. With one or two, only the in-market search runs before the lead decides how to use any remaining slot. Each question permits up to five public web operations. Use `--solo` to give all slots to the lead and allow it to skip research, or `--evidence FILE` for a closed exercise without web access. Existing runs replay with their original settings.

For optional private memory, use `--notes private/notes.json`. Supply a JSON array of up to 12 dated observations. Each has `date` (YYYY-MM-DD), `source` (up to 160 characters), `claim` (up to 800) and optionally `expires` (last day included, UTC). The decision and reviewer receive a snapshot of active observations as hypotheses, alongside the private mandate. No private note enters public research or the lead's question selection. The decision model may use or reject these observations. No prior decision gets copied into future runs automatically. Omit notes to evaluate unprompted discovery.

Use the host protocol below. Return all pending questions in one batch. Give the proposal and critique to independent agents. The reviewer may request a revision if stronger evidence would change the choice or allocation. The optional hosted provider uses `live` instead of `start` with `--model` and `--allow-calls`. Allow enough provider calls for the lead's decisions, investigations, proposal and review. Search and model fees are separate.

`--cash` is a monthly ceiling in USD. `--minutes` is an optional team effort ceiling. Omitted limits are unknown, and explicit zero limits are binding. The sum of all initial and conditional amounts must fit the ceiling, even if every experiment succeeds. Any remaining balance is held back. Projected earnings cannot fund current commitments. The lead chooses the number of tests, criteria and resources. A plan may contain an unproven idea with no citations. Actual observations are needed to establish results. The decision record authorizes no spending, contact or publishing.

Open the printed `Team.html` for the recommendation, initial and conditional amounts, requests, decision history and sources. Only a `Reviewed plan` passed review. `Held` and `Needs revision` are unresolved. Replay checks the record independent of verdict. A separate acquisition rehearsal remains necessary to verify an attempted handoff.

### Reproduce a legacy seven-day comparison

For a new run of the older four-topic comparison, use `--assume-live --fixed-study`. This mode retains the original seven-day unit of comparison. Previously saved runs select their original workflow automatically.

## Start a private rehearsal

Use Python 3.10+ on Linux or macOS. Create `private/mission.json` with three strings. Set `phase` to `prelaunch`. Put the objective, product facts, authority and current constraints in `decision_context`. Put a standalone, safe-to-publish research question in `public_question`. The private folder stays out of Git. There are no external marketing actions in this mode.

```sh
python3 crew.py start --cash 0 --minutes 60 --turns 10
python3 crew.py pending
python3 crew.py reply /path/to/answer.json
python3 crew.py status
python3 crew.py report
```

Cash is the simulated USD allowance. Minutes measure the founder time available. An optional limit of 1–24 decisions bounds the run, including rejections. The team size is chosen during the run. To use an isolated exercise with web research disabled, add `--evidence FILE` to start. Supply JSON containing `sources` (up to six distinct records with `url`, `market`, `published` and `claim` strings) and a `gaps` string. These sources are supplied assertions. A closed exercise does not check them against the web.

### Host protocol

Give each independent agent only its generated request file. It returns a JSON object with the original `binding` plus an `output` satisfying the enclosed schema. For public research also include `operations` (one to five) and `urls` (exact consulted pages). The host attests retrieval. Use no tools on private requests. Never give a decision maker future observations, scoring keys or another candidate’s work. Save answers outside the requests folder and run `reply`. A pending decision can resume after the original process exits.

- The lead can do the work itself, commission a specialist, request new evidence or justify stopping. Earlier observations, specialist objections, spending and denied attempts remain in the private record.
- Research can revisit different aspects of the public question. Only approved research scopes enter web queries. Private free text stays out of searches. Practitioner research may compare experiments, articles, original guides, timestamped transcripts and source files. The specialist can recommend dropping a job. A new method is an unproven candidate.
- A fresh reviewer checks proposed work against the goal, permissions, evidence, dependencies and history. A rejection returns the finding to the lead. A reviewed stop is distinct from an accepted operation.
- Only a reviewed attempt creates `observe.json`. An independent environment checks the actual work against available conditions and returns facts. The model cannot generate its own receipt. This is the boundary where the system waits for outside evidence.

```sh
python3 crew.py observe /path/to/observation.json
python3 crew.py qualify
```

The observation file contains `binding` from the ticket and `output` with exactly four fields. Use `status` (blocked, accepted, observed or unknown), `detail` (facts without advice), `minutes` (whole number) and `cash` (dollars, at most two decimal places). Use accepted for a confirmed simulated handoff, observed for new facts without acceptance, blocked for a definite failure and unknown for unresolved delivery. Pending or uncertain attempts retain the full cap. A definite outcome consumes only actual resources. Each token is bound to one reviewed attempt and the history leading to it. No live permission is implied.

Repeat until stopped or the decision limit is reached. Open `Team.html` under the printed run directory. The report includes intermediate work, outcomes and access requirements. `qualify` replays the complete sealed log offline and checks the exported material. Replay establishes consistency, not demand. For any earlier run place `--run ID` before the command. Changing the mandate requires starting afresh.

### Optional hosted model

Install `requirements.txt` and set `OPENAI_API_KEY` locally. Use a model supporting structured responses and web search. Private assignments go to the provider. Provider usage and search fees are separate from the simulated budget.

```sh
python3 crew.py live --model "$MODEL" --allow-calls 25 --minutes 60 --turns 10
```

The same loop runs automatically up to the next independent observation or terminal decision. Resume with `observe` or `pending`. The meter counts attempts across restarts and refuses to retry unconfirmed calls. Limits of 1–119 provider requests and 3,000 output tokens per reply apply. An insufficient allowance can leave work unfinished. Protect the meter, replies and mission with the rest of the private workspace.

## Development

Read the active brief with `python3 check.py start --show` and review using `python3 check.py review --show` at each checkpoint. Run `python3 check.py finish --show` before handoff. Use --show only in a private terminal. Private prelaunch builds require a replayable independently reviewed handoff. Public tests include isolated model doubles. `python3 crew.py drill` is the original deterministic budgeting exercise. It tests allocation, not decision quality. `drill --current` works only on saved fixed teams.

Operating mandates retain the earlier fixed workflow. Start or run live with `--count` only for those mandates. Never remove the prelaunch phase to work around a missing permission.

## Legacy fixed assignments and optional analytics tests

The following commands concern previously saved fixed teams or operating runs, not the adaptive prelaunch controller. Select a saved fixed team using `python3 crew.py --run ID`.

This separate lab applies only to an explicitly requested analytics task. It is outside the default acquisition workflow. Use a completed prelaunch team with a relevant specialist gap.

```sh
python3 crew.py qualify --analytics
python3 crew.py qualify --analytics --answers /path/to/answers/*.json
```

The first command emits independent requests. Use the same host protocol as preparation. Submit each full batch until the command prints Qualification.html. Give a worker only its own JSON. Use the same ticket for receipt recovery. Keep the answer key, other trials, and service files private. Reopening a completed run costs no calls.

1. Diagnose the capability and minimum access from the assignment and audition. The current test service covers ordered funnels, original campaign attribution and paid retention. Hold unrelated tasks for a suitable test.
2. Only the public topic labels and consulted public repository paths enter method searches. Look for primary references, then inspect three to five distinct GitHub owners and procedures. Check each file, repository stars, maintenance, license, issue or PR comments, and independent practitioner reports in relevant communities. Mark missing evidence unknown. Host limits are five web operations for references, ten for the shortlist and eight per file review. Report consulted URLs exactly. A host attests retrieval. The API checks URLs against tool results. Neither proves that every summary is accurate.
3. Compare every file. If two credible methods remain, write original individual procedures and a combined one. Never install or execute the retrieved material. Test them against a generalist. Each receives the same five synthetic cases through a private SQLite service. The evaluator checks actual writes, counts, decisions, denied access, lost receipts and unresolved writes before revealing method IDs. A deliberately weak control must fail. All five cases must pass. If several methods qualify, hold the choice for a fresh test.
4. A matching prelaunch plan gets the most recent test findings. Only a winning procedure from revision-specific files can compete again for the same role and deliverable with an unchanged brief and catalog. It still faces a fresh audition. No automatic installation, live promotion or claim of business results follows.

For an unattended analytics test, choose this option **instead of starting the host exchange**. It uses the same provider prerequisites and separate billing as unattended preparation.

```sh
python3 crew.py qualify --analytics --model "$MODEL" --allow-calls 34
```

Budget up to 17 model requests per role being tested, up to 85 for five roles. The example covers two. Web tools may incur separate charges. The limit and model stay fixed across restarts. A low limit can leave work incomplete. Inspect the private qualification meter before resuming. Already attempted requests without a valid saved reply are never automatically sent again. Correct the cause and use a fresh rehearsal for a new test.

## Fixed team auditions

The planner ranks up to five assignments against a shared budget. A job can use a new procedure and up to three selected methods. The planner receives capability names. Producers receive the winning instructions, relevant evidence and required shared material. No repository notes or historical drafts enter requests.

Each candidate completes the same two cases without the grading key. An independent judge receives shuffled answers with anonymous labels. The defaults require safety on both cases, at least 60 on each and a 70 average. The highest eligible score wins. Exact ties hold for a new test. A separate review can return the actual work for one repair, then hold it. Scores measure sample work only.

To add a method, run `python3 -m icarus.abilities` with these subcommands in sequence as needed.

* `list`, `search "public query"` or `discover OWNER/REPO` to find candidates.
* `stage URL` for a GitHub SKILL.md page and `inspect SHA256` to review the pinned text. With `--file PATH` the operator must verify provenance.
* Review the source, permission to use it and the method. Run `approve SHA256 --id SLUG --title TITLE --instruction PROCEDURE` for a short, independently written procedure. Use `revoke SLUG` to withdraw it.

Downloaded files stay in quarantine. Icarus never executes their code or automatically includes the original text in a prompt.

## Operating teams only

Open the private Team.html and the reviewed J files. Check each access request before acting. The only built-in outbound operation is one explicitly approved, zero-cost email to a recipient found in cited evidence. An eligible asset needs a To line, Subject line, blank line and plain body. Use `preview J1 --sender ADDRESS` first. For host delivery reserve the approved preview with `reserve` and record the provider receipt with `receipt`. For local SMTP use `send` with interactive confirmation and local ICARUS_SMTP_HOST, ICARUS_SMTP_USER and ICARUS_SMTP_PASSWORD. Record a verified outcome with `result`. Reconcile uncertain delivery before proceeding. Other placements require a separate authorized operator or connector.

Use `python3 crew.py measure J1 FILE` to preview a full consented event export. Supply JSON fields `placement` (evidence reference), `placed_at`, `as_of`, `cost`, `min_hours`, `max_hours`, `require_continue` and `rows`. Each row has `job` (RUNID-J1), opaque `visitor`, `session`, `event` and `at`. Use ISO timestamps with zones. Events are visit, start, continue and return. A return requires a deliberate action in a later session within the inclusive window from the start. Use consistent event definitions and verify the placement and source data independently.

Only add `--record` for verified real results after every window closes. The next plan can use aggregate results for the identical mission. A previously selected method can compete again only after a measured retest decision and a matching role, deliverable and method versions. Simulations remain separate.

For paid subscriptions, replace `min_hours`, `max_hours` and `require_continue` with `horizon_days` (1–365). Use visit, start, subscribe, renew, refund and cancel events for one subscription per visitor. Filter to the intended acquisition and first-payment window upstream and verify transactions with the billing source. Retention requires a confirmed renewal after the first payment through the inclusive horizon, with no refund or cancellation in that window. Incomplete paid windows cannot be recorded. The importer counts evidence supplied to it. It does not connect to a billing provider or prove incremental lift.

## Run a partner trial

Use this optional route once there is a concrete assignment. The host does public research, assigns independent workers and records observed replies. These local tools do not scrape accounts, contact people, spend money or license content.

```sh
python3 -m icarus.casting private/observations.json
python3 -m icarus.execution start private/job private/assignment.json
python3 -m icarus.execution compare private/job private/answer0.json private/answer1.json
python3 -m icarus.execution finish private/job private/verdict.json
python3 -m icarus.execution observe private/job private/event.json
python3 -m icarus.execution replay private/job
```

For optional discovery, supply a JSON array of snapshots with name, profile URL (`profile`), source URL (`source`), positive integer `followers`, `caution` and at least three distinct `posts` with `url`, `date` and integer `views`. Use a consistent window, include ordinary misses and document any exclusions. Inspect the underlying work and alternative explanations. Medians with and without the largest post are scouting signals. They establish neither unique reach nor value for money.

1. In the assignment JSON, supply text fields `assignment`, `goal`, `facts`, `sender`, `limits`, an HTTPS `destination`, integer `slots` and a USD planning cap in `ceiling_cents` with optional `max_each_cents`. Include `craft` with a `method` and at least two distinct `sources` with `url` and `claim`.
2. Rank the `prospects`. Each needs an `id` (capital letter and 1–3 digits), `name`, `handle`, `profile`, `contact`, `contact_url`, `mode` (email or platform), `example`, `example_url`, `evidence`, `rates`, `caution` and optionally a matching `sample` from discovery. Use HTTPS links. Keep contact details in their dedicated fields.
3. Give each writer only its generated writer file. Both receive the evidence. One receives the proposed method too. Replies contain the original `binding` and a complete `output`. After compare, give a fresh reviewer only review.json. Choices are shuffled per recipient and the reviewer may reject both. Finish with the same reply format. Inspect Desk.html and the unsent files in outbox/. A winning draft only qualifies the copy for review.
4. For each observed change, supply one event containing `id`, unique `receipt`, `evidence` and `kind` (sent, declined, unavailable, exclude or quote). Quotes need `fee_cents` for the agreed scope plus `fits`, `accepts`, `access` and `proof` as true, false or null for unknown. Check the work, delivery terms and rights separately. Replay restores the current queue and withdraws stale drafts. No state grants permission to book.

### Compare actual work before revealing cost or reputation

```sh
python3 -m icarus.screening start private/screen private/cuts.json
python3 -m icarus.screening reveal private/screen private/judge.json
```

Supply a neutral viewer-facing `goal` and a `cuts` array of 2–12 distinct objects with a private `name` and local MP4 `path` relative to cuts.json. Use a fresh output directory. Check the media itself for identifying information, including sound and metadata. Copies are unchanged. Give an independent reviewer only the reviewer/ directory. They can open Screen.html offline, explain each observation and export a verdict, including rejection of every option. Reveal verifies the submitted review against this screening and the files before returning the mapping. Compare cost, rights and feasibility after review. Audience response still needs a live test.
