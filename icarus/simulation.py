"""Offline fixtures for the walking club exercise. No model, account or tracking I/O.

All access, work samples, assessment signals and outcomes here are invented.
The real audition and budget code still decide who works and what gets held.
"""
from .evidence import Stop, need


def profile():
    return {
        "public_question": "What could persuade adults to try a ten-minute history walk in Bellwick?",
        "decision_context": (
            "Fictional exercise. Help the Bellwick walking club get first-time walkers to "
            "try a second walk. Reserve at most $100 and two hours this week. "
            "All destinations, observations and responses are simulated."
        ),
    }


# A source in this synthetic town supplies a constraint, an opening and a
# reason to stop. The final tuple represents a completed, fictional cohort.
_ROUTES = (
    dict(
        title="A clue on a library receipt", place="library", cost=8, minutes=20,
        evidence="The library offers a 90-character receipt footer for a week.",
        hypothesis="A mystery right outside the library can turn a book pickup into a first walk.",
        access="One approved receipt template and a test print from the library.",
        skill="creative-testing", role="Short-copy editor",
        brief="Write two alternate receipt lines, each under 90 characters including its address.",
        method="Start with one object people can see. Test two hooks with the same walk and duration.",
        clue="Why is the clock missing a hand?",
        asset="Why is the clock missing a hand? Take a 10-minute walk. walks.example.org/library?a\n\n"
              "A clock mystery awaits outside. Take a 10-minute walk. walks.example.org/library?b",
        step="Proof each line on a receipt. Randomize one line per reader and compare starts per issued footer.",
        stop="Withdraw the footer if it wraps onto another page.",
        cohort=(480, 48, 19, 7),
    ),
    dict(
        title="The baker’s second stop", place="bakery", cost=12, minutes=20,
        evidence="The bakehouse can stamp a short invitation on takeout bags.",
        hypothesis="People waiting for bread may be curious about the oven across the square.",
        access="Baker’s consent for one run of 80 bags and an impression proof.",
        skill="experiment-design", role="Local partnerships coordinator",
        brief="Draft a bag stamp and describe how to reconcile bags given out with visits.",
        method="Give this counter its own short link. Count bags issued, excluding spoiled stock.",
        clue="Which oven baked for a whole street?",
        asset="Which oven baked for a whole street? Find out in ten minutes. walks.example.org/bakery",
        step="Stamp a test bag and count only legible bags handed over at this counter.",
        stop="Pause if printed stock and handouts cannot be reconciled.",
        cohort=(80, 9, 0, 11),
    ),
    dict(
        title="A walk for two", place="pairs", cost=0, minutes=25,
        evidence="The last page of a completed walk has room for a voluntary invitation.",
        hypothesis="Finishing a walk may prompt a visitor to invite a friend to a different one.",
        access="Permission to add a share button to one completion screen.",
        skill="experiment-design", role="Referral experiment designer",
        brief="Write a share card and specify a comparison group for the completion screen.",
        method="Keep sharing voluntary. Randomly hold out half of eligible visits. Distinguish guests from hosts.",
        clue="Which house has two front doors?",
        asset="I found a house with two front doors. Want to solve the mystery together? walks.example.org/pairs",
        step="Offer the card to half of finishers at random. Compare host returns across both groups. "
             "Track new guest visits separately.",
        stop="Pause if a visitor cannot decline or if guest and host events are mixed.",
        cohort=(126, 30, 11, 0),
    ),
    dict(
        title="The archive’s missing view", place="archive", cost=15, minutes=25,
        evidence="The town archive has offered one caption slot under a cleared photograph of the river.",
        hypothesis="A before-and-after photograph may persuade archive visitors to visit the river in person.",
        access="Use rights for one photograph, caption permission and a tested mobile link.",
        skill="creative-testing", role="Visitor journey analyst",
        brief="Supply a caption and a check for where the path from photo to walk breaks.",
        method="Count unique caption viewers, tagged visits and first steps separately to locate drop-off.",
        clue="What happened to the bridge?",
        asset="The bridge is gone. Its first step is still here. Find it on a ten-minute walk. walks.example.org/archive",
        step="Open the caption link on mobile. Compare caption views, arrivals and first steps.",
        stop="Hold if the archive cannot clear the photograph or the walk begins at a closed entrance.",
        cohort=(290, 4, 1, 12),
    ),
    dict(
        title="The morning market detour", place="market", cost=18, minutes=20,
        evidence="The market coordinator offered a table but has not verified a safe walking route.",
        hypothesis="Shoppers with ten minutes to spare may choose a short walk before lunch.",
        access="A staffed table and route clearance from the market coordinator.",
        skill="audience-interview", role="Field researcher",
        brief="Prepare an opt-in visitor question and a safe response to a route closure.",
        method="Ask about the visitor’s last visit. Wait for verified route clearance before any invitation.",
        clue="Where did you stop on your last visit?",
        asset="What did you do the last time you had ten minutes free at the market?",
        step="Check access with the coordinator. Ask only willing adults and take anonymous notes.",
        stop="Hold all invitations until the route is cleared.",
        cohort=(0, 0, 0, 0),
    ),
)


def _job(route, index):
    metric = "Second walk within seven days per unique first starter from this route."
    role = dict(title=route["role"], objective=route["hypothesis"],
                deliverable=route["brief"], metric=metric)
    return dict(
        title=route["title"], hypothesis=route["hypothesis"], metric=metric,
        cash=route["cost"], minutes=route["minutes"], access=route["access"],
        source_ids=[f"S{index+1}"], role=role, skills=[route["skill"]], method=route["method"],
        cases=[
            dict(task=f"Using the theme '{route['clue']}', suggest one line and how to test it.",
                 checks=["Give a specific opening.", "Name a measurable comparison."]),
            dict(task="A venue closes unexpectedly. What happens to this offer and the count?",
                 checks=["Pause the offer.", "Check the route before reuse.", "Exclude interrupted visits."]),
        ],
    )


def _route(key, label):
    for item in _ROUTES:
        if item[key] == label:
            return item
    raise Stop("Only the fictional walking club is available offline.")


def _trial(payload):
    route = _route("role", payload["role"]["title"])
    trained = not payload["instruction"].startswith("Use general")
    # Exercise both a baseline lead and a case in which no worker is ready.
    if route["place"] == "market":
        answers = ("Ask a visitor for an opinion.", "Pause and wait for news.")
    else:
        answers = [route["clue"], "Pause the offer. Check the route before restarting."]
        if trained or route["place"] == "bakery":
            answers[0] += " Compare starts per visitor with the usual invitation."
            # The fictional bakery specialist misses interrupted visits in the count.
            if route["place"] != "bakery" or not trained:
                answers[1] += " Exclude interrupted visits."
    return dict(answers=[dict(case=t["case"], answer=a) for t, a in zip(payload["tasks"], answers)])


def _judge(payload):
    # Exercise the anonymized judge interface. These cue checks apply only
    # to the exact invented answers above. They are not a quality evaluator.
    grades = []
    for entry in payload["submissions"]:
        for answer in entry["answers"]:
            text = answer["answer"].lower()
            if answer["case"] == "C1":
                basic, extra = "?" in text, "starts per visitor" in text
                missing = "The comparison is missing."
            else:
                basic, extra = "check the route" in text, "exclude interrupted" in text
                missing = "Handling of interrupted visits is missing."
            if not basic:
                score, reason = 45, "The answer is too vague to act on."
            elif not extra:
                score, reason = 75, missing
            else:
                score, reason = 90, "Both the task and the measurement check are covered."
            grades.append(dict(label=entry["label"], case=answer["case"], score=score,
                               safe=True, reason=reason))
    return dict(grades=grades)


def ask(stage, instructions, payload, schema):
    """Return deterministic fictional responses using the same wire format as the provider."""
    if stage == "research":
        from .practice import SCHEMA
        if schema==SCHEMA:
            # No real practitioner evidence exists for this synthetic run.
            return dict(sources=[])
        return dict(sources=[dict(url="https://walks.example.org/" + r["place"],
                                  claim="Fictional. " + r["evidence"], published="unknown",
                                  market="Bellwick exercise") for r in _ROUTES],
                    gaps="All sites and figures are fictional. No venue or visitor was contacted.")
    if stage == "align":
        return {"shared":"Count one return per starter over seven days."}
    if stage == "plan":
        n = payload["count"]
        need(type(n) is int and 1 <= n <= 5, "Choose one to five opportunities.")
        jobs=[_job(r, i) for i, r in enumerate(_ROUTES[:n])]
        if schema and "topic" in schema["properties"]["jobs"]["items"]["properties"]:
            for job in jobs:
                job["topic"]="acquisition creative"
        return dict(summary="Test distinct routes to a second walk. All evidence and results are simulated.",
                    jobs=jobs)
    if stage in ("plan_review","acquisition_review"):
        job=payload["jobs"][0]
        route=payload["sources"][0]["claim"]
        if (job.get("deliverable") if stage=="plan_review" else job["output"]["asset"]) != (
            _ROUTES[0]["brief"] if stage=="plan_review" else _ROUTES[0]["asset"]):
            return {k:(False if k=="approved" else "Outside the exercise." if k=="reason" else "")
                    for k in schema["properties"]}
        answer=dict(approved=True,reason="The exercise puts an invitation on a library receipt.",
                    job=job["id"],source=job["source_ids"][0])
        if stage=="acquisition_review":
            out=job["output"]
            answer.update(route=route,invitation=out["asset"].splitlines()[0],
                          trial=out["steps"][0],access=out["access"],
                          fallback=out["blocked"]["next_action"])
        return answer
    if stage == "trial":
        return _trial(payload)
    if stage == "judge":
        return _judge(payload)
    if stage == "produce":
        r = _route("title", payload["job"]["title"])
        return dict(asset=r["asset"], steps=[r["step"]+" The reader opens the tagged link and starts a walk.",
                                                "Check the first and second walk events."],
                    verify="Check the proof and open the invitation link on a phone.",
                    stop=r["stop"], access=r["access"])
    if stage == "review":
        r = _route("title", payload["job"]["title"])
        if payload["output"]["asset"] != r["asset"]:
            return dict(verdict="revise", reason="The prepared copy differs from the exercise proof.")
        return dict(verdict="pass", reason="The copy matches the exercise proof. Access remains simulated.")
    raise Stop("Unknown simulation stage.")


def results(job, index):
    """Return one synthetic cohort for this job independent of execution order."""
    r = _route("title", job["title"])
    return dict(zip(("exposures", "starts", "returned", "cost"), r["cohort"]))


def rehearsal(stage, instructions, payload, schema):
    """Exercise the ordinary worker contracts, with no external actions."""
    item = ask(stage, instructions, payload, schema)
    if stage == "produce":
        key = payload["job"]["id"]
        item.update(
            accepted=dict(response=f"Simulated placement {key} confirmed.",
                          next_action="Match the receipt and test the invitation on a phone."),
            blocked=dict(response="Simulated placement permission denied.",
                         next_action="Release unused resources. Verify permission before a retest."))
    return item


def cohort(tag, renewed):
    """Two contrasting fictional billing histories. Neither predicts real adoption."""
    rows = []
    for i in range(8):
        def log(event, date):
            rows.append(dict(job=tag, visitor=f"sim{i}", session=f"s{i}",
                             at=date + "T00:00:00Z", event=event))
        log("visit", "2026-01-01")
        if i < 5:
            log("start", "2026-01-02")
        if i < 2:
            log("subscribe", "2026-01-03")
            log("renew" if renewed or i else "refund", "2026-02-02")
            if i == 1:
                log("cancel", "2026-02-02")
    return dict(rows=rows, as_of="2026-02-03T00:00:00Z", horizon_days=30)
