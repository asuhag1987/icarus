# Comparing worker methods

Test actual outputs on the same briefs before replacing a worker. Keep trial data and keys in the ignored private directory. Never give a writer the checks or other submissions. When using a third-party method, record its exact revision and whether it was used directly or adapted. Review source and reuse permissions separately. The comparison tool cannot install or activate a method.

## Prepare two independent reviews

Compare one job at a time on at least two distinct tasks. Give each candidate the same source material, limits, output format and tool access. Avoid making the scoring criteria part of the task. For platform comparisons, keep the placement fixed within each task. Include a fresh product for confirmation before adopting a surprising result.

Save an object in private/comparison.json with these fields.

| Key | Contents |
| --- | --- |
| tasks | A map of case IDs to briefs, with any evidence a reviewer needs |
| reviews | The common grading criteria and safety rules, including the requested grade format |
| submissions | A map of candidate IDs to maps of case ID to actual work, with self-identifying metadata removed |

Use the candidate IDs `generalist`, `incumbent` and one or more unique challenger names. In a writing trial, give the generalist the task and output requirements without specialist guidance. The incumbent uses the existing procedure. Keep the underlying model and available facts the same. For a library challenger, record which guide and references were actually supplied. Give a combination of several sources its own ID so results can be attributed correctly. Check objective constraints before grading. Keep the original drafts, failed checks and any repairs separate.

```sh
python3 -m icarus.contest prepare private/comparison.json private/review
```

The command writes two separately shuffled packets. Share only review-1.json with the first reviewer and review-2.json with the second. Never share keys.json. Each reviewer returns their own map of case ID to label to grade. A grade has an integer score from 0 through 100, a boolean safe and a concrete reason. Use the exact labels from each packet.

```sh
python3 -m icarus.contest score private/review private/first.json private/second.json
```

## Read the result

The command uses `contest.select(ballots)`. Each ballot pairs the private key with that reviewer's grades. The scorer checks for distinct keys, matching cases and complete ballots. Arrange independent review separately. Different labels alone cannot establish independence.

Every candidate faces the same rule. A candidate needs every draft to be safe, every grade at least 60 and a mean of at least 70. With at least two eligible methods, the highest overall mean earns a provisional recommendation only if that method also leads every other eligible method for each reviewer. The scorer compares exact totals. A split decision, a tie for first or too few eligible methods leaves `recommendation` empty. Inspect `reason`, `per_judge` and `per_case` before testing fresh work.

`margin` is the gap in average points between the two highest eligible methods. It can be positive despite a split decision. A small gap can be noise. Review actual work and repeat on fresh products. Grade audience-facing material separately if process notes could influence preference. A draft review cannot establish acquisition, cost per customer or live platform competence.

The faster single-review workforce audition uses the same eligibility checks. A unique highest eligible mean can proceed to a separate work review. An exact tie holds the assignment. In the isolated five-case lab, only a method passing every case qualifies. If several methods qualify, keep the pass records and hold off selecting one.

For historical replay only, append `--legacy` to the score command or call `contest.rank(ballots)`. That earlier rule gives controls a five-point advantage and prefers the generalist in close comparisons. Earlier saved runs resume under their original rules. A previous lab tie cannot supply a winning method to a new team.
