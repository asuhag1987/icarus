import unittest
from datetime import date, timedelta

from icarus import work
from icarus.evidence import Stop
from icarus.operators import paid


BRIEF = dict(goal="Find new listeners for a music practice app",
             question="How to get first uses?", deliverable="One ad for review",
             as_of="2026-03-18T12:16:00Z", remaining=dict(cash=40, minutes=60),
             sources=[dict(id="S1", url="https://example.org/terms", claim="The feed permits ads.")])
SETUP = dict(destination="https://example.org/try", platform="Test feed")
DRAFT = dict(platform="Test feed", settings="Adults in one music feed. Optimise for first practice.",
             headline="Can you hear the wrong note?", copy="Try the ear training exercise.",
             call_to_action="Start the exercise", reason="The audience is a fit hypothesis.",
             access="Check the placement and obtain permission.", stop="Check after day 4. Stop on no starts.",
             production="Show the actual note exercise. Crop to square and place the headline above it.",
             attribution="Use source note-A. Check one unique completed first exercise per new account.",
             reversal="Pause the ad.", source_ids=["S1"], days=4, daily_cents=1000, setup_minutes=15,
             checkpoint_day=2, minimum_starts=3)
HOLD = dict(DRAFT, daily_cents=0, checkpoint_day=0, minimum_starts=0)


def rows():
    return [dict(date=(date(2026, 3, 18)-timedelta(days=i)).isoformat(),
                 spend_usd=8, starts=2 if i<=7 else 1) for i in range(1,15)]


class Paid(unittest.TestCase):
    def test_cold_start_caps_and_exports(self):
        def ask(stage, instructions, payload, schema):
            self.assertEqual(stage,"paid_campaign")
            self.assertTrue(payload["conditions"]["cold_start"])
            self.assertEqual(payload["conditions"]["max_total_cents"],4000)
            return DRAFT
        out = paid.run(BRIEF, SETUP, ask)
        self.assertIn("USD 40.00",out["work"])
        self.assertIn(SETUP["destination"],out["artifacts"][0]["body"])
        self.assertIn(DRAFT["reversal"],out["artifacts"][1]["body"])
        self.assertFalse(out["challenge"])

    def test_in_flight_stop_and_setup(self):
        out = paid.run(BRIEF, SETUP, lambda **_:DRAFT)
        self.assertTrue(out["work"].startswith("PROPOSED"))
        self.assertIn("Initial USD 20.00. Conditional USD 20.00",out["work"])
        self.assertIn("day 2",out["work"])
        self.assertIn("at least 3 verified new first uses. Stop below",out["work"])
        for key in ("production", "attribution"):
            self.assertIn(DRAFT[key],out["artifacts"][2]["body"])
            self.assertNotIn(DRAFT[key],out["artifacts"][0]["body"])
        for change in (dict(setup_minutes=61),dict(setup_minutes=0),dict(checkpoint_day=4),
                       dict(minimum_starts=0),dict(daily_cents=0),dict(production=" ")):
            with self.subTest(change=change), self.assertRaises(Stop):
                paid.run(BRIEF,SETUP,lambda **_:dict(DRAFT,**change))

    def test_single_day_splits_at_half_and_preserves_cents(self):
        out = paid.run(BRIEF,SETUP,lambda **_:dict(DRAFT,days=1,checkpoint_day=1,daily_cents=999))
        self.assertIn("Initial USD 4.99. Conditional USD 5.00",out["work"])

    def test_hold_when_no_setup_time(self):
        brief = dict(BRIEF,remaining=dict(cash=40,minutes=0))
        out = paid.run(brief,SETUP,lambda **_:dict(HOLD,setup_minutes=0))
        self.assertTrue(out["work"].startswith("HOLD"))
        self.assertIn("Do not launch",out["work"])

    def test_zero_or_missing_allocation_still_produces_private_creative(self):
        for cash in (0, None):
            brief = dict(BRIEF,remaining=dict(cash=cash,minutes=40))
            out = paid.run(brief,{},lambda **_:HOLD)
            self.assertTrue(out["challenge"])
            self.assertIn("destination",out["work"])
            self.assertIn("allocation",out["work"])
            with self.assertRaises(Stop):
                paid.run(brief,{},lambda **_:DRAFT)

    def test_unknown_citation_bad_link_platform_and_overspend_rejected(self):
        for change in (dict(daily_cents=1001),dict(days=0),dict(days=5),dict(days=True),
                       dict(source_ids=["S2"]),dict(copy="https://example.org/wrong"),
                       dict(platform="Other feed")):
            with self.subTest(change=change), self.assertRaises(Stop):
                paid.run(BRIEF, SETUP, lambda **_:dict(DRAFT,**change))

    def test_coverage_and_cost_direction(self):
        data = dict(SETUP,daily=rows(),daily_cap_usd=8,
                    expansion=dict(min_weekly_starts=7, comparable=True, mature=True, max_daily_usd=10))
        def ask(**task):
            terms = task["payload"]["conditions"]
            self.assertEqual(terms["current"]["cost_per_start_usd"],"4.000000")
            self.assertEqual(terms["relative_cost_change"],"-0.5")
            self.assertTrue(terms["expansion_candidate"])
            return DRAFT
        paid.run(BRIEF,data,ask)
        under = [dict(r,spend_usd=5) for r in rows()]
        worse = [dict(r,starts=3-r["starts"]) for r in rows()]
        for records in (rows()[1:],under,worse,[dict(rows()[0],starts=None)]+rows()[1:],
                        [dict(r,starts=0) for r in rows()]):
            with self.subTest(records=records), self.assertRaises(Stop):
                paid.run(BRIEF,dict(data,daily=records),lambda **_:DRAFT)
        res = paid.run(BRIEF, dict(SETUP,daily=rows()), lambda **_:HOLD)
        self.assertIn("existing daily cap",res["work"])

    def test_predeclared_evidence_and_explicit_maximum_for_increase(self):
        policy = dict(min_weekly_starts=7, comparable=True, mature=True, max_daily_usd=10)
        setup = dict(SETUP, daily=rows(), daily_cap_usd=8)
        sparse = [dict(r,starts=int(i in (0,7))) for i,r in enumerate(rows())]
        for change in ({},dict(expansion=dict(policy,comparable=False)),
                       dict(expansion=dict(policy,mature=False)),dict(expansion=policy,daily=sparse)):
            terms = paid._terms(dict(setup,**change),BRIEF)
            self.assertFalse(terms["expansion_candidate"])
            self.assertEqual(terms["max_daily_cents"],800)
        self.assertEqual(paid._terms(dict(setup,expansion=policy), BRIEF)["max_daily_cents"],1000)
        self.assertEqual(paid._terms(setup,BRIEF,edition=1)["max_daily_cents"],4000)

    def test_an_improvement_can_still_miss_the_business_limit(self):
        policy = dict(min_weekly_starts=7, comparable=True, mature=True, max_daily_usd=10)
        setup = dict(SETUP, daily=rows(), daily_cap_usd=8, expansion=policy)
        for target,expected in ((8,1000),(7.99,800),(3.99,800)):
            policy["max_cost_per_start_usd"] = target
            terms = paid._terms(setup, BRIEF)
            self.assertEqual(terms["max_daily_cents"],expected)
        policy["max_cost_per_start_usd"] = 0
        with self.assertRaises(Stop):
            paid._terms(setup,BRIEF)

    def test_stop_fields_cannot_conflict_with_calculated_gate(self):
        row = paid.run(BRIEF,SETUP,lambda **_:DRAFT)
        settings = row["artifacts"][1]["body"]
        self.assertIn("end of day 2",settings)
        self.assertNotIn("Check after day 4",settings)

    def test_same_blended_totals_can_require_opposite_cap_decisions(self):
        def totals(spend_a, starts_a, spend_b, starts_b):
            return dict(A=dict(spend_usd=spend_a, starts=starts_a),
                        B=dict(spend_usd=spend_b, starts=starts_b))
        initial = totals(140,70,560,140)
        shifted, improved = totals(560,224,140,28), totals(140,84,560,168)
        data = dict(SETUP, daily_cap_usd=100,
                    daily=[dict(r, spend_usd=100, starts=36 if i<7 else 30)
                           for i,r in enumerate(rows())],
                    expansion=dict(mature=True, comparable=True, min_weekly_starts=100,
                                   max_daily_usd=120))
        mix = dict(metric="cost_per_start", before=initial, comparable=True, complete=True)
        received = []
        def exercise(after, rate=10000):
            job = dict(operator="paid",question="Review the campaign.",
                       data=dict(data, mix=dict(mix,after=after)) if after else data)
            spec = work.prepare(dict(goal=BRIEF["goal"],cash=500,minutes=60,jobs=[job]))
            def ask(stage, payload, instructions, **_):
                self.assertNotIn("mix", payload["setup"])
                received.append((instructions, payload["conditions"]))
                return dict(DRAFT,daily_cents=rate,source_ids=[])
            return work.run_jobs(spec,BRIEF["as_of"],ask)[0]
        baseline = exercise(None,12000)
        drift = exercise(shifted)
        gain = exercise(improved,12000)
        self.assertEqual(baseline["writer"],"generalist")
        self.assertEqual(len(set(i for i,_ in received)),1)
        self.assertEqual([c["max_daily_cents"] for _,c in received],[12000,10000,12000])
        self.assertFalse(any(r["challenge"] for r in (baseline,drift,gain)))
        self.assertIn("USD 4.17",drift["artifacts"][1]["body"])
        self.assertIn("No increase",drift["artifacts"][1]["body"])
        self.assertIn("USD 2.78",gain["artifacts"][1]["body"])
        self.assertTrue(exercise(shifted,12000)["challenge"])
        received.clear()
        for bad in (totals(560,224,140,29), totals(560,224,140.01,28),
                    totals(560,224,0,28), dict(A=dict(spend_usd=700,starts=252))):
            self.assertTrue(exercise(bad)["challenge"])
        self.assertEqual(received,[])

    def test_bad_inputs_never_reach_model(self):
        for invalid in (dict(currency="EUR"),dict(destination="http://example.org"),
                        dict(daily=rows()[:1]*2),dict(daily=[dict(rows()[0],starts=-3)]),
                        dict(daily=[dict(rows()[0],date="2026-03-18")]),dict(daily_cap_usd=.001)):
            with self.subTest(invalid=invalid), self.assertRaises(Stop):
                paid.run(BRIEF,invalid,lambda **_: self.fail("Unexpected request"))
