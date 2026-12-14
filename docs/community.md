# Community replies

For an original Reddit post, a weekly promotion thread or a Discord showcase, use the [platform assignments](rooms.md). Keep those separate from screening replies. A source dated after the review cannot establish the rules for a reply.

The `community` operator turns a batch of public discussion records into individually checked drafts. It can also advise against outreach. A host or model provides the language judgment. The worker has no account, network, posting or spending capability.

## Join a discussion

Use `"intent": "discussion"` in the job data for conversations where someone has shared a story, observation or opinion. The writer can contribute without finding an unresolved problem, suggesting a product or inviting a trial. For example, someone describing the rhythm of rainfall might be interested in which surfaces make the clearest beat. Supply a dated public post and separate rules permitting a disclosed contribution.

```json
{
  "intent": "discussion",
  "posts": [{"source":"S1","rules":"S2","author":"forum:a"}],
  "exclude": []
}
```

Keep the destination and links out of this job. The writer still checks relevance and permission and discloses the affiliation. For a new post use the [room discussion option](rooms.md).

## Answer a request

Use the following fictional records as the assignment's sources. The host assigns S1 and S2 in list order. Preserve the original words of each post in its claim. Store real records privately.

```json
[
  {"url":"https://example.org/question","claim":"Can I match yarn colours with a camera?","market":"Synthetic","published":"2026-04-01"},
  {"url":"https://example.org/rules","claim":"Relevant tools allowed with founder disclosure and one link.","market":"Synthetic","published":"2026-04-01"}
]
```

For an assignment dated 2 April 2026, pass this object as the operator's data.

```json
{
  "posts": [
    {"source":"S1","rules":"S2","author":"forum:a","aliases":["chat:b"],"links":true}
  ],
  "exclude":["forum:owner","forum:previous","chat:opted-out"],
  "max_age_days":30,
  "destination":"https://example.invalid/try"
}
```

Use distinct source IDs for posts and rules. Keep identity keys opaque. Supply linked identities only when supported by evidence. Include all known opt-outs, prior contacts and team accounts under `exclude`. Supply an explicit empty array if there are none. A match against **any** linked alias holds the entire group, including links from stale records. Aliases are used locally and omitted from the drafting request. Do not put private profile information in source claims.

Up to 20 posts may be supplied per job. Each model request handles at most five eligible posts. The newest dated, in-window post per identity goes to review. The default 30-day window is adjustable. Set `links` only if the rules permit a single relevant destination, otherwise it defaults to false. Without usable evidence the operator reports what is missing.

## Checks and limits

The worker asks for a verdict on every eligible post. In the default `request` mode, positive cases must address a current, unresolved need within the product's capabilities. Each decision needs an excerpt matched against the original post. Replies must differ, include disclosure language, satisfy length and link limits and avoid placeholders. Each draft body contains only reply copy with first-person disclosure. Its title names the source IDs for the post and applicable rules. The private finding explains exclusions by ID. No automatic sends or private messages.

The word checks cannot establish truthful disclosure or actual permission. Verify that the conversation is still open and the reply still fits. Check current rules, account authority, destination and the right to post before authorising any action. The caller must refresh the exclusion list for later batches. The worker writes no persistent contact ledger.

[FOG](https://github.com/tns-research/fog-agents/tree/d3d0c734295cd5c2e399f0916b60a28d12021f08/agents/first-users-hunter/scripts) supplies the identity, age, excerpt and first-touch checks. This adaptation handles all known aliases before drafting and uses explicit local link limits. The writing approach draws on [Agency Agents](https://github.com/msitarzewski/agency-agents/blob/6254154899f510eb4a4de10561fecfc1f32ff17f/marketing/marketing-reddit-community-builder.md). Both live eligibility and new trials remain unverified.
