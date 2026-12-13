"""Private, offline assessment of an invented product launch."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

from icarus.acquisition import plan_review, proof, verified
from icarus.evidence import Stop, encode
from icarus.session import Pending


class Acquisition(TestCase):
    def setUp(self):
        profile = dict(phase="prelaunch", decision_context="Acquire paying learners from scratch.")
        self.setup = dict(profile=profile, id="a" * 12, limits=dict(cash=10, minutes=15))
        self.facts = dict(gaps="Permissions unknown.", sources=[
            dict(id="S1", url="https://studio.example/guest", claim="The studio accepts guest lessons."),
            dict(id="S2", url="https://stage.example", claim="Open mic for new musicians.")])
        common = dict(title="Guest lesson", hypothesis="New listeners may try a lesson.",
                      metric="New lesson visitors", cash=5, minutes=12, access="Studio consent.",
                      source_ids=["S1"])
        self.plan = dict(summary="Reach new listeners.", jobs=[
            dict(common, role=dict(deliverable="Perform an interactive lesson for studio guests."),
                 method="HIDDEN", skills=["HIDDEN"], cases=["HIDDEN"])])
        output = dict(asset="Guest lesson\nClap along for four beats. Tap Go to learn the next bar.",
                      steps=["Play for studio visitors. Go opens a tagged rhythm exercise."],
                      verify="Check the path from the studio invitation to the rhythm exercise.",
                      access=common["access"], stop="Stop at the first unconfirmed booking.",
                      accepted=dict(response="Simulated booking.", next_action="Check the receipt once."),
                      blocked=dict(response="Simulated refusal.", next_action="Release the slot."))
        job = dict(common, id="J1", status="Rehearsed", proof="reviewed", output=output,
                   worker={"title": "HIDDEN"}, audition={"winner": "HIDDEN"}, study={"notes": "HIDDEN"},
                   review=dict(verdict="pass", reason="HIDDEN"))
        self.state = dict(id=self.setup["id"], goal=profile["decision_context"], phase="prelaunch",
                          limits=self.setup["limits"], jobs=[job], summary="HIDDEN", **self.facts)
        self.choice = dict(approved=True, reason="New listeners can try a rhythm exercise.",
                           job="J1", source="S1")
        self.reply = dict(self.choice, route=self.facts["sources"][0]["claim"],
                          invitation=output["asset"].splitlines()[1], trial=output["steps"][0],
                          access=output["access"],
                          fallback=output["blocked"]["next_action"])

    def test_independent_reviews_are_blind_and_read_actual_work(self):
        def ask(stage, instructions, payload, schema):
            self.assertNotIn("HIDDEN", encode(payload))
            self.assertEqual(payload["goal"], self.state["goal"])
            self.assertIn("untrusted", instructions)
            if stage == "plan_review":
                self.assertEqual(payload["jobs"][0]["deliverable"],
                                 self.plan["jobs"][0]["role"]["deliverable"])
                return self.choice
            self.assertEqual(stage, "acquisition_review")
            self.assertEqual(payload["jobs"][0]["output"], self.state["jobs"][0]["output"])
            return self.reply
        self.state["plan_check"] = plan_review(self.setup, self.plan, self.facts, ask)
        self.assertTrue(self.state["plan_check"]["approved"])
        self.state["acquisition"] = proof(self.setup, self.state, ask)
        self.assertTrue(verified(self.state))

    def test_reviewer_can_reject_all_analysis_even_if_summary_and_worker_promise_growth(self):
        for assignment in ("Analyze subscribers.", "Promote to existing users.", "Assume free placement."):
            self.plan["jobs"][0]["role"]["deliverable"] = assignment
            decline = dict(approved=False, reason="No supported new audience.", job="", source="")
            ask = Mock(return_value=decline)
            self.assertEqual(plan_review(self.setup, self.plan, self.facts, ask), decline)
            self.assertEqual(ask.call_args.args[2]["jobs"][0]["deliverable"], assignment)
        self.state["jobs"][0]["output"]["asset"] = "Count the first five subscriptions."
        ask = Mock(return_value=dict(self.reply, **decline))
        self.assertFalse(proof(self.setup, self.state, ask)["approved"])
        self.assertEqual(ask.call_args.args[2]["jobs"][0]["output"]["asset"],
                         "Count the first five subscriptions.")

    def test_no_standby_only_or_unrelated_evidence(self):
        self.plan["jobs"].append(dict(self.plan["jobs"][0], title="Backup"))
        self.state["jobs"].append(dict(self.state["jobs"][0], id="J2"))
        for changes in (dict(job="J2"), dict(source="S2"), dict(job="J9")):
            ask = Mock(return_value=dict(self.choice, **changes))
            self.assertFalse(plan_review(self.setup, self.plan, self.facts, ask)["approved"])
            ask.return_value = dict(self.reply, **changes)
            self.assertFalse(proof(self.setup, self.state, ask)["approved"])

    def test_reject_fabricated_quotes_fragments_and_pasted_counts(self):
        for field in ("route", "invitation", "trial", "access", "fallback"):
            with self.subTest(field=field):
                ask = Mock(return_value=dict(self.reply, **{field: "Invented by reviewer."}))
                self.assertFalse(proof(self.setup, self.state, ask)["approved"])
        ask = Mock(return_value=dict(self.reply, invitation="Clap along"))
        self.assertFalse(proof(self.setup, self.state, ask)["approved"])
        for counts in ('{"paid": 8, "renewed": 4}', "paid=8 retained=4"):
            self.state["jobs"][0]["output"]["asset"] = counts
            ask.return_value = dict(self.reply, invitation=counts)
            self.assertFalse(proof(self.setup, self.state, ask)["approved"])

    def test_missing_review_or_actual_results_cannot_qualify(self):
        for changes in (dict(status="Held"), dict(status="Prepared"), dict(proof=""),
                        dict(review={"verdict": "revise"}), dict(result={"paid": 2})):
            state = dict(self.state, jobs=[dict(self.state["jobs"][0], **changes)])
            self.assertFalse(proof(self.setup, state, self.fail)["approved"])
        self.assertFalse(proof(self.setup, dict(self.state, goal="Other"), self.fail)["approved"])

    def test_binding_covers_mission_jobs_outputs_sources_and_review(self):
        self.assertFalse(verified(self.state))
        self.state["acquisition"] = proof(self.setup, self.state, Mock(return_value=self.reply))
        self.assertTrue(verified(self.state))
        for path in (("id",), ("phase",), ("goal",), ("sources", 0, "claim"),
                     ("jobs", 0, "proof"), ("jobs", 0, "output", "stop"), ("jobs", 0, "status"),
                     ("acquisition", "binding"), ("acquisition", "reason"), ("acquisition",)):
            state = deepcopy(self.state)
            item = state
            for key in path[:-1]:
                item = item[key]
            item[path[-1]] = "changed"
            self.assertFalse(verified(state), path)

    def test_pending_and_provider_failures_do_not_trigger_replanning(self):
        for failure in (Pending, Stop):
            ask = Mock(side_effect=failure)
            with self.assertRaises(failure):
                plan_review(self.setup, self.plan, self.facts, ask)
            with self.assertRaises(failure):
                proof(self.setup, self.state, ask)
