from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import crew
from icarus import postiz, work
from icarus.evidence import Stop, read
from icarus.runner import put
from icarus.session import _load


URL = "https://listen.example/try"
CLIP = dict(id="m5", path="https://media.example/demo.mp4")
PAIRS = [("LinkedIn","linkedin"), ("Facebook","facebook"), ("X","x"),
         ("Instagram Reels","instagram"), ("TikTok","tiktok"), ("YouTube Shorts","youtube")]


class Drafts(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.jobs, self.settings = [], []
        for platform, provider in PAIRS:
            self.jobs.append(dict(operator="social", writer="generalist", question="Invite a trial",
                                  data=dict(platform=platform, destination=URL)))
            cfg = dict(integration_id="channel-"+provider, provider=provider)
            if provider in ("youtube", "instagram", "tiktok"):
                cfg.update(video=CLIP, profile_destination=URL)
                if provider != "instagram":
                    cfg.update(title="Tap to count")
            self.settings.append(cfg)

    def run_private(self, approve=True):
        app = work.Work.start(self.root, dict(goal="Try the tempo tool", jobs=self.jobs))
        batch = app.advance()
        while batch:
            replies = []
            for task in map(read, batch):
                if task["stage"] == "social_review":
                    out = dict(approved=approve, reason="Private review")
                else:
                    platform = task["payload"]["inputs"]["platform"]
                    link = URL if (platform,platform.lower()) in PAIRS[:3] else "link in profile"
                    out = dict(platform=platform, post="Try four taps. "+link, source_ids=[],
                               asset="Private production", timing="Private timing", path=URL)
                dest = self.root/task["binding"]
                put(dest, dict(binding=task["binding"], output=out))
                replies.append(dest)
            batch = app.advance(replies)
        return app

    def test_six_offline_drafts_use_original_replies_only(self):
        app = self.run_private()
        with patch("icarus.meter.Provider", side_effect=AssertionError), redirect_stdout(StringIO()):
            for n, cfg in enumerate(self.settings,1):
                put(self.root/"settings.json", cfg)
                crew.main(["--run",app.run,"postiz-draft","--job",str(n),
                           "--settings",str(self.root/"settings.json")], root=self.root)
                payload = read(next(app.folder.glob(f"postiz-{n}-*.json")))
                self.assertEqual(payload["type"],"draft")
                self.assertFalse(payload["shortLink"])
                self.assertNotIn("Private",str(payload))
                post, = payload["posts"]
                self.assertEqual(post["integration"]["id"],cfg["integration_id"])
                self.assertEqual(post["settings"]["__type"],cfg["provider"])
                body, = post["value"]
                self.assertEqual(body["image"],[CLIP] if n>3 else [])
                self.assertEqual(URL in body["content"],n<=3)
                if n==5:
                    self.assertEqual(post["settings"]["content_posting_method"],"UPLOAD")
                if n==6:
                    self.assertEqual(post["settings"]["type"],"private")

    def test_no_release_overrides_bad_media_or_cross_network_routes(self):
        app = self.run_private()
        row = _load(app.folder/"report.json")["results"][5]
        settings = self.settings[5]
        for change in (dict(type="now"), dict(provider="x"), dict(video=dict(CLIP,path="x")),
                       dict(title=""), dict(profile_destination=URL+"/elsewhere"),
                       dict(video=dict(CLIP,path=CLIP["path"]+"?x=42")),
                       dict(integration_id=""), dict(title="See another.example")):
            with self.subTest(change=change), self.assertRaises(Stop):
                postiz.package(self.jobs[5],row,dict(settings,**change),"2026-01-01")
        row["artifacts"][0]["body"] += " other.example.com"
        with self.assertRaises(Stop):
            postiz.package(self.jobs[5],row,settings,"2026-01-01")

    def test_incomplete_unapproved_or_modified_work(self):
        cfg = self.root/"settings.json"
        put(cfg,self.settings[0])
        app = work.Work.start(self.root,dict(goal="Try the tempo tool",jobs=self.jobs))
        with self.assertRaises(Stop):
            postiz.export(self.root,app.run,1,cfg)
        app = self.run_private(approve=False)
        with self.assertRaises(Stop):
            postiz.export(self.root,app.run,1,cfg)
        app = self.run_private()
        report = read(app.folder/"report.json")
        report["data"]["results"][0]["artifacts"][0]["body"] += " Changed"
        put(app.folder/"report.json",report)
        with self.assertRaises(Stop):
            postiz.export(self.root,app.run,1,cfg)

    def test_reexport_cannot_silently_switch_accounts(self):
        cfg = self.root/"settings.json"
        app = self.run_private()
        put(cfg,self.settings[0])
        first = postiz.export(self.root,app.run,1,cfg)
        self.assertEqual(first,postiz.export(self.root,app.run,1,cfg))
        put(cfg,dict(self.settings[0],integration_id="different-account"))
        with self.assertRaises(Stop):
            postiz.export(self.root,app.run,1,cfg)

    def test_caption_cannot_replace_profile_link_or_omit_feed_link(self):
        app = self.run_private()
        for n, wrong in ((0,"Link in profile"),(3,"View "+URL)):
            row = _load(app.folder/"report.json")["results"][n]
            row["artifacts"][0]["body"] = wrong
            with self.assertRaises(Stop):
                postiz.package(self.jobs[n],row,self.settings[n],"2026-01-01")
