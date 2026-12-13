from unittest import TestCase
from icarus.casting import signal
from icarus.evidence import Stop


def sample(*counts):
    return dict(source="https://example.org/creator",followers=100,
                posts=[dict(date="2026-11",views=x,url=f"https://example.org/{i}") for i,x in enumerate(counts)])


class Casting(TestCase):
    def test_one_hit_cannot_carry_a_sample(self):
        x=signal(sample(0,2,100000,4,5))
        self.assertEqual((x["n"],x["above"],x["median"]),(5,1,4))
        self.assertFalse(x["repeated"])

    def test_stress_median_and_small_samples(self):
        self.assertFalse(signal(sample(0,102,150))["repeated"])
        x=signal(sample(75,190,140,300,250))
        self.assertEqual(x["without_peak"],1.65)
        self.assertTrue(x["repeated"])
        for values in [(1,2),(20,False,40),(-1,2,4)]:
            with self.assertRaises(Stop):
                signal(sample(*values))

    def test_duplicate_reel_and_different_watch_ids(self):
        s=sample(15,12,55)
        s["posts"][0]["url"]="https://example.org/1?ref=other"
        with self.assertRaises(Stop):
            signal(s)
        for i,p in enumerate(s["posts"]):
            p["url"]=f"https://example.org/watch?v={i}"
        self.assertEqual(signal(s)["n"],3)
        s["posts"][1]["url"]="https://example.org/watch?t=5&v=0"
        with self.assertRaises(Stop):
            signal(s)
