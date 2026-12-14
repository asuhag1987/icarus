# Give a specialist an outcome

The founder chooses the goal, the specialist and the resources. The specialist decides how to get there. Give the same person the result so they can reconsider. There is no automatic transfer of strategy or budget to another role.

## Start privately

```sh
python3 crew.py own examples/outcome.json
```

The [fictional example](../examples/outcome.json) assigns a two-person drawing game to community growth. For your own assignment, put a JSON file in `private/`. Only `owner` and `goal` are required. Choose one of the [16 domains](specialists.md). Use `community` to leave the venue open. Use `reddit` or `discord` when the founder has already chosen one.

```json
{
  "owner": "creators",
  "goal": "Get more pairs to try the game together and come back.",
  "facts": "Two people play on one phone. The basic round is free.",
  "cash": 75,
  "minutes": 90
}
```

The role receives the goal, facts, visible evidence, available resources and its decision history. There is no required campaign, sample story, matching topic, job count, peer review or guide. An owner can write the work directly. The original [structured jobs](../README.md#give-one-or-more-workers-a-job) remain useful for precise calculations and checked drafts.

## Continue a run

Use the printed ID in place of ID. The local `Decisions.html` in `private/owners/ID/` shows the latest choice first. The default host workflow never calls a provider. Give a private writer only the outstanding request. The writer returns a file with its original `binding` and an `output` matching the request schema. Keep replies outside the requests folder. Submit all pending replies together. Never include future results in the brief or replies.

```sh
python3 crew.py --run ID own --answers private/reply.json
python3 crew.py --run ID own --show
```

For example, a private reply could look like this. Replace the binding with the one from the writer request.

```json
{
  "binding": "REPLACE_WITH_REQUEST_BINDING",
  "output": {
    "action": "propose",
    "target": "In-person drawing clubs",
    "work": "Ask a willing host to try a two-person warmup. Each partner draws a different half of a creature without seeing the other half. Compare pairs who reach their first reveal unaided with pairs who return next week.",
    "cash": 0,
    "minutes": 25
  }
}
```

| Choice | What happens |
| --- | --- |
| `propose` | Produce private work for a test. Wait for an independent observation. |
| `request` | Explain a missing resource or decision. Wait for the reply. |
| `stop` | Finish with a reason. |
| `consult` | Ask another domain for independent advice. The owner retains the decision. |
| `read` | Pull one selected guide into the owner's next decision. Later steps keep the source and digest. |
| `research` | Look for opportunities or practitioner methods within the public scope, if supplied. |
| `use` | Run a supplied tool on its own validated inputs. A failed check returns to the owner. |

Use an exact target from the request for `consult`, `read`, `research` and `use`. Other choices have a free-text target. Only a proposal can allocate time or cash. Figures represent simulated campaign resources. Defaults are USD 0 and 120 minutes per assignment. The founder can set `turns` from 1 to 119, default 16. Each move counts as one decision. Separate assignments have separate ceilings.

## Return a result

At `awaiting`, give the evaluator the actual proposal. Use the new **observation binding** printed by the command. For example, an independent simulation might return the following.

```json
{
  "binding": "REPLACE_WITH_OBSERVATION_BINDING",
  "status": "blocked",
  "detail": "The host declined a phone demo. The group meets online.",
  "cash": 0,
  "minutes": 5
}
```

```sh
python3 crew.py --run ID own --event private/observation.json
```

The next decision stays with the same owner. `observed` and `blocked` count actual simulated cost up to the proposed amount. `declined` costs zero. For `unknown`, enter the full allocation so it stays unavailable. A request has zero allocation. A binding covers just one decision in its original history. Changed, stale and repeated observations fail. The host is responsible for the truth and independence of the observation. Only the host can supply it, including for an API run. An observation cannot authorize an outside action.

The default host mode exports the next request at `pending`. To resume after interruption, use `python3 crew.py --run ID own`. Use `--show` to read the last saved state without calling a model. `stopped` and `limit` are terminal. History stays within the assignment. Simulations never update real acquisition figures.

## Choose what to make available

- `sources` takes an array of objects with `url`, `claim` and optional `market` and `published`. IDs start at S1. Exclusions across tools apply before the owner receives evidence.
- `tools` takes optional objects with `operator`, `name`, `data` and `writer`. Only the operator is required. Use the same data and writer options as a [direct job](method-selection.md). For instance, a named `patterns` tool can take the posts from the [discovery example](../examples/discovery.json) alongside that example's sources. Calculations run only on request. Raw candidate lists stay out of the menu.
- `public_question` is the only founder text used in a public search. Leave it out to disable search. Send only the isolated research request to a read-only researcher. Host replies must also include `operations` from one to five and `urls` listing the pages consulted. Private moves cannot set queries. Repeating an identical research request reuses its result. No accounts or posting tools are connected.
- All 19 installed texts from [Corey Haines](https://github.com/coreyhaines31/marketingskills/tree/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1) are available by name. For additional local material, `approvals` takes up to eight objects with `study`, `track` and `sha256` from a [reviewed discovery](continuous.md). The reader rechecks the exact revision, license, digest and exclusions. No code from a reference runs. A discovery or simulation score does not install a method.
- With the SDK and key configured, the optional `--model MODEL --allow-calls N` at startup sends private work to the provider. Each attempt counts against a separate 1–119 call limit across restarts. Calls and public searches may cost money. The provider can run until a result is needed, the worker stops or a limit is reached.

## What changed in the rehearsal

We compared the old workflow at `1eaa85d` with an outcome assignment on the fictional drawing game. With no channel data, seven old tools held for missing inputs and nine requested a writer. This measured what the workflow allowed at entry. We did not score those nine unfinished drafts.

Two separate AI writing sessions then each covered all 16 domains. One was a generalist assigned to the domain. The other was a specialist with optional readings and chose a reference in 14 cases. Each had the same product facts, a USD 100 and 120 minute ceiling per domain and a short response limit. We saved the initial proposals before revealing a separate, prewritten pilot observation per domain. No proposed resources had been spent. Both sets of decisions were replayed through the private workflow, including reading requests and result binding. The writers worked from the study brief outside the CLI. This was a replay of their decisions.

Two other AI sessions independently reviewed the same randomly labeled pairs of first and revised choices. They considered useful work, judgment, feasibility and response to evidence.

| Both reviewers' choices | Domains |
| --- | --- |
| Specialist, 12 | Community, content analysis, organic social, partnerships, competitor ads, ad concepts, paid acquisition, search analysis, search writing, AI search, store copy, localization |
| Generalist, 1 | Listening |
| Tie, 1 | Store validation |
| Reviewers split, 2 | Creator scouting and creator deals |

For example, the community owner learned that a popular thread was for remote players and prohibited maker recommendations. They proposed asking an event organizer about a paper warmup with an optional phone demonstration. The generalist's listening work was stronger at finding out how pairs had actually picked an activity.

One product, one writer per condition and AI reviewers give an early signal. Role framing and guide access changed together. Reading time and model usage were not matched. No default method was promoted, no people were contacted and no acquisition was measured. See the [professional evaluation standard](standard.md) for the field test still needed.
