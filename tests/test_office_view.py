"""The founder can review a request offline without acting on it."""
import json
from html.parser import HTMLParser
from unittest import TestCase
from urllib.parse import unquote

from icarus.office_view import render


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src", "action"):
                self.links.append(value)


class OfficeView(TestCase):
    def setUp(self):
        self.request = dict(kind="decision", title="Proposed work", experiment="Trial",
                            route="Delivery route", access="Access needed", amount=7.25,
                            asset='<script src="https://example.org/"></script>\nLine two',
                            path="First use", signal="Observed starts", reason="Fast test",
                            alternative="Another route", binding='x"&<>')
        self.state = dict(goal="Objective", run="abc", stage="Awaiting review", mode="prelaunch",
                          recommendation="First move", budget=dict(ceiling=None, spent=0, held=1.5),
                          history=[], request=self.request)

    def test_decision_is_only_an_offline_example(self):
        html = render(self.state)
        for expected in ("Prelaunch rehearsal", "Unspecified", "$7.25", "$0.00", "$1.50",
                         "Another route", "First use", "Observed starts", "&lt;script"):
            self.assertIn(expected, html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<form", html)
        link, = Links(html).links
        self.assertTrue(link.startswith("data:application/json;"))
        self.assertEqual(json.loads(unquote(link.split(",", 1)[1])),
                         dict(binding=self.request["binding"], output=dict(verdict="decline", detail="...")))

    def test_awaiting_observation_is_not_a_second_decision(self):
        self.request["kind"] = "receipt"
        self.state["mode"] = "live"
        html = render(self.state)
        self.assertIn("Awaiting independent evidence", html)
        self.assertNotIn("simulated", html)
        self.assertNotIn("decline", html)
        self.assertFalse(Links(html).links)

    def test_idle_and_prior_history(self):
        self.state["request"] = None
        self.state["budget"]["ceiling"] = 0
        entry = dict(title="Earlier action", role="Worker", action="Review", reason="R",
                     work="A & B", result="Permission refused")
        self.state["history"] = [entry, dict(entry, title="Latest action")]
        html = render(self.state)
        self.assertIn("No founder request pending", html)
        self.assertIn("A &amp; B", html)
        self.assertIn("Permission refused", html)
        self.assertNotIn("Unspecified", html)
        self.assertLess(html.index("Latest action"), html.index("Earlier action"))
        self.assertFalse(Links(html).links)
