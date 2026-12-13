"""Rehearse a reviewed portfolio offline. No publishing or real outcome records."""
from fractions import Fraction

from .allocation import allocate, _amounts
from .coaching import lessons
from .drill_view import render
from .evidence import digest, need
from .runner import locked, save
from .session import Session, _load, _seal
from .subscribers import decide, summarize


def previous(home, profile):
    """Read only a matching prelaunch exercise. Do not transfer fictional demand."""
    records = sorted(home.glob("*/drill.json"),key=lambda p:p.stat().st_mtime,reverse=True)
    for path in records[:10]:
        item = _load(path)
        if item["mission"] == digest(profile):
            return item["practice"]
    return {}


def stress_test(state, *, with_billing=False):
    """Default synthetic inputs vary the first eligible operation and its alternates."""
    from .simulation import cohort
    cases = {}
    eligible = [j for j in state["jobs"] if j["status"] == "Rehearsed"]
    for i, job in enumerate(eligible):
        key = job["id"]
        if i == 0:
            cases[key] = dict(status="blocked", actual=dict(cash=0, minutes=min(job["minutes"], 2)))
        else:
            cases[key] = dict(status="accepted", actual=dict(cash=job["cash"], minutes=job["minutes"]))
            if with_billing:
                cases[key]["cohort"]=cohort(state["id"]+"-"+key, renewed=i%2==0)
    return cases


def _operation(job):
    # Compare the exact action and requested access, independent of title, role or job ID.
    return digest([" ".join(s.casefold().split()) for s in (job["output"]["asset"],job["access"])])


def _validate(state, cases):
    need(state["phase"] == "prelaunch", "Only a prelaunch team can rehearse.")
    eligible = {j["id"]:j for j in state["jobs"] if j["status"]=="Rehearsed"}
    need(all(j.get("proof") and j.get("review",{}).get("verdict")=="pass"
             for j in eligible.values()), "Missing worker review.")
    need(len({_operation(j) for j in eligible.values()})==len(eligible),
         "Repeated action and access request. Combine duplicate operations before rehearsal.")
    need(isinstance(cases, dict) and set(eligible) == set(cases),
         "Provide one simulated response per rehearsed job, including standby jobs.")
    counts = {}
    for key, case in cases.items():
        need(isinstance(case,dict) and set(case) in ({"status","actual"},{"status","actual","cohort"})
             and case["status"] in ("accepted","blocked","unknown"),"Invalid simulated response.")
        cost = _amounts(case["actual"])
        cap = _amounts({k: eligible[key][k] for k in cost})
        need(all(cost[k]<=cap[k] for k in cost), "Scenario exceeds the job reservation.")
        if "cohort" in case:
            data = case["cohort"]
            need(case["status"] == "accepted" and isinstance(data,dict) and
                 set(data)=={"rows","as_of","horizon_days"}, "Only an accepted operation can have a cohort.")
            counts[key] = summarize(tag=state["id"]+"-"+key, **data)
    return counts


def _entry(job, outcome, counts):
    worker, trial = job.get("worker",{}), job.get("audition",{})
    out = job.get("output",{})
    status = outcome["status"] if outcome else ("waiting" if job["status"]=="Rehearsed" else "held")
    entry = dict(id=job["id"],title=job["title"],status=status,worker=worker.get("title"),
                 method=trial.get("winner"),scores=trial.get("scores"),skills=worker.get("skills"),
                 access=job["access"],asset=out.get("asset"),cost_per_retained=None)
    if status=="accepted" and counts:
        decision = decide(counts,outcome["actual"]["cash"])
        entry.update(counts=counts,decision=decision["decision"],next=decision["reason"],
                     cost_per_retained=decision["cost_per_retained"])
    elif status in ("blocked","accepted"):
        entry.update(decision="Resolve access" if status=="blocked" else "Verify placement",
                     next=out[status]["next_action"])
    elif status=="unknown":
        entry.update(decision="Reconcile",next="Keep the reservation. Check for a receipt before any retry.")
    elif status=="waiting":
        entry.update(decision="Stand by",next="Reconsider when both time and cash are available.")
    else:
        entry.update(decision="Hold",next=job["next"])
    return entry


def exercise(state, cases, practice=None):
    counts = _validate(state, cases)
    previous_blocks = (practice or {}).get("blocked_operations", [])
    # In a repeat exercise, try unblocked operations first. These are practice
    # priorities only. Never change a live plan based on simulated market data.
    def retry(j):
        return j["status"]=="Rehearsed" and _operation(j) in previous_blocks
    ranked = sorted(state["jobs"],key=retry)
    operations = {}

    def execute(job):
        # Immutable job and proof identify the virtual operation. No account or tool access.
        key = job["id"]
        need(key not in operations, "Repeated operation.")
        case = cases[key]
        receipt = "sim-" + digest([state["id"],key,job["proof"],case["status"]])[:12]
        operations[key] = dict(status=case["status"],actual=case["actual"],receipt=receipt)
        return operations[key]

    ledger = allocate(ranked,state["limits"],execute)
    for key,value in state["limits"].items():
        used = sum(Fraction(str(ledger[k][key])) for k in ("remaining","reserved","spent"))
        need(used==Fraction(str(value)), "Unbalanced resource ledger.")
    jobs = [_entry(j,operations.get(j["id"]),counts.get(j["id"])) for j in state["jobs"]]
    blocked = [j["id"] for j in jobs if j["status"]=="blocked"]
    moved = [e["job"] for e in ledger["events"] if e["action"]=="reassign"]
    notes = []
    if any(map(retry,ranked)):
        notes.append("Previously blocked operations went behind unblocked alternatives.")
    for j in state["jobs"]:
        key = j["id"]
        if key in blocked:
            used = operations[key]["actual"]["minutes"]
            notes.append(f'{key} used {used} of {j["minutes"]} minutes before access was denied. '
                         f'The team recovered {j["minutes"]-used} minutes.')
        if key in moved:
            notes.append(f'{key} received {j["minutes"]} minutes and ran.')
    if any(j["status"]=="unknown" for j in jobs):
        notes.append("Unconfirmed work stays reserved.")
    notes.append("All responses are simulated. No external action was taken.")
    checks = ["Cash and time balance exactly.", "No duplicate action and access pair in this run.",
              "Each activated worker passed review."]
    if moved:
        checks.append("A waiting assignment ran after capacity became available.")
    if any(j.get("counts") for j in jobs):
        checks.append("Only verified renewals without refunds or cancellations count as retained.")
    return dict(id=state["id"],summary=" ".join(notes),limits=state["limits"],
                checks=checks,jobs=jobs,**ledger)


def feedback(state, report):
    """Keep failure-handling experience apart from real acquisition evidence."""
    outcomes = {j["id"]:j["status"] for j in report["jobs"]}
    blocked = [_operation(j) for j in state["jobs"] if outcomes[j["id"]] in ("blocked","unknown")]
    return dict(simulated=True,run=state["id"],worker_lessons=lessons(state),
                blocked_operations=blocked,
                decisions=[dict(job=j["id"],role=j["worker"],status=j["status"],
                                decision=j["decision"]) for j in report["jobs"]],
                activated=[e["job"] for e in report["events"] if e["action"]=="reassign"])


def run(session, cases=None):
    """Immutable, repeatable rehearsal. Restarting never triggers duplicate work."""
    path = session.folder / "drill.json"
    target = session.folder / "Drill.html"
    with locked(session.folder):
        setup = session.current()["setup"]
        session.check_skills(setup)
        state = session.read()
        if path.exists():
            record = _load(path)
            need(record["team"] == digest(state) and
                 (cases is None or record["scenario"]==digest(cases)),
                 "Rehearsal already closed. A different scenario needs a new run.")
            report = record["report"]
        else:
            if cases is None:
                cases = stress_test(state)
            report = exercise(state,cases,setup.get("practice"))
            session.check_skills(setup)
            practice = feedback(state,report)
            for lesson in practice["worker_lessons"]:
                job = next(j for j in report["jobs"] if j["id"]==lesson["job"])
                job["lesson"] = lesson["skill_request"]
            _seal(path,dict(mission=digest(setup["profile"]),team=digest(state),
                            scenario=digest(cases),report=report,practice=practice))
        save(target,render(report))
    return target,report


def offline(root):
    """Regression check against an unconnected, fictional growth department."""
    from . import simulation
    profile = dict(simulation.profile(),phase="prelaunch")
    session = Session.new(root,profile,5,dict(cash=20,minutes=47),"Simulation")
    session.advance(callback=simulation.rehearsal)
    target, report = run(session)
    need([j["status"] for j in report["jobs"]] ==
         ["blocked","accepted","accepted","waiting","held"], "Unexpected execution order.")
    from .acquisition import verified
    need(verified(session.read()) and report["jobs"][1]["decision"]=="Verify placement"
         and not any(j.get("counts") for j in report["jobs"]), "Check acquisition readiness.")
    need(any(e["action"]=="reassign" and e["job"]=="J3" for e in report["events"]),
         "Unused capacity did not reach the standby worker.")
    return target,report
