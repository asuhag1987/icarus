# The 16 specialists

The founder chooses the strategy. A specialist can prepare a test, ask for the minimum missing information or challenge an assumption. Use `python3 crew.py work` with a [private brief](../examples/brief.json) to go directly to the team. The optional lead does not have to approve or assign this work.

The [latest tests](field-trials.md) cover all 16 jobs. See the [professional work samples](standard.md) for what remains to be proven in each job.

## Who handles each job

| Specialist | Assignment | What comes back |
| --- | --- | --- |
| 1. Community | [reddit, discord or community](rooms.md) | A specific subreddit post, thread comment, showcase demonstration or screened reply. Flags unsupported access. |
| 2. Social listening | `listening` | Evaluate supplied conversations for an unmet need and a permitted contribution. Check how many independent voices there are. |
| 3. Content analysis | [patterns](patterns.md) | Check for a format that repeats across comparable observations. Exclude duplicate media where identified. |
| 4. Organic social | [social](social.md) | Copy, production notes, reader path and editing for a selected placement. |
| 5. Creator scouting | `creator_scout` | Make a shortlist from narrative evidence and draft the approach. |
| 6. Creator deals | [creators](creators.md) | Compare structured offers. Separate production fees, creator distribution and reuse rights. |
| 7. Partnerships | `partnerships` | Compare three approaches anonymously, including whether the opportunity is worth pursuing. |
| 8. Competitor ad research | [ad_research](ad_research.md) | Check for independent advertiser and creative examples. Preserve unknown results. |
| 9. Ad concepts | `ad_analysis` | Turn competitor observations into an original concept and comparison. |
| 10. Paid acquisition | [paid](paid.md) | [Check for a shift in traffic mix](paid.md#traffic-mix) or prepare a campaign and a capped proposal. |
| 11. Search analysis | [seo](seo.md) | Prioritize eligible pages. Flag ranking and intent problems before a title change. |
| 12. Search writing | `search_copy` | Draft the title, opening answer and next step for a searcher. |
| 13. AI search | `ai_search` | Compare three proposals for checking and correcting claims found in saved answers. |
| 14. App store writing | `store_copy` | Propose metadata, first screenshot wording and an experiment for a supported store. |
| 15. Store validation | [store_check](store_check.md) | Check reviewed text against evidence and field limits by locale. Flag repeated iOS keyword words. |
| 16. Localization | `localization` | Adapt an invitation for a market and identify language and product checks for native review. |

These are 16 assignable capabilities. Four use calculations or validation without a writer. Several use the same underlying model for different jobs. Direct jobs can share a time and cash ceiling and pass selected artifacts forward through `after`. A blocked job stops its dependants. A proposed draft never grants permission or establishes a fact for a downstream worker.

## Try the community worker

Run `python3 crew.py work --rooms-demo`. The fictional product is a tempo tool. The same team gets four assignments. These are recorded examples for repeatable checks.

| Setting | Private outcome |
| --- | --- |
| Guitar subreddit, Sunday maker lesson permitted | A lesson on the bar before and after the chorus, with the required flair and a disclosed trial link. |
| Discord practice room, showcase only | A muted-string bridge exercise in the approved channel. No promotion in the original discussion. |
| Advice forum prohibiting promotion | No copy produced. |
| Sharing channel with no verified rules | No copy produced. The worker identifies what to verify. |

See the [two drafts and review decisions](../examples/rooms-answers.json), [inputs](../examples/rooms.json), [scout and handoff instructions](rooms.md) and [regression tests](../tests/test_rooms.py). A separate test covers a weekly thread where only comments are permitted.

## How we chose methods

We checked the implementation behind each assignment, upstream code or guidance, recent repository activity and limitations. The [previous comparison](method-selection.md) covered 96 submissions on 28 briefs plus an earlier paid trial. Its results remain provisional. A source can improve a check even when a different writer produces better copy.

**Corey Haines.** The [local manifest](../references/marketing/index.json) pins 19 documents spanning nine job types. The default writer uses them for competitor ad concepts, localization and search copy. Partnerships and AI search compare drafts on the individual job. Other documented methods guide specific checks, such as [asset production versus paid distribution](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/influencer-marketing/references/paid-ads-creator-program.md) and [ranking opportunities](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/seo-audit/references/rankings-push.md). The [community guide](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/community-marketing/SKILL.md) focuses on building an owned community. For someone else's venue, its published rules and the actual moderator or account checks matter most.

**OpenMarketing.** We inspected the project linked by [OpenMarketing](https://www.openmarketing.dev/). Its [ad tracking](https://github.com/babakhalid/openmarketing/blob/57ba6d395530823acbcd5d535be432d48b598a4e/skills/ad-tracking/SKILL.md) and [video analysis](https://github.com/babakhalid/openmarketing/blob/57ba6d395530823acbcd5d535be432d48b598a4e/skills/video-reference-analysis/SKILL.md) informed the campaign and media checks. Icarus uses supplied observations, explicit budget rules and optional asset identifiers. It does not install that runtime, fetch ad account data or analyze video files. The similarly named [OOSA project](https://github.com/oosamarketing/open-marketing/tree/9ecaa9a246abce718c97edf733021ec4394d9874) focuses on creative production and platform copy validation.

**Community.** We retained [FOG's filtering methods](https://github.com/tns-research/fog-agents/tree/d3d0c734295cd5c2e399f0916b60a28d12021f08/agents/first-users-hunter) and examined [Agency Agents](https://github.com/msitarzewski/agency-agents/blob/dca2ec4dfad654e7e0b355786aa79566ecdeb7d1/marketing/marketing-reddit-community-builder.md) and [Social Media Skills](https://github.com/social-media-skills/skills/blob/f28cef2b7067ec64e79c9d85421c022c06659e03/skills/reddit-marketing/SKILL.md). A universal promotion ratio cannot establish permission. Local checks cover the exact room, eligibility, posting window, disclosure and link, plus a separate review of the actual draft.

**Practitioner evidence.** The [Harpagia developer](https://www.youtube.com/watch?v=axH1e2cZSrw&t=458s) described inconsistent new-player spikes after Reddit posts. A [Discord demonstration](https://www.youtube.com/watch?v=9r0qPeSJGog) showed how a tool could solve a recurring member problem. Another [developer's postmortem](https://www.reddit.com/r/gamedev/comments/1aulcad/) estimated at most three wishlists from Discord self-promotion. An [app launch report](https://www.reddit.com/r/buildinpublic/comments/1tsvgbt/) found posts with similar view counts could have different install patterns. These are firsthand reports with limited attribution. Test value to the reader and measure actual first uses where available. Do not infer acquisition from likes, permission or member counts.

**Context and evaluation.** [OpenAI's skills guidance](https://developers.openai.com/blog/eval-skills) recommends testing outputs and actions. [Anthropic's authoring guidance](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) describes loading detail only when needed. The eight writing assignments can receive a short purpose, date and a selected list of evidence IDs. The Reddit writer does not receive the Discord example or private account details. The team retains a smaller instruction set when the extra guide cannot justify its cost.

## What the new comparison established

Three isolated sessions each answered 14 short fictional tasks. The questions included two community platforms, withheld pitches, a nine-second video, a paid checkpoint and eight other work samples. An independent AI reviewer compared anonymized drafts on five tasks where the guidance differed. The competing writers received the basic brief, brief targeted hints, or the relevant outside guides. The outside-guided draft was preferred in each of those five comparisons. The remaining tasks were spot checks. All three withheld the two inappropriate pitches.

| Work | What the reviewer valued | What changed |
| --- | --- | --- |
| Reddit | A specific two-bar exercise | Require a usable example and a placement-specific review. |
| Discord | A practice demonstration that isolates the difficult step | Separate the showcase from general discussion. |
| Short video | A replay followed by a distinct reveal | Keep the observed timing as an example, avoid a fixed template. Check caption links before export. |
| Paid | Distinguish starts from completed first uses, state the remaining limit | Check declared thresholds, mature reporting periods, and a maximum increase. |
| Competitor concept | Change one hook while holding other conditions fixed | Retain the existing comparison design. |

This was a small comparison of draft quality with one reviewer and one model family. It did not evaluate autonomous posting, install lift or the full upstream products. The released implementation uses selected methods and code checks. It has no independent market result. Verify the actual placement, cost, exposure and first-use record before expanding a test.
