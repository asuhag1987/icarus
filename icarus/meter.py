"""Durable API allowance for one prelaunch team.

Pass callback(session) to Exchange while holding the team's directory lock.
The meter records each attempt before sending. Its sealed reply closes the gap
between a successful provider request and Exchange saving responses.json.
"""
from .evidence import Stop, digest, need, nonempty, public_text
from .provider import Provider
from .runner import locked
from .session import _load, _seal
from .workforce import checked


def callback(session, *, authorized=None):
    setup = session.current()["setup"]
    config = setup.get("adaptive")
    need(setup["mode"] == "API" and setup["profile"].get("phase") == "prelaunch"
         and isinstance(config, dict), "An API prelaunch assignment is required.")
    model, limit = config.get("model"), config.get("calls")
    need(nonempty(model), "Specify a model.")
    public_text(model)
    need(type(limit) is int and 1 <= limit <= 119, "Allow one to 119 requests.")
    policy = digest([session.run, setup])
    folder = session.folder / "meter"
    journal = folder / "usage.json"

    def ask(stage, instructions, payload, schema):
        task = public_text(dict(stage=stage, instructions=instructions, payload=payload, schema=schema))
        web = stage == "research"
        if web:
            if "owner" in setup:
                from .ownership import searches
                permitted = task in searches(setup).values()
            else:
                from .research import permitted_search
                permitted = permitted_search(setup, task, authorized)
            need(not config.get("closed") and permitted,
                 "Only approved public research is allowed.")
        key = digest([session.run, task])
        receipt = folder / (key + ".json")
        folder.mkdir(mode=0o700, exist_ok=True)
        # Exchange may run workers in parallel. Serialize only the paid path,
        # so no further request can start after an ambiguous failure.
        with locked(folder):
            if journal.exists():
                usage = _load(journal)
                need(usage["policy"] == policy, "Resume with the original assignment and allowance.")
            else:
                need(not (session.folder / "responses.json").exists(), "Missing API meter.")
                usage = dict(policy=policy, limit=limit, calls={})
            calls = usage["calls"]
            replies = {p.stem for p in folder.glob("*.json") if p != journal}
            need(replies == set(calls), "Unconfirmed API usage. Check the meter. No retry.")
            if key in calls:
                saved = _load(receipt)
                need(saved["binding"] == key, "Mismatched API reply.")
                return checked(saved["output"], schema)
            need(len(calls) < limit, "API request allowance exhausted.")
            # Local configuration failures consume no allowance. A fresh
            # provider gives each approved public query an isolated context.
            client = Provider(model, max_calls=1, prelaunch=True, allow_gaps=True)
            calls[key] = stage
            _seal(journal, usage)
            try:
                output = checked(client.request(**task, searches=5 if web else 0), schema)
            except Exception:
                raise Stop("API request failed. Check provider usage. No retry.") from None
            _seal(receipt, dict(binding=key, output=output))
            return output

    return ask
