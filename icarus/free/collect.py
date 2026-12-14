"""One explicit public question to a self-hosted service. Never reads project files."""
import argparse
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode

from ..evidence import Stop, encode, need, nonempty, public_text


def capture(service, query, port):
    need(service in ("searxng", "llama") and type(port) is int and 0 < port <= 65535,
         "Choose the local service and its port.")
    need(nonempty(query) and re.fullmatch(r"[\w '’+&?-]{1,150}", query)
         and not re.search(r"(?i)mm_live_|\b\d{8,}\b", query),
         "Supply a short approved public question without identifiers.")
    public_text(query)
    local = HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        if service == "searxng":
            local.request("GET", "/search?"+urlencode(dict(q=query, format="json")))
        else:
            body = dict(messages=[dict(role="user", content=query)], stream=False,
                        temperature=0, max_tokens=512)
            local.request("POST", "/v1/chat/completions", json.dumps(body),
                          headers={"Content-Type":"application/json"})
        reply = local.getresponse()
        need(reply.status == 200, "Local service unavailable. No redirects or retries.")
        raw = reply.read(2_000_001)
        need(len(raw) <= 2_000_000, "Reduce the size of the response.")
        data = json.loads(raw)
    finally:
        local.close()
    need(isinstance(data,dict) and "error" not in data, "Check the local service response.")
    if service == "searxng":
        need(data.get("query") == query and isinstance(data.get("results"),list),
             "Check the query and enable SearXNG JSON output.")
        return {k:data[k] for k in ("query","results","suggestions","unresponsive_engines") if k in data}
    choice, = data["choices"]
    answer = choice["message"]["content"]
    need(nonempty(answer) and choice["finish_reason"] in ("stop","length"), "Check the local answer.")
    # A local model is a separate sample. No evidence about public engines or retrieved citations.
    return dict(summary=dict(prompt=query), results=[dict(engine="llama.cpp (local)",
                status="ok", answer=answer, truncated=choice["finish_reason"] == "length")])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("service", choices=("searxng","llama"))
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--public-query", required=True)
    args = parser.parse_args(argv)
    try:
        result = capture(args.service, args.public_query, args.port)
        Path("private").mkdir(exist_ok=True, mode=0o700)
        with NamedTemporaryFile("w", dir="private", encoding="utf-8", delete=False,
                                prefix="unreviewed-"+args.service+"-", suffix=".json") as f:
            f.write(encode(result)+"\n")
        print(f.name)
    except Stop as exc:
        raise SystemExit(str(exc)) from None
    except (HTTPException, OSError, ValueError, TypeError, LookupError, RecursionError):
        raise SystemExit("Check the local service, response format and output folder.") from None


if __name__ == "__main__":
    main()
