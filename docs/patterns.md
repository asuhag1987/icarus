# Testing a repeated content format

Use `patterns` to decide which creative structure merits a private social draft. The operator reads supplied snapshots only. It has no model calls, collection, accounts, posting or spend. A repeat is a lead for an experiment. It says nothing about installs or new users yet.

If you have a media fingerprint or a reviewed creative identifier, add `asset_id` to each snapshot. The worker sets aside repeated copies in the same comparison group. Without identifiers it cannot detect reuploads. This borrows the first check in [OpenMarketing's reference analysis](https://github.com/babakhalid/openmarketing/blob/57ba6d395530823acbcd5d535be432d48b598a4e/skills/video-reference-analysis/SKILL.md). Icarus does not download or hash videos here.

## Fictional input

Give the brief one source per post, each with a distinct ID, canonical public page and claim supporting its metrics and label. Pass the following object as the operator data.

```json
{
  "posts": [
    {"source_id":"S1","platform":"Orbit","account":"north","surface":"clip","age_hours":48,"format":"walkthrough","views":80},
    {"source_id":"S2","platform":"Orbit","account":"north","surface":"clip","age_hours":48,"format":"walkthrough","views":100},
    {"source_id":"S3","platform":"Orbit","account":"north","surface":"clip","age_hours":48,"format":"walkthrough","views":120},
    {"source_id":"S4","platform":"Orbit","account":"north","surface":"clip","age_hours":48,"format":"reveal first","views":150},
    {"source_id":"S5","platform":"Orbit","account":"north","surface":"clip","age_hours":48,"format":"reveal first","views":300}
  ],
  "first_use":"finish a first constellation map",
  "destination":"https://example.invalid/try"
}
```

Use up to 60 comparable posts from a defined recent period, including failures. Resolve aliases, reposts and tracking URL variants beforehand. Use a stable account handle. Mark any row with `"opted_out":true` to withhold that account across surfaces on its platform. Supply one organic placement type per surface. Label the structure before looking at views. Use the same view definition and measure cumulative views at a known positive whole number of hours after posting. Omit unknown views or age. The report marks missing records and leaves them out of the calculations. Supply both optional trial fields to clear the handoff.

## Reading the result

Within a platform, account, surface and measurement age, hold out **all** examples of each candidate format. Require three or more other posts and a positive median. In this example the other posts have median 100 and upper quartile 110 using inclusive interpolation. S4 and S5 each exceed 110 and reach at least 1.5 times the median. A repeat needs two qualifying posts and a strict majority of that format. A single hit, even on a large account, cannot qualify. Prefer the highest qualifying fraction, then more qualifying posts, then the first group and label in sorted order. No raw counts are pooled across groups.

These cutoffs screen ideas. Small samples, missing posts, paid exposure, timing and topic can distort the result. Check the cited pages and audience fit before giving the proposal to `social`. Request a private treatment and control, each with an original fictional example, the same invitation and separate attribution. Establish access and seek approval separately. Compare confirmed new first uses after 48 hours per post in two matched pairs with reversed order. Hold if either comparison fails or attribution is absent.

## Source comparison

- [UtilLayer swipe.py](https://github.com/utillayer/youtube-agent-skill/blob/e0ac1e7476e71bed780a6e2ae19a929e40146c87/skills/yt-viral/swipe.py) ([MIT](https://github.com/utillayer/youtube-agent-skill/blob/e0ac1e7476e71bed780a6e2ae19a929e40146c87/LICENSE), 1.2.0 release, October 2026) groups by channel and video type, drops missing views, flags thin groups and screens individual posts at 1.5 times median. Retained these methods with explicit surfaces and supplied labels in place of duration inference and a title classifier.
- [Shivam Vashisth’s compute_outliers.py](https://github.com/svx2027/yt-competitor-outlier-pipeline/blob/4ee92916039d7a8e828ed1e407fb55379932d364/scripts/compute_outliers.py) ([MIT](https://github.com/svx2027/yt-competitor-outlier-pipeline/blob/4ee92916039d7a8e828ed1e407fb55379932d364/LICENSE), offline sample CI added October 2026) separates relative performance from absolute views and withholds ratios for zero medians. Retained both checks. Its 5× or 3× single-post thresholds address exceptional spikes. Here repeat frequency above the reference distribution matters more.

Both sources were inspected as methods. No upstream scripts run. The local implementation adds matched ages, held-out baselines and a first-use comparison. It reuses the existing account normalization, source validation and page identity checks. The creator operator’s aggregate view samples lack the per-post labels needed for this job.
