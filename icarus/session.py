"""Recoverable requests with separate public and private stages and exact reply bindings."""
from pathlib import Path
from threading import Lock
import re
import uuid

from .abilities import catalog
from .evidence import Stop, digest, need, read, encode
from .runner import put, save, timestamp, locked
from .workforce import (checked, evidence, planning, question, specification, team,
                        validate_plan, assess)


class AcquisitionHold(Stop):
    """A rejected repair closes this run, without committing an approved team."""


class Pending(Exception):
    pass


def _seal(path, value):
    need(len(encode(value).encode()) < 1_950_000, "Record too large. Reduce the workload.")
    put(path, {"data":value, "digest":digest(value)})


def _load(path):
    record = read(path)
    need(digest(record["data"]) == record["digest"], "Record changed. Check its origin.")
    return record["data"]


class Exchange:
    """A request is replayable without rerunning an earlier model or search."""

    def __init__(self, folder, run, callback=None):
        self.folder, self.run, self.callback = folder, run, callback
        self.replies, self.queue, self.guard = {}, {}, Lock()
        self.log = folder / "responses.json"
        if self.log.exists():
            self.replies = _load(self.log)

    def ask(self, stage, instructions, payload, schema):
        task = dict(stage=stage,instructions=instructions,payload=payload,schema=schema)
        binding = digest([self.run, task])
        with self.guard:
            if binding in self.replies:
                return checked(self.replies[binding]["output"],schema)
            if not self.callback:
                self.queue[binding]=dict(binding=binding,**task)
                raise Pending()
        value = checked(self.callback(**task),schema)
        with self.guard:
            self.replies[binding]=dict(binding=binding,output=value,stage=stage)
            _seal(self.log,self.replies)
        return value

    def import_batch(self, files, *, adaptive=False):
        if not files:
            return
        queue = _load(self.folder / "pending.json")
        incoming = {}
        for file in files:
            packet=read(file)
            token=packet["binding"]
            need(token in queue and token not in self.replies and token not in incoming,
                 "Unknown, stale or repeated response.")
            task=queue[token]
            need(token==digest([self.run,{k:v for k,v in task.items() if k!="binding"}]),
                 "Request changed. Re-export it.")
            value=checked(packet["output"],task["schema"])
            if task["stage"]=="research":
                n=packet.get("operations")
                urls=packet.get("urls")
                from . import lab_sources, portfolio, practice
                limit=5
                if task["schema"] == practice.SCHEMA:
                    need(practice.public_task({k:v for k,v in task.items() if k!="binding"})
                         and set(packet)=={"binding","output","operations","urls"}
                         and type(urls) is list and len(urls)<=50
                         and all(isinstance(u,str) for u in urls), "Check public practice research.")
                    practice.validate_sources(value)
                    sources=value["sources"]
                elif task["schema"] in (lab_sources.SCHEMA, portfolio.AUDIT):
                    need(set(packet)=={"binding","output","operations","urls"} and
                         type(urls) is list and len(urls)<=50 and all(isinstance(u,str) for u in urls),
                         "Supply only consulted public pages and the research reply.")
                    if task["schema"] == portfolio.AUDIT:
                        limit=8
                        assignment=task["payload"]["assignment"]
                        repo=assignment.split()[-1]
                        portfolio.validate_audit(value,repo)
                        source=assignment.removeprefix(portfolio._PREFIX).partition(" in ")[0]
                        if source!=repo:
                            portfolio.revision(dict(repo=repo,url=source),value)
                    elif task["instructions"] == portfolio._SEARCH:
                        limit=10
                        if value["sources"]:
                            portfolio.validate_shortlist(value)
                    elif value["sources"]:
                        lab_sources.validate_sources(value)
                    sources=value["sources"]
                else:
                    if adaptive:
                        from .lead import findings
                        sources=findings(value)["sources"]
                    else:
                        sources=evidence(value)["sources"]
                need(type(n) is int and 1<=n<=limit and isinstance(urls,list) and
                     all(s["url"] in urls for s in sources),
                     "Report public operations and source URLs.")
            else:
                need(set(packet)=={"binding","output"},"No tools on private stages.")
                if task["stage"]=="synthesize":
                    from .practice import validate_method
                    validate_method(value,task["payload"]["sources"])
            incoming[token]=dict(packet,stage=task["stage"])
        need(set(incoming)==set(queue),"Submit all outstanding requests as one batch.")
        self.replies.update(incoming)

    def export(self):
        out=self.folder / "requests"
        out.mkdir(exist_ok=True)
        _seal(self.folder / "pending.json",self.queue)
        for p in out.glob("*.json"):
            p.unlink()
        for token,q in self.queue.items():
            put(out / (q["stage"]+"-"+token[:12]+".json"),q)
        return sorted(out.glob("*.json"))


class Session:
    def __init__(self, root, run, demo=False):
        need(isinstance(run,str) and re.fullmatch("[a-f0-9]{12}",run),"Invalid run ID.")
        self.root=Path(root)
        self.run=run
        self.demo=demo
        self.home=self.root/("runs" if demo else "private")/"teams"
        self.folder=self.home/run
        self.config=self.folder/"setup.json"
        self.record=self.folder/"team.json"

    @classmethod
    def new(cls,root,profile,count,limits,mode,*,run=None,created=None,mission=None,adaptive=None):
        app=cls(root,run or uuid.uuid4().hex[:12],mode=="Simulation")
        app.home.mkdir(parents=True,exist_ok=True,mode=0o700)
        skills=catalog(app.folder if app.demo else root)
        if count is None and profile.get("phase")=="prelaunch" and adaptive is None:
            adaptive={}
        if adaptive is not None:
            from .lead import options
            data=specification(app.run,None,profile,limits,skills,created or timestamp(),mode)
            del data["count"]
            data["adaptive"]=options(profile,limits,mode,**adaptive)
            veterans=[]
        else:
            veterans,history=app.memory(profile)
            data=specification(app.run,count,profile,limits,skills,created or timestamp(),mode,history)
        if mission is not None:
            path = Path(mission).resolve()
            base=app.root.resolve()
            data["mission"]=str(path.relative_to(base)) if path.is_relative_to(base) else str(path)
            app.check_mission(data)
        if adaptive is None and not app.demo and profile.get("phase") == "prelaunch":
            from .drill import previous
            from .qualification import previous as prior_trials
            data["practice"] = previous(app.home, profile)
            data["qualification"] = prior_trials(app.home, profile, skills)
            from .practice import previous as practice_lessons
            data["practice_lessons"]=practice_lessons(app.home, profile)
        with locked(app.home):
            need(not app.folder.exists(),"Run already exists.")
            app.folder.mkdir(mode=0o700)
            _seal(app.config,dict(setup=data,veterans=veterans))
            if ("strategy" in data.get("adaptive",{}) and (app.home/"current.json").is_file()
                    and not (app.home/"rehearsal.json").exists()):
                previous=cls(root,read(app.home/"current.json")["id"])
                old=previous.current()["setup"]
                if old["profile"].get("phase")=="prelaunch" and "strategy" not in old.get("adaptive",{}):
                    put(app.home/"rehearsal.json",dict(id=previous.run))
            if "strategy" not in data.get("adaptive",{}) and profile.get("phase")=="prelaunch":
                put(app.home/"rehearsal.json",dict(id=app.run))
            put(app.home/"current.json",dict(id=app.run))
        return app

    def memory(self,profile):
        # Only prior role methods and measured results, never raw drafts or correspondence.
        veterans,history=[],[]
        if self.demo:
            return veterans,history
        paths=sorted(self.home.glob("*/team.json"),key=lambda p:p.stat().st_mtime,reverse=True)
        for path in paths[:10]:
            state=_load(path)
            if state["mode"]=="Simulation" or _load(path.parent/"setup.json")["setup"]["profile"]!=profile:
                continue
            for job in state["jobs"]:
                outcome=job.get("result")
                if outcome:
                    history.append(dict(test=job["title"],metric=job["metric"],result=outcome))
                worker=job.get("worker")
                if (worker and job["status"]=="Measured"
                        and worker.get("id")!="generalist" and
                        (outcome and outcome.get("decision")=="Retest")):
                    veterans.append(worker)
        return veterans[:15],history[:10]

    def current(self):
        need(self.config.is_file(),"No such team. Start a new run.")
        cfg=_load(self.config)
        data=cfg["setup"]
        need(data["id"]==self.run and (data["mode"]=="Simulation")==self.demo,"Mismatched run.")
        return cfg

    def check_mission(self, data):
        if "mission" in data:
            source = self.root / data["mission"]
            need(source.is_file() and read(source) == data["profile"],
                 "The mandate changed. Start a fresh team before continuing.")

    def check_skills(self, data):
        self.check_mission(data)
        if not self.demo:
            available={s["digest"] for s in catalog(self.root)}
            need(all(s["digest"] in available for s in data["skills"]),
                 "Catalog changed. Rebuild with current methods.")

    def decide(self, **kwargs):
        from .lead import advance
        need("adaptive" in self.current()["setup"],"Select an adaptive run.")
        return advance(self,**kwargs)

    def advance(self, files=(), callback=None):
        cfg=self.current()
        data=cfg["setup"]
        need("adaptive" not in data,"Use the active decision loop.")
        self.check_skills(data)
        need((callback is None)==(data["mode"]=="ChatGPT"),"Wrong provider for this run.")
        with locked(self.folder):
            need(not self.record.exists(),"This team completed. Use its report.")
            hold=self.folder/"hold.json"
            if hold.exists():
                raise AcquisitionHold(_load(hold)["reason"])
            ex=Exchange(self.folder,self.run,callback)
            ex.import_batch(files)

            def ask(*args, **kwargs):
                self.check_mission(data)
                return ex.ask(*args, **kwargs)

            try:
                facts=evidence(ask(**question(data["profile"],data["created"])))
                if data["profile"].get("phase")=="prelaunch":
                    state=self._rehearse(data,facts,ask,cfg["veterans"])
                else:
                    plan=validate_plan(ask(**planning(data,facts)),data,facts)
                    state=team(data,plan,facts,ask,cfg["veterans"])
                self.check_skills(data)
            except AcquisitionHold as error:
                self.check_mission(data)
                _seal(ex.log,ex.replies)
                _seal(hold,dict(reason=str(error)))
                ex.export()
                raise
            except Pending:
                self.check_mission(data)
                _seal(ex.log,ex.replies)
                return ex.export()
            if self.demo:
                from .simulation import results
                for index,job in enumerate(state["jobs"]):
                    if job["status"]=="Prepared":
                        feedback=assess(results(job,index),job["cash"])
                        job.update(status="Simulated",result=feedback,
                                   next=feedback["decision"]+". "+feedback["reason"])
            _seal(ex.log,ex.replies)
            state["calls"]=len(ex.replies)
            _seal(self.record,state)
            ex.export()
            return []

    @staticmethod
    def _rehearse(data,facts,ask,veterans):
        from .acquisition import plan_review, proof, verified
        failures=[]
        for attempt in range(2):
            task=planning(data,facts)
            if failures:
                task["payload"]["repair"]=dict(finding=failures[-1],previous=plan["summary"])
                task["instructions"]+=" Repair the acquisition failure. Replace misplaced assignments."
            plan=validate_plan(ask(**task),data,facts)
            review=plan_review(data,plan,facts,ask)
            if not review["approved"]:
                failures.append(review["reason"])
                continue
            state=team(data,plan,facts,ask,veterans)
            state["plan_check"]=review
            state["repairs"]=failures.copy()
            state["acquisition"]=proof(data,state,ask)
            if verified(state):
                return state
            failures.append(state["acquisition"]["reason"])
        raise AcquisitionHold("Acquisition check failed twice. No team accepted. "+failures[-1])

    def read(self):
        self.current()
        need(self.record.is_file(),"Team has pending work.")
        state=_load(self.record)
        need(state["id"]==self.run,"Team does not match this run.")
        return state

    def report(self):
        from .org_view import render
        state=self.read()
        target=self.folder/"Team.html"
        save(target,render(state))
        for j in state["jobs"]:
            if j["status"] in ("Prepared","Simulated","Measured","Rehearsed"):
                save(self.folder/(j["id"]+".txt"),j["output"]["asset"])
        return target

    def measure(self, job_id, export, *, record=False):
        """Only aggregate, completed windows with placement evidence inform another round."""
        from . import subscribers
        from .dispatch import Dispatch
        from .outcomes import summarize, _time
        from .evidence import nonempty, public_text
        keys={"rows","as_of","cost","placement","placed_at"}
        need(isinstance(export,dict),"Supply a full cohort export.")
        billing="horizon_days" in export
        times={"horizon_days"} if billing else {"min_hours","max_hours","require_continue"}
        need(set(export)==keys | times,"Use one complete subscription or return window.")
        with locked(self.folder):
            state=self.read()
            job=next((j for j in state["jobs"] if j["id"]==job_id),None)
            need(not record or state.get("phase") != "prelaunch",
                 "Rehearsals cannot record real outcomes.")
            need(job and job["status"] in ("Prepared","Measured","Rehearsed"),"A reviewed job is required.")
            window={k:export[k] for k in times}
            rows,tag=export["rows"],self.run+"-"+job_id
            if billing:
                stats=subscribers.summarize(rows,tag,export["as_of"],**window)
                complete=stats["matured"]==stats["paid"]
                result=dict(stats,kind="subscriptions",cost=export["cost"],
                            **subscribers.decide(stats,export["cost"]))
                if result["cost"]>job["cash"]:
                    result.update(decision="Pause",reason="Cost exceeded the plan. Reconcile spending.")
            else:
                stats=summarize(rows,tag,export["as_of"],**window)
                need(all(r["job"]==tag for r in rows),"Separate cohorts by exact run and job tag.")
                complete=stats["matured"]==stats["starts"]
                values=dict(exposures=stats["visits"],starts=stats["starts"],
                            returned=stats["returned"],cost=export["cost"])
                result=assess(values,job["cash"])
                if not complete:
                    result.update(decision="Wait",reason=stats["recommendation"])
            result.update(denominator="unique tagged arrivals",window=window,as_of=export["as_of"])
            if not record:
                return dict(preview=True,summary=stats,result=result)
            need(not self.demo and complete,"Wait for full observation windows.")
            self.check_mission(self.current()["setup"])
            reference=export["placement"]
            need(nonempty(reference) and len(reference)<=250 and reference.isprintable(),
                 "Supply evidence of the actual placement.")
            public_text(reference)
            at=_time(export["placed_at"])
            need(_time(state["created"])<=at<=_time(export["as_of"])<=_time(timestamp()) and
                 all(_time(r["at"])>=at for r in rows),"Check placement and report dates.")
            receipt=Dispatch(self.root).get(self.run,job_id)
            need(not receipt or (receipt.get("outcome")=="placed" and
                                 _time(receipt["observed_at"])<=at),"No confirmed placement yet.")
            prior=job.get("result")
            key=digest([reference,at.isoformat()])
            if prior:
                need(prior["placement_key"]==key and prior["window"]==window and
                     _time(result["as_of"])>_time(prior["as_of"]),"Use a newer matching cohort.")
            need(all(j["id"]==job_id or (j.get("result") or {}).get("placement_key")!=key
                     for j in state["jobs"]),"Already credited to another job.")
            result["placement_key"]=key
            job.update(status="Measured",result=result,next=result["decision"]+". "+result["reason"])
            _seal(self.record,state)
            return dict(preview=False,summary=stats,result=result)
