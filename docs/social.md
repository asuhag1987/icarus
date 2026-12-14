# Owned social

The `social` operator turns supplied facts into a private draft for an account the team can use. It returns the exact copy or script separately from the reader path, asset instructions, access needed and suggested timing. It does not read an account, post, schedule, render media or measure conversions.

## Native ideas and posts

Use `{"intent":"native","platform":"Short audio"}` to explore a concept or draft a standalone post without a destination. State the intended outcome in the assignment. The specialist can choose the format and describe the response they hope to see in `path`. A URL in the goal stays background information. A separate reviewer evaluates the audience fit, claims and privacy. Both the copy and notes must be link-free. Omit `destination` and `export` in this mode.

## Trial posts

A fictional astronomy app can request a post with the following job data.

```json
{
  "platform": "Observatory feed",
  "destination": "https://example.invalid/try",
  "voice": "Friendly observatory volunteer",
  "feedback": "For this post, start with a question someone can answer from their balcony.",
  "limit": 300
}
```

The default intent is `trial`. Without a named platform the writer proposes one. Supply the exact HTTPS destination, or include one unambiguous trial URL in the goal. Multiple URLs in the goal require a choice. The operator uses a character limit from 1 to 6000, counting links at full length. This is a drafting limit. Actual platform length rules can differ.

The first private call writes the draft. Local checks constrain its platform, stated sources, destination and length. A second private call checks whether a new reader can tell how to start and what happens next. It also checks for quoted or identifying source material. These content judgments depend on the reviewing model. A failed check can trigger one revision. A second failure withholds the work and returns the issue. A normal job uses two model calls and a revision can bring that to four. Feedback applies to this job only. The operator does not infer a permanent rule from an edit.

## Source adaptations

* [LangChain’s social agent](https://github.com/langchain-ai/social-media-agent/blob/c04b0f0d309d07dd40afafd52fd1323771bafe70/src/agents/generate-post/generate-post-graph.ts) supplied the draft and length repair sequence. Its [URL extractor](https://github.com/langchain-ai/social-media-agent/blob/c04b0f0d309d07dd40afafd52fd1323771bafe70/src/agents/utils.ts) was ported to Python. Checks cover Markdown links and visible HTTP, HTTPS and www links. They cannot verify that a page works.
* [Agency Agents](https://github.com/msitarzewski/agency-agents/blob/6254154899f510eb4a4de10561fecfc1f32ff17f/marketing/marketing-linkedin-content-creator.md) supplied the one-reader and three-openings method. Icarus applies it to the requested surface and leaves out platform-specific distribution assumptions.
