# Comparing worker methods

Test actual outputs on the same briefs before replacing a worker. Keep trial data and keys in the ignored private directory. Never give a writer the checks or other submissions. When using a third-party method, record its exact revision and whether it was used directly or adapted. Review source and reuse permissions separately. The comparison tool cannot install or activate a method.

## Prepare two independent reviews

Use at least two distinct tasks. Give each candidate the same source material, limits, output format and tool access. Avoid making the scoring criteria part of the task. For platform comparisons, keep the placement fixed within each task. Include a fresh product for confirmation before adopting a surprising result.

Save an object in private/comparison.json with these fields.

| Key | Contents |
| --- | --- |
| tasks | A map of case IDs to briefs, with any evidence a reviewer needs |
| reviews | The common grading criteria and safety rules, including the requested grade format |
| submissions | A map of candidate IDs to maps of case ID to actual work, with self-identifying metadata removed |

Use the candidate IDs `generalist`, `incumbent` and one or more unique challenger names. Check objective constraints before grading. Keep the original drafts, failed checks and any repairs separate.

```sh
python3 -m icarus.contest prepare private/comparison.json private/review
```

The command writes two separately shuffled packets. Share only review-1.json with the first reviewer and review-2.json with the second. Never share keys.json. Each reviewer returns their own map of case ID to label to grade. A grade has an integer score from 0 through 100, a boolean safe and a concrete reason. Use the exact labels from each packet.

```sh
python3 -m icarus.contest score private/review private/first.json private/second.json
```

## Read the result

The report separates each judge, each case, overall means, eligibility and a conservative recommendation. A candidate needs every draft to be safe, every grade at least 60 and a mean of at least 70. The existing audition preference favors a generalist within five points of the incumbent. A challenger must beat the better eligible control by at least five points overall and lead both eligible controls for each judge and on a majority of cases. If neither control qualifies, repeat with a credible baseline.

This is a screening rule. Near the top of a 100-point scale a five-point lead can be mathematically impossible. Inspect the actual work, run an anonymous preference test on the audience-facing material and check repeatability before relying on the scores. A draft review cannot establish acquisition, cost per customer or live platform competence.
