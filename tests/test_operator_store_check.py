import json
from unittest import TestCase
from unittest.mock import patch

from icarus import operators
from icarus.evidence import Stop
from icarus.operators import store_check


IOS = dict(store="ios", locale="en-US", source_ids=["S1"], name="Pulse Desk",
           subtitle="Find a steady beat", keywords="rhythm,music practice",
           description="Tap four times.\nHear the click.")
PLAY = dict(store="play", locale="es-ES", source_ids=["S2"], name="Pulse Desk",
            short_description="Marca el ritmo con cuatro toques.",
            description="Toca cuatro veces para escuchar el pulso.")


def evidence(row):
    sid, = row["source_ids"]
    claim = "\n".join(v for k, v in row.items() if k not in ("store", "locale", "source_ids"))
    return dict(id=sid, claim=claim, url="https://music.example/"+sid)


class Stores(TestCase):
    def check(self, *rows, sources=None):
        if sources is None:
            sources = [evidence(row) for row in rows]
        with patch.dict(operators.TEAM, store_check=store_check):
            return operators.perform("store_check", dict(sources=sources, question="Check before release"),
                                     dict(listings=list(rows)), lambda **_: self.fail("Unexpected model call"))

    def test_locale_unavailable_in_account_does_not_suppress_valid_package(self):
        job = dict(listings=[IOS,PLAY],supported_locales={"ios":["en-US"],"play":["es-MX"]})
        row = store_check.run(dict(sources=[evidence(IOS),evidence(PLAY)]),job,None)
        self.assertTrue(row["challenge"])
        self.assertIn("Locale absent",str(row["artifacts"]))
        packages = [a["title"] for a in row["artifacts"] if "text draft" in a["title"]]
        self.assertEqual(packages,["ios / en-US · private text draft"])

    def test_word_warnings_are_local_and_preserve_original_copy(self):
        a = dict(IOS,keywords="Ｐulse Desk,beat loop,beat timer")
        b = dict(IOS,locale="en-GB",source_ids=["S2"],keywords="pulsewave,beat timer")
        out = self.check(a,b)
        self.assertFalse(out["challenge"])
        notes, original, other, _ = out["artifacts"]
        self.assertIn("beat, desk, pulse",notes["body"])
        self.assertNotIn("repeated words",other["body"])
        self.assertEqual(json.loads(original["body"])["keywords.txt"],a["keywords"])

    def test_localized_filename_maps_and_no_mutation(self):
        out = self.check(IOS, PLAY)
        self.assertFalse(out["challenge"])
        self.assertEqual(out["source_ids"], ["S1", "S2"])
        ios, play = [json.loads(z["body"]) for z in out["artifacts"] if "draft" in z["title"]]
        self.assertEqual(ios["description.txt"], IOS["description"])
        self.assertEqual(play["title.txt"], PLAY["name"])
        self.assertEqual(play["full_description.txt"], PLAY["description"])
        self.assertNotIn("keywords.txt", play)
        self.assertNotIn("title", PLAY)

    def test_byte_only_overflow_against_character_only_rule(self):
        text = "音" * 34
        self.assertLess(len(text), 100)
        result = self.check(dict(IOS, keywords=text))
        self.assertTrue(result["challenge"])
        self.assertIn("102/100 UTF-8 bytes", str(result))
        self.assertNotIn(text, str(result))
        self.assertIn("App Store Connect", str(result))
        self.assertFalse(self.check(dict(IOS, keywords="é"*50))["challenge"])
        self.assertFalse(self.check(dict(PLAY, short_description="音"*80))["challenge"])

    def test_cross_store_limits_and_missing_fields(self):
        for base, field, count in [(IOS,"name",30), (IOS,"subtitle",30), (IOS,"description",4000),
                                   (IOS,"promotional_text",170), (IOS,"keywords",100),
                                   (PLAY,"short_description",80), (PLAY,"description",4000)]:
            with self.subTest(field=field,store=base["store"]):
                self.assertFalse(self.check(dict(base, **{field:"a"*count}))["challenge"])
                self.assertTrue(self.check(dict(base, **{field:"a"*(count+1)}))["challenge"])
        self.assertTrue(self.check(dict(IOS,name="a"))["challenge"])
        self.assertTrue(self.check(dict(PLAY,short_description=""))["challenge"])
        self.assertTrue(self.check()["challenge"])
        with self.assertRaises(Stop):
            self.check(dict(PLAY,keywords="music"))

    def test_warnings_and_unreviewed_claims_block_copy(self):
        for keywords in ("song,Song", "song, music", "one,,two", "go", "café,cafe\u0301"):
            self.assertTrue(self.check(dict(IOS,keywords=keywords))["challenge"])
        for wording in ("#1 beat", "No Ads", "Best of Play", "Ｆｒｅｅ"):
            self.assertTrue(self.check(dict(PLAY,name=wording))["challenge"])
        out = self.check(dict(IOS,description="Instant awards"), PLAY,
                         sources=[evidence(IOS), evidence(PLAY)])
        self.assertTrue(out["challenge"])
        self.assertNotIn("Instant awards", str(out))
        self.assertIn("1/2", out["finding"])
        self.assertIn("es-ES · private text draft", str(out))
        self.assertNotIn("en-US · private text draft", str(out))

    def test_disallow_substrings_and_missing_or_excluded_evidence(self):
        self.assertTrue(self.check(dict(IOS,description="Tap four"),sources=[evidence(IOS)])["challenge"])
        self.assertTrue(self.check(dict(IOS,source_ids=[]),sources=[])["challenge"])
        for source in ([], [dict(evidence(IOS),url="https://excluded.invalid/S1")]):
            with self.assertRaises(Stop):
                self.check(IOS,sources=source)

    def test_reject_aliases_bad_shapes_and_extra_permissions(self):
        with self.assertRaises(Stop):
            self.check(IOS,dict(IOS,locale="EN-us"),sources=[evidence(IOS)])
        for row in (dict(IOS,locale="../en-US"), dict(IOS,store="apple"),
                    dict(IOS,publish=True), dict(IOS,source_ids="S1"), dict(IOS,source_ids=[{}])):
            with self.assertRaises(Stop):
                self.check(row,sources=[evidence(IOS)])
