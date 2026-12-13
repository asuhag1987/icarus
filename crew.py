"""Operate a private growth team or exercise it with a fictional offline run."""
import argparse
import sys
from pathlib import Path

from icarus.dispatch import Dispatch, RESULTS
from icarus.evidence import Stop, encode, need, read
from icarus.provider import Provider
from icarus.runner import put, locked
from icarus.session import Session

ROOT = Path(__file__).resolve().parent


def arguments():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("workers",help="List available operators and upstream sources.")
    draft=sub.add_parser("postiz-draft",help="Write a local draft file for a reviewed social assignment.")
    draft.add_argument("--job",type=int,required=True)
    draft.add_argument("--settings",type=Path,required=True)
    work=sub.add_parser("work",help="Assign draft-only work directly without a strategy meeting.")
    work.add_argument("brief",type=Path,nargs="?")
    work.add_argument("--rooms-demo",action="store_true",help="Replay fictional Reddit and Discord placements.")
    work.add_argument("--demo",action="store_true",help="Replay a fictional assignment offline.")
    work.add_argument("--answers",nargs="+",default=[])
    work.add_argument("--model",default="")
    work.add_argument("--allow-calls",type=int,default=0)
    for command in ("demo","start","live"):
        cmd=sub.add_parser(command)
        cmd.add_argument("--count",type=int,choices=range(1,6))
        cmd.add_argument("--cash",type=float,default=100 if command=="demo" else None)
        cmd.add_argument("--minutes",type=int,default=120 if command=="demo" else None)
        if command!="demo":
            cmd.add_argument("--mission",type=Path)
            cmd.add_argument("--public-product",help="Start a prelaunch team from a short public product description. Sent to public research.")
            cmd.add_argument("--operate",action="store_true",help="Carry the reviewed monthly decision through staffing, work and founder decisions.")
            cmd.add_argument("--assume-live",action="store_true",
                             help="Let the Head research and propose a month of growth. Planning only.")
            cmd.add_argument("--fixed-study",action="store_true",help="Legacy seven-day comparison.")
            cmd.add_argument("--solo",action="store_true",help="Let the lead choose all public questions without independent discovery.")
            cmd.add_argument("--notes",type=Path,help="Dated hypotheses for the private monthly decision.")
            cmd.add_argument("--questions",type=int,help="Public question ceiling for launch planning.")
            cmd.add_argument("--turns",type=int,help="Maximum prelaunch decisions, including revisions.")
            cmd.add_argument("--evidence",type=Path,help="Use supplied research only, without web calls.")
            cmd.add_argument("--inputs",type=Path,help="Private operator inputs keyed by ID. Use with --operate and --evidence.")
        if command=="live":
            cmd.add_argument("--model",required=True)
            cmd.add_argument("--allow-calls",type=int,required=True)
    q = sub.add_parser("qualify",help="Compare new worker methods on an isolated test service.")
    q.add_argument("--analytics",action="store_true",help="Explicitly run the optional analytics lab.")
    q.add_argument("--answers",type=Path,nargs="+",default=[])
    q.add_argument("--model")
    q.add_argument("--allow-calls",type=int)
    exercise = sub.add_parser("drill",help="Rehearse a blocked route and reassign unused resources.")
    exercise.add_argument("--current",action="store_true",help="Exercise the current prelaunch team.")
    exercise.add_argument("--scenario",type=Path,help="A local set of synthetic responses.")
    sub.add_parser("reply").add_argument("files",nargs="+")
    sub.add_parser("observe",help="Supply an independent private observation.").add_argument("file",type=Path)
    decision=sub.add_parser("decision",help="Record the founder's response to one exact action.")
    decision.add_argument("binding")
    decision.add_argument("verdict",choices=("approve","decline"))
    decision.add_argument("--detail",required=True)
    sub.add_parser("claim",help="Claim one approved operating job for a connected executor.").add_argument("binding")
    sub.add_parser("status")
    sub.add_parser("report")
    sub.add_parser("pending")
    for name in ("preview","send","reserve","receipt","result","measure"):
        cmd=sub.add_parser(name)
        cmd.add_argument("job")
        if name in ("preview","send","reserve"):
            cmd.add_argument("--sender",required=True)
            if name=="preview":
                cmd.add_argument("--route",choices=("host","smtp"),default="host")
            if name=="reserve":
                cmd.add_argument("--approved",required=True)
        elif name=="receipt":
            cmd.add_argument("reference")
            cmd.add_argument("--at",required=True)
        elif name=="result":
            cmd.add_argument("outcome",choices=RESULTS)
            cmd.add_argument("--note",required=True)
            cmd.add_argument("--at",required=True)
        else:
            cmd.add_argument("file",type=Path)
            cmd.add_argument("--record",action="store_true",help="Record a verified real cohort.")
    p.add_argument("--run",help="Earlier private run ID for reporting and observations.")
    return p


def progress(session,files):
    print("Run",session.run)
    if files:
        print("Pending independent requests")
        print(*files,sep="\n")
    else:
        report=session.report()
        print(report)
        for j in session.read()["jobs"]:
            print(j["id"],j["status"],j.get("audition",{}).get("winner") or "—",j["title"])


def adaptive(session,args):
    from icarus import lead
    from icarus.session import _load
    cmd=args.command
    strategy="strategy" in session.current()["setup"]["adaptive"]
    if cmd=="claim":
        from icarus.office import claim
        print(encode(claim(session,args.binding)))
        return
    if cmd in ("report","status","qualify"):
        need(cmd!="qualify" or not (args.analytics or args.model or args.answers or args.allow_calls),
             "Select a fixed legacy study for analytics.")
        session.check_mission(session.current()["setup"])
        state=_load(session.folder/"lead.json")
        if cmd=="report":
            lead.report(session,state)
        if cmd=="qualify":
            state=lead.verify_run(session)
            print("Verified team decisions, work and independent inputs." if "work" in state else
                  "Verified planning record. No market results." if strategy else
                  "Verified replay. Simulated observations only.")
        files=sorted((session.folder/"requests").glob("*.json"))
    else:
        need(cmd in ("start","live","pending","reply","observe","decision"),
             "This is a private decision exercise. No delivery or measurement.")
        observation=read(args.file) if cmd=="observe" else None
        if cmd=="decision":
            need(session.current()["setup"]["adaptive"].get("operate"),"Start a team with --operate.")
            observation=dict(binding=args.binding,output=dict(verdict=args.verdict,detail=args.detail))
        state,files=session.decide(files=getattr(args,"files",()),observation=observation)
    if "work" in state:
        from icarus.office import summary
        info=summary(state)
        print("TEAM",session.run,info["mode"],info["stage"])
        print(info["recommendation"])
        if info["request"]:
            print(info["request"]["title"])
            print(info["request"]["access"],"USD cap",info["request"]["amount"])
            print(info["request"]["binding"])
            print("Bound input",session.folder/"observe.json")
        if files:
            print(*files,sep="\n")
        print(session.folder/"Team.html")
        return
    if strategy:
        print("PLAN",session.run,state["status"])
        for step in state.get("agenda",[]):
            print(step["decision"],len(step["questions"]),"questions",len(step["added"]),"new sources")
        for entry in state["history"]:
            if entry.get("review",{}).get("approved"):
                if "agenda" in state:
                    print(entry["plan"]["recommendation"])
                    print("Proposed only",entry["totals"])
                else:
                    print("Proposed first test",entry["plan"]["pick"])
            elif "review" in entry:
                print("Revision",entry["review"]["reason"])
        if files:
            print(*files,sep="\n")
        print(session.folder/"Team.html")
        return
    print("SIMULATION",session.run,state["status"],state["remaining"])
    for i,entry in enumerate(state["history"],1):
        m=entry["move"]
        label=entry.get("observation",{}).get("status","")
        if entry.get("review",{}).get("approved") is False:
            label="rejected"
        print(i,m["action"],m["title"],label)
    if state.get("pending"):
        print("Supply the independent outcome for",session.folder/"observe.json")
    if files:
        print(*files,sep="\n")
    print(session.folder/"Team.html")


def main(argv=None,root=ROOT):
    args=arguments().parse_args(argv)
    cmd=args.command
    if cmd=="workers":
        from icarus.operators import catalog
        print(encode(catalog()))
        return
    if cmd=="work":
        from icarus.work import command
        return command(args,root)
    if cmd=="postiz-draft":
        from icarus.postiz import export
        print("Local draft only",export(root,args.run,args.job,args.settings))
        return
    home=Path(root)/"private"/"teams"
    if cmd=="drill":
        from icarus.drill import offline, run
        if args.current:
            need((home/"current.json").exists(),"Prepare a prelaunch team first.")
            session=Session(root,args.run or read(home/"current.json")["id"])
            need("adaptive" not in session.current()["setup"],
                 "Decisions already run in rehearsal. See status and observe.")
            target,report=run(session,read(args.scenario) if args.scenario else None)
        else:
            need(not args.run and not args.scenario,"Use --current for a custom rehearsal.")
            target,report=offline(root)
        print("SIMULATION",report["id"],report["summary"])
        for j in report["jobs"]:
            print(j["id"],j["status"],j["decision"])
        print(target)
        return
    if cmd in ("demo","start","live"):
        need(not args.run,"A new team receives a fresh ID.")
        callback=provider=None
        if cmd=="demo":
            from icarus import simulation
            mode,profile,callback="Simulation",simulation.profile(),simulation.ask
        else:
            if args.public_product is not None:
                need(not args.mission and args.public_product.strip(),"Supply either a public product or a mission.")
                args.operate=True
                path=None
                profile=dict(phase="prelaunch",
                             decision_context="Get new people to discover and try this product efficiently, then grow paying customers. Own the work and explain the resources required. Private rehearsal. "+args.public_product,
                             public_question="How can this product attract new customers efficiently? "+args.public_product)
            else:
                path=args.mission or Path(root)/"private"/"mission.json"
                need(path.is_file(),"Supply a mandate with --mission. See README.md.")
                profile=read(path)
            need(not args.inputs or (args.operate and args.evidence),
                 "Bind private inputs to fixed sources using --operate and --evidence.")
            if args.operate:
                need(not args.fixed_study and profile.get("phase") in ("prelaunch","operating"),
                     "Use a product brief with an explicit phase.")
                args.assume_live=True
            mode="ChatGPT" if cmd=="start" else "API"
            need((args.assume_live and not args.fixed_study) or (not args.solo and args.notes is None),
                 "Use --solo and --notes with monthly planning only.")
            need(args.assume_live or (not args.fixed_study and args.questions is None),
                 "Use --assume-live for launch planning options.")
            need(not args.fixed_study or args.questions is None, "Fixed studies set their own topics.")
            if args.assume_live:
                need((args.operate or profile.get("phase")=="prelaunch") and args.turns is None,
                     "Use a private prelaunch mandate without --turns for planning.")
                strategy=dict(cash=args.cash,hours=None if args.minutes is None else args.minutes/60)
                args.cash=args.minutes=0
            else:
                strategy=None
                if args.minutes is None:
                    args.minutes=120
                if args.cash is None:
                    args.cash=0
        if cmd!="demo" and (args.operate or profile.get("phase")=="prelaunch"):
            need(args.count is None,"Prelaunch staffing is dynamic. Bound decisions with --turns.")
            autonomous=args.assume_live and not args.fixed_study
            turns=(12 if args.questions is None else args.questions) if autonomous else (
                10 if args.turns is None else args.turns)
            options=dict(strategy=strategy,turns=turns,autonomous=autonomous,operate=args.operate,
                         seed=read(args.evidence) if args.evidence else None,
                         model=getattr(args,"model",""),calls=getattr(args,"allow_calls",0))
            if autonomous:
                options["discovery"]=not args.solo
                if args.notes is not None:
                    from icarus.recall import load_notes
                    from icarus.runner import timestamp
                    options["notes"]=load_notes(args.notes,timestamp()[:10])
            if args.evidence:
                need(options["seed"] is not None,"Provide valid closed evidence.")
            if args.inputs:
                options["inputs"]=read(args.inputs)
            session=Session.new(root,profile,None,dict(cash=args.cash,minutes=args.minutes),
                                mode,mission=path,adaptive=options)
            return adaptive(session,args)
        need(cmd=="demo" or args.evidence is None and args.turns is None,
             "Closed evidence and decision limits are prelaunch options.")
        args.count=args.count or 5
        if cmd=="live":
            low=2+int(args.count>1)+5*args.count
            high=43
            need(low<=args.allow_calls<=high,f"Choose a limit of {low} to {high} calls.")
            provider=Provider(args.model,max_calls=args.allow_calls,timeout=600)
            def callback(stage,**options):
                return provider.request(stage,**options,searches=5 if stage=="research" else 0)
        session=Session.new(root,profile,args.count,dict(cash=args.cash,minutes=args.minutes),
                            mode,mission=path if cmd!="demo" else None)
        try:
            progress(session,session.advance(callback=callback))
        finally:
            if provider:
                put(session.folder/"usage.json",provider.calls)
        return
    need((home/"current.json").is_file(),"No private team yet. Start a study or use demo.")
    current=read(home/"current.json")["id"]
    session=Session(root,args.run or current)
    if "adaptive" in session.current()["setup"]:
        return adaptive(session,args)
    need(cmd!="observe","Use observe on a new prelaunch run.")
    if cmd=="qualify":
        from icarus.qualification import advance
        from icarus.session import _load
        need((args.model is None)==(args.allow_calls is None)
             and not (args.answers and args.model is not None),
             "Choose host answers or both a model and a call allowance.")
        if not args.analytics and not (session.folder/"qualification"/"result.json").exists():
            from icarus.acquisition import verified
            need(not args.answers and args.model is None, "Pass --analytics for the optional lab.")
            state=session.read()
            session.check_skills(session.current()["setup"])
            need(verified(state), "No verified acquisition work. Run a prelaunch team.")
            print(session.report())
            for j in state["jobs"]:
                if j.get("audition"):
                    print(j["id"],j["audition"]["winner"] or "Held",j["audition"]["scores"])
            return
        provider=None
        if args.model is not None:
            from icarus.lab_provider import LabProvider
            provider=LabProvider(session.folder/"qualification",args.model,args.allow_calls)
        output=advance(session,args.answers,callback=provider,mode="API" if provider else "Host")
        if isinstance(output,list):
            print("Pending independent requests")
            print(*output,sep="\n")
        else:
            print(output)
            for j in _load(output.parent/"result.json")["jobs"]:
                print(j["id"],j["role"],j["winner"] or "Held")
        return
    if cmd in ("reply","pending"):
        progress(session,session.advance(files=getattr(args,"files",[])))
        return
    if cmd=="report":
        print(session.report())
        return
    if cmd=="status" and not session.record.exists():
        if (session.folder/"hold.json").exists():
            from icarus.session import _load
            print(session.run,"Held",_load(session.folder/"hold.json")["reason"])
            return
        print(session.run,"Waiting for work. Check requests and any API usage log.")
        print(*sorted((session.folder/"requests").glob("*.json")),sep="\n")
        return
    state=session.read()
    d=Dispatch(root)
    if cmd=="status":
        for j in state["jobs"]:
            log=d.get(session.run,j["id"])
            print(session.run,j["id"],log.get("outcome") or log.get("state") or j["status"],
                  j["title"],log.get("due",""))
        return
    job=args.job
    need(job in [j["id"] for j in state["jobs"]],"Unknown job.")
    if cmd=="measure":
        print(encode(session.measure(job,read(args.file),record=args.record)))
        if args.record:
            print(session.report())
    elif cmd=="receipt":
        print(encode(d.ack(session.run,job,args.reference,args.at)))
    elif cmd=="result":
        print(encode(d.result(session.run,job,args.outcome,args.note,args.at)))
    else:
        with locked(home),locked(session.folder):
            need(session.run==read(home/"current.json")["id"], "Only current work can be submitted.")
            session.check_skills(session.current()["setup"])
            state=session.read()
            if cmd=="preview":
                print(encode(d.preview(state,job,args.sender,args.route)))
            elif cmd=="reserve":
                print(encode(d.reserve(state,job,args.sender,"host",args.approved)))
            elif cmd=="send":
                preview=d.preview(state,job,args.sender,"smtp")
                print(encode(preview))
                need(sys.stdin.isatty(),"Needs the account owner's terminal.")
                need(input("Type SEND and the code to submit once. ")=="SEND "+preview["confirmation"],
                     "Cancelled.")
                print("Submitted",d.send(state,job,args.sender,preview["confirmation"]))


if __name__=="__main__":
    try:
        main()
    except Stop as exc:
        sys.exit(str(exc))
    except (OSError,KeyError,TypeError,ValueError,OverflowError,EOFError,KeyboardInterrupt):
        sys.exit("Stopped. Verify inputs and check current state before retrying.")
