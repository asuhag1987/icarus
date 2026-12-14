"""Private, synthetic checks for participation without a sales request or trial URL."""
from unittest import TestCase
from unittest.mock import Mock

from icarus import operators, work
from icarus.evidence import Stop
from icarus.free.community import run
from icarus.operators import community, social


DAY = "2026-12-14"
RULE = "Disclosed contributors may discuss recording here. No pitches or links."
TOPIC = "Today's walk sounded like a metronome in the rain."
DISCLOSE = "I built a field recorder."
REVIEW = dict(approved=True, reason="A contribution within the stated rules.")


def source(path, text):
    return dict(url="https://audio.example/"+path, claim=text, published=DAY)


def room(platform):
    entry = dict(id="1", content=TOPIC, timestamp=DAY+"T00:00:00Z")
    room = dict(platform=platform, venue="r/FictionalFieldNotes",
                review={"1": dict(url="https://audio.example/topic", status="discussion",
                                  voice="v1", origin="o1")},
                placement=dict(checked_on=DAY, eligible=True, participation=True, promotion=False,
                               intent="discussion", rules=source("rules", RULE), disclosure=DISCLOSE))
    if platform == "discord":
        room.update(venue="Field Notes", channel="#rain", export=dict(messages=[entry]))
    else:
        post = dict(id="1", title=TOPIC, selftext="", created_utc=1797120000)
        room.update(export=dict(data=dict(children=[dict(data=post)])))
    return room


class Contribution(TestCase):
    def setUp(self):
        self.goal = "Build interest in sound recording."
        self.brief = dict(goal=self.goal, as_of=DAY, question="What would add value here?",
                          deliverable="Private draft", sources=[dict(source("topic", TOPIC), id="S1"),
                                                                 dict(source("rules", RULE), id="S2")])
        self.post = dict(source="S1", rules="S2", author="forum:a", aliases=["chat:b"])
        self.reply = dict(source="S1", fit=True, allowed=True, evidence="metronome",
                          reason="Rhythms fit this open conversation.",
                          reply=DISCLOSE+" Which surface gave the clearest beat?")
        self.data = dict(posts=[self.post], exclude=[], intent="discussion")
        self.export = dict(approved=True, as_of=DAY, goal=self.goal, rooms=[room("reddit")], exclude=[])
        self.social = dict(post="A puddle. A tin roof. Same rain. Which is keeping time?",
                           platform="Short audio", path="Listeners compare rhythms.", asset="Two recordings.",
                           timing="Try after rain. Count listening completions.", source_ids=["S1"])

    def test_reply_can_join_a_story_without_a_product_match_or_pitch(self):
        for writer in ("standard", "generalist"):
            ask = Mock(return_value=dict(decisions=[self.reply]))
            row = operators.perform("community", self.brief, self.data, ask, writer=writer)
            self.assertEqual(row["work"], self.reply["reply"])
            self.assertEqual(row["source_ids"], ["S1", "S2"])
            self.assertEqual(ask.call_args.kwargs["payload"]["intent"], "discussion")
            self.assertNotIn("forum:a", str(ask.call_args))
            self.assertNotIn("invitation", ask.call_args.kwargs["instructions"])

    def test_affiliation_can_be_in_the_voice_of_a_team_member(self):
        for affiliation in ("I work on Field Notes", "I’m on the team behind Field Notes"):
            text = affiliation + " — did the rhythm change under the trees?"
            reply = dict(self.reply, reply=text)
            result = community.run(self.brief, self.data, Mock(return_value=dict(decisions=[reply])))
            self.assertEqual(result["work"], text)

    def test_discussion_still_needs_permission_disclosure_and_exclusion_checks(self):
        ask = Mock(side_effect=AssertionError)
        for change in (dict(exclude=["chat:b"]), dict(posts=[])):
            out = community.run(self.brief, dict(self.data, **change), ask)
            self.assertTrue(out["challenge"])
        for change in (dict(destination="https://audio.example"), dict(posts=[dict(self.post, links=True)])):
            with self.assertRaises(Stop):
                community.run(self.brief, dict(self.data, **change), ask)
        for change in (dict(allowed=False), dict(reply="That sounds good."),
                       dict(reply=DISCLOSE+" Visit audio.example"), dict(evidence="absent")):
            with self.assertRaises(Stop):
                community.run(self.brief, self.data, Mock(return_value=dict(decisions=[dict(self.reply, **change)])))

    def test_open_ended_room_context_never_counts_as_a_request(self):
        for platform in ("reddit", "discord"):
            result = run(dict(self.export, rooms=[room(platform)]))
            self.assertEqual(result["report"]["search"]["selected"], "all")
            self.assertNotIn("listening", result["report"])
            spec = work.prepare(result["brief"])
            copy = dict(allowed=True, rule_quote=RULE, title="Rain rhythms" if platform == "reddit" else "",
                        body=DISCLOSE+" What was the rhythm of your last walk?",
                        reason="Room conversation about rhythms.", check="Read contributions.")
            ask = Mock(side_effect=[copy, REVIEW])
            row, = work.run_jobs(spec, DAY, ask)
            self.assertFalse(row["challenge"])
            self.assertIn(copy["body"], row["work"])
            self.assertNotIn("demonstration", str(ask.call_args_list))
            for bad in (dict(rule_quote="Links welcome"), dict(body="A pitch"), dict(body=DISCLOSE+" audio.example")):
                rejected, = work.run_jobs(spec, DAY, Mock(side_effect=[dict(copy, **bad)]))
                self.assertTrue(rejected["challenge"])
            rejected, = work.run_jobs(spec, DAY, Mock(side_effect=[copy, dict(REVIEW, approved=False)]))
            self.assertFalse(rejected["artifacts"])

    def test_context_and_promotion_permission_never_grant_discussion_permission(self):
        self.assertIsNone(run(dict(self.export, exclude=["v1"]))["brief"])
        self.assertIsNone(run(dict(self.export, query="xylophone"))["brief"])
        for status in ("context", "unreviewed", "withdrawn"):
            record = room("reddit")
            record["review"]["1"]["status"] = status
            self.assertIsNone(run(dict(self.export, rooms=[record]))["brief"])
        for change in (dict(participation=False, promotion=True), dict(eligible=False), dict(links=True),
                       dict(prior_status="removed"), dict(checked_on="2026-12-13")):
            record = room("discord")
            record["placement"].update(change)
            result = run(dict(self.export, rooms=[record]))
            self.assertIsNone(result["brief"])
            self.assertEqual(result["report"]["origins"], {})

    def test_native_idea_has_no_url_or_dependency_on_an_acquisition_pattern(self):
        result = run(dict(self.export, owned_platform="Short audio", owned_intent="native"))
        job = result["brief"]["jobs"][-1]
        self.assertEqual(job["operator"], "social")
        self.assertNotIn("after", job)
        for writer in ("standard", "generalist"):
            ask = Mock(side_effect=[self.social, REVIEW])
            brief = dict(self.brief, goal=self.goal+" https://audio.example/try")
            row = operators.perform("social", brief, job["data"], ask, writer=writer)
            self.assertEqual(row["work"], self.social["post"])
            self.assertEqual(ask.call_count, 2)
            for call in ask.call_args_list:
                self.assertNotIn("destination", call.kwargs["payload"])
                self.assertNotIn("first step", call.kwargs["instructions"])

    def test_no_native_links_exports_or_implicit_trial_downgrades(self):
        for change in (dict(destination="https://audio.example"), dict(export="postiz"), dict(intent="unknown")):
            with self.assertRaises(Stop):
                social.run(self.brief, dict({"intent":"native"}, **change), Mock(side_effect=AssertionError))
        for field, link in (("post", "audio.example"), ("path", "audio．example"),
                            ("asset", "[a](other)"), ("timing", "https://audio.example")):
            ask = Mock(return_value=dict(self.social, **{field:link}))
            result = social.run(self.brief, dict(intent="native"), ask)
            self.assertTrue(result["challenge"])
            self.assertEqual([c.kwargs["stage"] for c in ask.call_args_list], ["social_draft"] * 2)
        self.assertTrue(social.run(self.brief, dict(intent="trial"), Mock(side_effect=AssertionError))["challenge"])
