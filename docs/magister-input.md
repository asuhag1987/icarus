# Use a saved Magister response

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

Only this option makes a network request. It sends one authenticated HTTPS GET to `api.magistermarketing.com/v1/jobs/{job_id}`, checks the returned ID and applies the same import rules. It sends no task text, follows no redirects, makes no retries and saves no raw response. The importer cannot verify key scope. It cannot start jobs, buy credits or publish. Tests use fictional records and a mocked HTTPS connection. Live compatibility and marketing performance remain unverified.
