# Icarus

A small command-line tool that separates web research from decision making. Run one assignment, inspect its sources and replay the decision with the same evidence. Results are drafts. The tool has no posting, payment or messaging capabilities.

## Try it offline

Use Python 3.10 or newer on macOS, Linux or WSL. From the repository root, run

```sh
python3 start.py
```

Option 1 replays a fictional library workshop example. Option 2 runs the test suite. Both work without an API key, packages or internet access.

## Bring your own question

Copy the example to the ignored local profile directory. Edit both fields before requesting research.

```sh
mkdir -p private
cp examples/profile.json private/profile.json
```

- `public_question` goes to a model with web search enabled. Only use public information.
- `decision_context` goes to OpenAI in a separate decision request with no tools. This lets you give the analyst constraints without feeding them to search. Omit anything you cannot share with the provider.

Both fields are saved locally in the run evidence. Keep credentials out of all briefs. The private directory, local environment and run history are ignored by Git.

## Live research

Use option 3 in the launcher. It shows the limits and asks for confirmation before installing the official OpenAI SDK in a local virtual environment. Enter your own project key at the hidden terminal prompt. The launcher clears inherited OpenAI settings for that child process. It does not write the key to a file.

Each fresh discovery allows two metered requests with five web tool calls in the first request, 3,000 output tokens per request and 120 seconds for provider calls. These limits do not cap the dollar cost. Review billing and [spend controls](https://developers.openai.com/api/docs/guides/spend-limits) first. Check usage after an ambiguous timeout.

For direct CLI use, install requirements in an isolated environment and configure OPENAI_API_KEY securely. Only the live commands below send model requests.

```sh
python3 -m icarus demo
python3 -m icarus decide examples/evidence.json
python3 -m icarus decide examples/evidence.json --answer examples/answer.json
python3 -m icarus discover --profile private/profile.json --live --allow-calls 2
python3 -m icarus decide examples/evidence.json --live --allow-calls 1 --methods none
python3 -m icarus --help
```

Replace the example evidence path with a saved run's evidence file to re-evaluate that assignment. A preview without a live flag or recorded answer makes no inference. Select a case in a collection with `--case ID`. Reuse a stable `--job` across revisions and separate job IDs for independent comparisons.

## Inspect a result

Start with `latest.json` in the job directory under `runs`. Each attempt has its own folder. Check the original public sources before relying on a recommendation. URL membership checks do not prove the source supports a claim.

| File | Contents |
|---|---|
| evidence.json | Selected input or dated research notes, sources and missing facts |
| request.json | Decision instructions, input, arithmetic and output schema |
| run.json | Input fingerprint, timing, mode, calls and reported token usage |
| answer.json | Structured answer bound to the input revision |
| decision.md | Human-readable recommendation if current at completion |

A newer attempt takes precedence over a late result. A failed or interrupted attempt does not silently restore an earlier recommendation. For arithmetic on structured options, the application checks feasibility against supplied cash and time limits. Review other assumptions yourself.

## Verification

```sh
python3 -m unittest discover -s tests -v
```

The tests use a simulated provider. They check input isolation, provenance, stale results, failures, spending constraints and launcher behaviour. They do not establish live API compatibility or the quality of a recommendation.

[Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) · [Web search](https://developers.openai.com/api/docs/guides/tools-web-search) · [Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
