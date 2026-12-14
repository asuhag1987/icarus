"""Build reviewed, private inputs for the existing specialists. No network."""
from importlib import import_module
from pathlib import Path
from tempfile import mkdtemp

from ..evidence import digest, encode, need, public_text
from ..runner import put
from ..work import prepare

GROUPS = ("community", "talent", "ads", "search", "visibility", "store")
EXTRA = {"search": "serps", "visibility": "captures"}


def build(group, data=None, *, captures=(), root=Path(".")):
    need(group in GROUPS, "Choose a supported evidence type.")
    module = import_module("."+group, __name__)
    demo = data is None
    if demo:
        data = module.demo()
    need(isinstance(data, dict), "Supply a JSON object.")
    if captures:
        need(not demo and group in EXTRA, "Attach captures to a search or visibility file only.")
        key = EXTRA[group]
        need(isinstance(data.get(key, []), list), "Check the saved report list.")
        data = dict(data, **{key: [*data.get(key, []), *captures]})
    fingerprint = digest(data)
    result = module.run(data)
    spec = result["brief"]
    roles = []
    if spec is not None:
        prepared = prepare(spec)
        roles = [job["operator"] for job in prepared["jobs"]]
    report = dict(group=group, demo=demo, sha256=fingerprint, roles=roles, report=result["report"])
    # Screen small projections. Larger raw inputs are never copied into the output.
    need("mm_live_" not in encode(result).lower(), "Remove provider credentials.")
    public_text(report)
    folder = root/"private"/"free"
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    folder = Path(mkdtemp(prefix=group+"-", dir=folder))
    if demo:
        put(folder/"input.json", data)
    put(folder/"report.json", report)
    if spec is not None:
        put(folder/"brief.json", spec)
    return folder, roles
