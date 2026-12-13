"""Same visible source restrictions as the writing jobs. No customer records."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock

from icarus import work
from icarus.evidence import read

EX = Path(__file__).resolve().parents[1]/"examples"/"desk-trial.json"


class Observations(TestCase):
    def exercise(self, index, measurements):
        spec = read(EX)
        job = spec["jobs"][index]
        spec["jobs"] = [job]
        job["writer"] = "generalist"
        job["data"]["measurements"] = measurements
        self.ask = Mock(return_value=dict(finding="Private rehearsal",work="Review this opportunity.",
                                          challenge=False, source_ids=list(measurements)))
        return work.run_jobs(work.prepare(spec),"2026-12-14",self.ask)[0]

    def test_cross_posts_and_repeated_authors_are_not_independent(self):
        rows = {k:dict(theme="dry time",voice=v,origin=o) for k,v,o in
                (("S1","user-A","original"),("S2","user-B","original"),("S3","user-C","independent"))}
        result = self.exercise(0,rows)
        self.assertIn("2 distinct evidence groups",result["artifacts"][-1]["body"])
        self.assertNotIn("user-A",str(self.ask.call_args))
        rows["S3"]["voice"] = "user-B"
        result = self.exercise(0,rows)
        self.assertIn("1 distinct evidence",self.ask.call_args.kwargs["payload"]["gaps"])
        rows["S5"] = rows["S1"]
        self.assertTrue(self.exercise(0,rows)["challenge"])
        self.ask.assert_not_called()

    def test_creator_scenarios_preserve_distribution(self):
        row = self.exercise(1,dict(S5=dict(views=[600,720,690],followers=150,distribution=True,quote_usd=90),
                                   S6=dict(views=[140000],distribution=False,quote_usd=30),
                                   S7=dict(views=[2500,2700,2300],distribution=True,quote_usd=140)))
        notes = row["artifacts"][-1]["body"].splitlines()
        self.assertIn("4.60 times followers",notes[0])
        self.assertIn("USD 130.43",notes[0])
        self.assertIn("production only",notes[1])
        self.assertNotIn("USD",notes[1])
        self.assertIn("over budget",notes[2])

    def test_citation_is_not_correctness(self):
        sample = dict(S16=dict(claim="wrong",citation="unrelated"),S17=dict(claim="omitted",citation="absent"))
        result = self.exercise(5,sample)
        audit = result["artifacts"][-1]["body"]
        self.assertIn("omitted 1, wrong 1",audit)
        self.assertIn("absent 1, unrelated 1",audit)
        sample["S16"]["claim"] = "unrelated"
        self.assertTrue(self.exercise(5,sample)["challenge"])

    def test_incomplete_matching_keeps_an_interval(self):
        rows = {"S8":dict(members=2000,matched=2000,existing=1900),
                "S9":dict(members=300,matched=200,existing=80)}
        output = self.exercise(2,rows)["artifacts"][-1]["body"]
        self.assertIn("100 to 100",output)
        self.assertIn("120 to 220",output)
        rows["S9"]["matched"] = 78
        self.assertTrue(self.exercise(2,rows)["challenge"])
        self.ask.assert_not_called()
