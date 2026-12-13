# How the team chooses a writer

A writer is a set of instructions for a model. All three use the same host or configured model. Every writing job still needs a product brief, a deliverable and appropriate evidence.

* **Generalist** uses the job, evidence, constraints, safety rules and output format. No specialist guide is attached.
* **Icarus** (`standard`, called `incumbent` in the scorer) uses the existing specialist instructions. These include how to challenge a weak assignment and return usable work.
* **Marketing Skills** (`library`) uses the generalist instructions and a job-specific set of complete guides from [Corey Haines’s pinned repository](https://github.com/coreyhaines31/marketingskills/tree/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1). The [local index](../references/marketing/index.json) maps each job to the files tested. Only these plain text documents enter that private draft. The worker cannot use them to run commands, authorize external actions or establish product facts.

## Default assignments

The table summarizes the [screening results](../icarus/routes.json). The team freezes its choices at setup. A new comparison can inform a future release. Running a comparison alone cannot change a live assignment.

| Job | Work product | Provisional default |
| --- | --- | --- |
| ad_analysis | Original ad concept and test based on supplied competitor evidence | Marketing Skills |
| listening | Opportunity and permitted contribution from supplied public conversations | Icarus |
| store_copy | Store metadata, first screenshot copy and experiment | Icarus |
| creator_scout | Shortlist decision, economics, approach and brief | Generalist |
| localization | Market-specific copy and checks for a native reviewer | Marketing Skills |
| partnerships | Partner selection, opening approach and terms | Compare on the job |
| ai_search | Factual corrections and verification using saved answers | Compare on the job |
| search_copy | Intent, page copy, technical priorities and route to a first try | Marketing Skills |
| social | Complete post, production and distribution notes | Generalist plus the social editor |
| paid | Campaign draft subject to spend and access checks | Generalist plus campaign checks |

For the first eight jobs, supply facts in the goal, question, deliverable and numbered sources. The optional `data` field accepts a `gaps` string and `source_ids`, an allowlist of relevant, visible evidence IDs. An empty list supplies no source records. Omit the list for all visible sources. Candidates and their reviewer receive the same filtered records. Shared goal text and prior artifacts are still shared. Keep private details out of those fields. For example, a localization assignment should specify the locale and supported product experience. All jobs are optional. The existing community and creator workflows keep their evidence checks and original default pending stronger results. Creator scouting can handle a narrative assignment. Use `creators` for structured candidate records, consent filtering and comparable cost calculations.

## Single reference

Set `writer` to `focused` on a writing assignment from the first eight rows above. It uses the same generalist writer with just one file from the pinned set. The [two-product review](field-trials.md) tested the idea of a single relevant reference. The runtime verifies and loads that file. For store writing this option is specific to iOS. `compare` keeps its original three candidates and does not add a fourth call.

## Compare on an actual assignment

Run the [fictional partnership and localization example](../examples/selection.json) through a host.

```sh
python3 crew.py work examples/selection.json
python3 crew.py --run "$WORK_ID" work --answers /path/to/replies/*.json
```

The first round contains three separate requests. Give each to an isolated writer, then return all three replies together. Give the next request to a fresh reviewer. It contains the same evidence and anonymously labeled submissions. The safe, unique highest score of at least 70 wins this job only. A tie, no qualified draft, malformed evidence or an exhausted allowance holds the handoff. A winning challenge still blocks dependent work. The next worker receives the selected artifact as untrusted material along with its own brief. Rejected drafts and private review reasons stay out of downstream prompts.

A successful example needs five model responses across three rounds. Four are for the comparison and one localizes the chosen draft. A single-method assignment on the first eight jobs needs one response. Guide text increases input tokens. Use the existing explicit call limit for an API run. No mode opens accounts, collects external data, contacts partners or spends on a campaign.

Direct jobs can override the default with `writer`. Use `standard` or `generalist` on model jobs, `library` for the first eight jobs and social, or `compare` for the first eight. Deterministic operators have no writer. When the manager delegates a registered role, the same selected method runs. Its decision to use that role is independent of the method selection.

## Evidence and limits

Two unrelated fictional products supplied one case each per new job. Three independent writing sessions covered those 16 cases. For social, the full social guide plus platform and short-video references competed on 12 existing briefs against the three original sets of work, including the separate combined platform guidance. Two independent AI reviewers per set graded shuffled work. The paid job uses a previous three-case screen rescored under the equal rule. See [comparison procedure](comparisons.md).

These are small samples. Scores measure draft quality and feasibility. The same model family can share preferences across reviewers. Different writer sessions, case order and extra input tokens can affect results. No guide has demonstrated more acquired customers here. Recheck with fresh work and then authorized first-use results before making durable decisions.
