"""Private specialist work and the boundary around optional learning."""
from unittest import TestCase
from unittest.mock import Mock

from icarus import expert, practice
from icarus.evidence import Stop, encode

if __package__:
    from .test_practice import DAY, TOPIC, decision, evidence
else:
    from test_practice import DAY, TOPIC, decision, evidence


class Specialist(TestCase):
    def setUp(self):
        source = dict(id="R1", url="https://example.org/rules", claim="One line allowed.")
        self.brief = dict(goal="Private goal", sources=[source], gaps="Length unknown.",
                          remaining=dict(cash=0, minutes=10), history=[dict(move="Two lines")])
        self.job = dict(role="Private specialist", question="Will both lines fit?",
                        deliverable="A correction", learn=False, topic=TOPIC)
        self.reply = dict(finding="Only one line fits.", challenge=True,
                          work="Keep the first line and drop the second.", source_ids=["R1"])

    def test_single_private_contribution_can_challenge_the_assignment(self):
        ask = Mock(return_value=self.reply)
        job = dict(self.job, topic="")
        result = expert.consult(ask, dict(self.brief, unrelated="Omit me", topics=[]), job, DAY)
        ask.assert_called_once()
        task = ask.call_args.kwargs
        self.assertEqual(task["stage"], "specialist")
        self.assertEqual(task["payload"], dict(self.brief, assignment=job))
        self.assertEqual(result, dict(self.reply, role=self.job["role"], instruction="",
                                      evidence=[], reason=""))
        task["payload"]["sources"].clear()
        self.assertEqual(len(self.brief["sources"]), 1)

    def test_only_the_public_topic_is_searched_and_provenance_stays_attached(self):
        job = dict(self.job, learn=True)
        ask = Mock(side_effect=[evidence(), decision(), dict(self.reply, challenge=False)])
        result = expert.consult(ask, self.brief, job, DAY)
        search, study, work = [call.kwargs for call in ask.call_args_list]
        self.assertEqual(search, practice.research(TOPIC, DAY))
        self.assertEqual(study["stage"], "synthesize")
        self.assertEqual(study["payload"]["target"]["role"]["objective"], job["question"])
        self.assertEqual(work["stage"], "specialist")
        self.assertEqual(work["payload"]["practice"]["instruction"], decision()["instruction"])
        self.assertFalse(result["challenge"])
        self.assertEqual(result["source_ids"], ["R1"])
        self.assertEqual(result["instruction"], decision()["instruction"])
        for source, row in zip(practice.validate_sources(evidence()), result["evidence"], strict=True):
            self.assertEqual({k: row[k] for k in source}, source)
            self.assertTrue(row["selected"] and row["credible"])
            self.assertNotIn(row["url"], encode(work))
        encode(result)

    def test_insufficient_support_keeps_individual_lessons_and_dissent(self):
        method = dict(decision(), source_ids=[], instruction="", reason="One independent test.")
        method["verdicts"][1].update(credible=False, verdict="Same trial as S1.")
        method["verdicts"].reverse()
        ask = Mock(side_effect=[evidence(), method, self.reply])
        result = expert.consult(ask, self.brief, dict(self.job, learn=True), DAY)
        self.assertEqual(result["reason"], method["reason"])
        self.assertEqual(result["instruction"], "")
        first, second = result["evidence"]
        self.assertTrue(first["credible"])
        self.assertFalse(first["selected"] or second["selected"] or second["credible"])
        self.assertEqual(second["verdict"], "Same trial as S1.")
        lessons = ask.call_args.kwargs["payload"]["practice"]["lessons"]
        self.assertEqual(lessons[0]["limitation"], first["limitation"])
        self.assertEqual(lessons[1]["verdict"], second["verdict"])

    def test_no_practitioner_evidence_still_allows_work_from_the_brief(self):
        ask = Mock(side_effect=[dict(sources=[]), self.reply])
        result = expert.consult(ask, self.brief, dict(self.job, learn=True), DAY)
        self.assertEqual([c.kwargs["stage"] for c in ask.call_args_list], ["research", "specialist"])
        self.assertEqual(result["evidence"], [])
        self.assertTrue(result["reason"])
        self.assertEqual(result["work"], self.reply["work"])

    def test_reject_unsafe_context_or_invalid_assignment_before_any_call(self):
        job = dict(self.job, learn=True)
        ask = Mock()
        for change in (dict(topic=TOPIC + " private"), dict(learn=1), dict(role=""),
                       dict(question=" "), dict(deliverable=""), dict(extra=True)):
            with self.subTest(change=change), self.assertRaises(Stop):
                expert.consult(ask, self.brief, dict(job, **change), DAY)
        with self.assertRaises(Stop):
            expert.consult(ask, dict(self.brief, goal="sk-" + "x" * 22), job, DAY)
        with self.assertRaises(Stop):
            expert.consult(ask, dict(self.brief, topics=[]), job, DAY)
        ask.assert_not_called()

    def test_reject_invented_citations_and_unusable_or_unbounded_replies(self):
        for change in (dict(source_ids=["S1"]), dict(source_ids=["R1", "R1"]), dict(challenge=1),
                       dict(work=" "), dict(work="x" * 1201), dict(finding=""), dict(finding="x" * 801),
                       dict(work="sk-" + "x" * 22), dict(role="Impersonation")):
            ask = Mock(return_value=dict(self.reply, **change))
            with self.subTest(change=change), self.assertRaises(Stop):
                expert.consult(ask, self.brief, self.job, DAY)
