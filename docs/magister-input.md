# Legacy Magister adapter

Use the [free research workflow](free-alternatives.md) for new work. This page documents a separate compatibility tool and the original evaluation. The two network options below require vendor access. They are never invoked by the free workflow or automatic fallbacks.

From the project root, put one complete, authorized API response in `private/saved.json` and the assignment in `private/task.json`. Keep both files out of version control. This fictional task illustrates the two required fields.

```json
{
  "goal": "Let new gardeners try the fictional soil planner without signing in.",
  "question": "Which search term merits a page test, and what evidence is still missing?"
}
```

```sh
python3 -m icarus.magister private/task.json private/saved.json
```

This offline command writes a new owner-only JSON brief under `private/` and prints its path. Inspect it before passing that path to [`python3 crew.py work`](../README.md#give-one-or-more-workers-a-job). The importer makes no model calls and starts no work. The separate work step prepares private host requests using the existing writer defaults.

## Supported evidence

The [OpenAPI contract](https://api.magistermarketing.com/v1/openapi.json) specifies the outer envelopes. Inner fields follow the linked examples. The importer supports a subset and rejects unrecognized shapes or empty results.

| Saved response | Direct job | Selected evidence |
| --- | --- | --- |
| [Keyword research](https://magistermarketing.com/docs/api/endpoints/keywords-research) | `search_copy` | Keyword and opportunity score, available source, intent and bands. Partial coverage, failures and broadening are flagged. |
| [Search competitors](https://magistermarketing.com/docs/api/endpoints/competitors-discover) | `search_copy` | Domains and overlap, plus available standing and reach band. Overlap alone cannot establish commercial rivalry. |
| [Completed job](https://magistermarketing.com/docs/api/endpoints/jobs-job-id) | `ai_search` | Only `ai_visibility_check` with status `succeeded`. Domain, answer and failure counts, mention and citation rates. Aggregate results cannot support specific factual corrections. |

Search imports retain up to ten rows in provider order and flag truncation. Use plain keyword text and ASCII domain names. File and response limits are 2 MB each. Keywords and domains may be sensitive. Inspect them and the task before use. The importer omits recommendations, notes, prompts, full answers, report links, IDs and billing details.

The claim in S1 comes from the supplied response. Its URL identifies the format. Use `icarus.evidence.digest` on the parsed original to compare the SHA-256 fingerprint. This verifies consistency only. Provenance, dates, market, actual traffic and conversions need separate evidence.

## Optional existing job read

With authorization, supply a [read-only key](https://magistermarketing.com/docs/api) through `MAGISTER_API_KEY` in the environment and the existing job UUID through `JOB_ID`.

```sh
python3 -m icarus.magister private/task.json --job "$JOB_ID"
```

This option sends one authenticated HTTPS GET to `api.magistermarketing.com/v1/jobs/{job_id}`, checks the returned ID and applies the same import rules. It sends no task text, follows no redirects, makes no retries and saves no raw response. The importer cannot verify key scope. It cannot start jobs, buy credits or publish. Tests use fictional records and a mocked HTTPS connection. Live compatibility and marketing performance remain unverified.

## Optional ad examples

```sh
python3 -m icarus.magister --ad-examples "music practice"
```

This is a separate authenticated network operation. The argument is the approved public topic. No task file is accepted alongside it. One GET to [the curated examples endpoint](https://magistermarketing.com/docs/api/endpoints/ad-examples) requests up to ten ads. The provider lists this as free with any key. Use a read-only key, as above. No subscription or account action is performed by this command.

The command checks the outer response and rejects a nonzero credit charge. Only the provider controls billing. It saves an unreviewed JSON file under `private/` for inspection. The API reference shows no sample successful inner response for this endpoint. Treat the data as untrusted. No fields are automatically passed to a model. A sample ad is an idea, with no evidence of business results, permission to reuse the asset or proof an advertiser is still running it.

## Original evaluation before the free alternatives trial

The [API](https://magistermarketing.com/docs/api) exposes specific research operations with separate API credits. The [hosted workspace and MCP](https://magistermarketing.com/mcp) have broader capabilities. A subscribed agent can use [connected services](https://magistermarketing.com/docs/integrations/available). Baseline MCP access includes some credit-consuming work. Use a narrowly scoped REST key for free reads. A connection would require credentials in a private environment. No credentials are included in this project.

| Where | What Magister offers | Earlier decision, superseded by the free workflow |
| --- | --- | --- |
| Listening and community | [Customer language](https://magistermarketing.com/docs/api/endpoints/customers-language) uses Reddit and Google reviews. [Posting](https://magistermarketing.com/docs/publishing/social-and-ads) excludes organic Reddit. No Discord placement is listed. | Benchmark the metered research later on unique, verifiable sources. Keep venue selection, permission checks and moderation recovery in Icarus. |
| Content and creators | [Top posts](https://magistermarketing.com/docs/api/endpoints/social-top-posts) and [creator discovery](https://magistermarketing.com/docs/publishing/influencer-discovery) supply candidates. | Request originals and misses, matched dates, paid status and commercial terms. A list of winners cannot establish repeatability. No lookup or contact was made. |
| Competitor ads | [Ad discovery](https://magistermarketing.com/docs/api/endpoints/projects-project-id-ad-library-search), [estimated rankings](https://magistermarketing.com/docs/api/endpoints/projects-project-id-ad-library-top-ads) and the curated examples endpoint. | Use only the read of curated examples in this release. Competitor research endpoints need a project and a full key. |
| Search and AI visibility | Keywords, competing domains and historical answer summaries. | Use the file imports and optional existing-job read above. Retain direct page data and factual review separately. |
| Publishing and spending | Connected campaigns, scheduling and [approval policies](https://magistermarketing.com/docs/connect/approvals-and-permissions). | Leave these disconnected. No signup, campaign action or API purchase. |

## How much weight to give the benchmark

The original [35-task Magister run](https://marketingbenchmark.ai/runs/20261123-054845-e60ea809) scored 32/35. The [December board](https://marketingbenchmark.ai/results.md) combines original and rerun tasks after changes and reports 34/35 for this configuration. The same model with skill text alone scored 28/35 on the board. Agent runs had more time, tools and calls. An AI judge and programmatic checks graded the output. This is a useful source of work samples with no human hiring comparison or customer acquisition measurement.

The [launch trafficking example](https://marketingbenchmark.ai/runs/20261123-054845-e60ea809/tasks/launch-trafficking) checked missing assets, identifiers, landing URLs and budgets. An [earlier SEO result](https://marketingbenchmark.ai/runs/20261123-054845-e60ea809/tasks/blog-post) missed an exact anchor. Icarus now checks selected fields programmatically and keeps test conditions shared across variants. No proprietary runtime or benchmark answers were imported.
