"""Fresh store packages, cropped OCR and real specialist calls with fictional replies."""
from copy import deepcopy
import json
from unittest import TestCase

from icarus import work
from icarus.evidence import Stop
from icarus.free import store


class Store(TestCase):
    def test_new_product_file_presence_vs_cited_lines_vs_matching_files(self):
        ios = {"name.txt": "Hue Atlas", "subtitle.txt": "Save a colour",
               "description.txt": "Choose a colour.", "keywords.txt": "palette,paint"}
        play = {"title.txt": "Hue Atlas", "short_description.txt": "Save a colour",
                "full_description.txt": "Choose a colour."}
        targets = [True, True, False, False, False, False, False, False]
        scores = []
        for platform, approved, change in (
            ("ios", ios, {}),
            ("play", play, {}),
            ("play", play, {"title.txt": play["short_description.txt"],
                            "short_description.txt": play["title.txt"]}),
            ("ios", ios, {"subtitle.txt": None}),
            ("ios", {**ios, "keywords.txt": "色"*34}, {}),
            ("ios", ios, {"description.txt": "Retired promise."}),
            ("play", play, {"title.txt": None}),
            ("play", {**play, "short_description.txt": "x"*81}, {}),
        ):
            files = {k: v for k, v in {**approved, **change}.items() if v is not None}
            row = dict(store=platform, locale="en-CA", files=files, reviewed=approved,
                       url="https://hue.example/approved")
            out = store.run(dict(goal="Save a first colour.", listings=[row]))
            report, = out["report"]["listings"]
            scores.append(report)
            self.assertEqual(bool(out["brief"]), report["ready"])
            if out["brief"]:
                result, = work.run_jobs(work.prepare(out["brief"]), "2026-12-14", None)
                self.assertEqual(json.loads(result["artifacts"][1]["body"]), files)
        methods = ("all_required_present", "present_and_fit", "store_check_passed", "ready")
        self.assertEqual([sum(row[key] == wanted for row, wanted in zip(scores, targets))
                          for key in methods], [3, 4, 6, 8])
        self.assertIn("102/100 UTF-8 bytes", scores[4]["checks"])
        self.assertNotIn("Retired promise", str(scores))

    def test_cropped_button_outputs_against_substring_matching(self):
        # Recorded Tesseract 5.5.0 output from eight rendered labels.
        expected = {"Start swatch": "Start swatch now", "Démarrer": "Démarrer ici",
                    "Save": "Save colour", "Try a swatch": "Create swatch"}
        results = []
        for button, changed in expected.items():
            for label in (button, changed):
                copy = dict(store.demo()["store_copy"], button=button, ocr=label+"\n")
                out = store.run(dict(goal="Check a fictional button.", store_copy=copy))
                results.append(out["report"]["store_copy"])
                self.assertEqual(bool(out["brief"]), label == button)
        self.assertEqual(sum(r["substring"] for r in results), 7)
        self.assertEqual(sum(r["exact_button"] for r in results), 4)

    def test_only_matching_locale_reaches_writer_and_changed_outputs_are_held(self):
        data = store.demo()
        out = store.run(deepcopy(data))
        spec = work.prepare(out["brief"])
        self.assertEqual(out, store.run(data))
        self.assertNotIn("swatch.example/play", str(spec))
        self.assertEqual(out["report"]["listings"][1]["changed_files"],
                         ["short_description.txt", "title.txt"])
        copy = dict(app_name="Swatch Desk", subtitle="Count rows as you knit",
                    screenshot_a="One tap per row", screenshot_b="Which row was I on?",
                    measurement="First counted rows per visitor")
        locale = dict(invitation=data["localization"]["invitation"], button="Démarrer",
                      native_review="Check the button in the French build.")

        def answer(stage, payload, **_):
            writing = stage == "store_copy_specialist"
            ids = [s["id"] for s in payload["sources"]]
            self.assertEqual(ids, ["S2", "S1"] if writing else ["S3"])
            return dict(finding="Private test.", challenge=False, source_ids=ids, work="Draft.",
                        pieces=copy if writing else locale)

        rows = work.run_jobs(spec, "2026-12-14", answer)
        self.assertEqual([r["operator"] for r in rows], ["store_check", "store_copy", "localization"])
        self.assertFalse(any(r["challenge"] for r in rows))
        copy["screenshot_b"] = copy["screenshot_a"]
        locale["invitation"] = "Comptez vos rangs."
        rows = work.run_jobs(spec, "2026-12-14", answer)
        self.assertEqual([r["challenge"] for r in rows], [False, True, True])

    def test_holds_are_independent_and_keep_unusable_copy_out(self):
        data = store.demo()
        data["supported_locales"]["ios"] = ["en-CA"]
        data["store_copy"]["ocr"] = "Start swatch now"
        data["localization"]["ocr"] = "De\u0301marrer\r\n"
        only = store.run(data)["brief"]
        self.assertEqual([j["operator"] for j in only["jobs"]], ["localization"])
        self.assertEqual(only["jobs"][0]["data"]["source_ids"], ["S1"])
        for change in (dict(ocr=""), dict(ocr="Démarrer\nAutre"), dict(limit=8),
                       dict(invitation="Essai"), dict(invitation="{project} {project}"),
                       dict(original="%s %d", invitation="%d %s"),
                       dict(original="{item, plural, one{row}}")):
            out = store.run(dict(goal=data["goal"], localization=dict(data["localization"], **change)))
            self.assertIsNone(out["brief"])
            self.assertTrue(out["report"]["localization"]["holds"])

    def test_malformed_title_blocks_only_its_own_locale(self):
        data = store.demo()
        data["listings"][1]["files"]["title.txt"] = "Broken\r\ntitle"
        result = store.run(data)
        good, bad = result["report"]["listings"]
        self.assertTrue(good["ready"])
        self.assertFalse(bad["ready"])
        self.assertIn("control characters", bad["checks"])
        self.assertNotIn("Broken", str(result["brief"]))

    def test_refuse_unauthorized_inputs_and_broken_records(self):
        data = store.demo()
        row = data["listings"][0]
        for record in (dict(data, publish=True), dict(data, listings=[row, row]),
                       dict(data, supported_locales={"ios": ["../en"]}),
                       dict(data, store_copy=dict(data["store_copy"], button="user@example.com")),
                       dict(data, localization=dict(data["localization"], limit=True)),
                       dict(data, localization=dict(data["localization"], url="https://[bad")),
                       dict(data, listings=[dict(row, url="https://store.example/x?key=1")]),
                       dict(data, listings=[dict(row, files={"../name.txt": "bad"})]),
                       dict(data, listings=[dict(row, reviewed={"demo_user.txt": "bad"})])):
            with self.assertRaises(Stop):
                store.run(record)
