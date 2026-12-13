"""Evidence for a content audition. No inference about fees or non-follower reach."""
from statistics import median
from urllib.parse import parse_qs, urlsplit

from .evidence import need, nonempty, valid_url


def signal(sample):
    """Summarize all supplied consecutive posts, including failures.

    The researcher must supply a consistent public snapshot. The program cannot
    verify the sampling process, whether a post was promoted, or unique viewers.
    """
    source=sample["source"]
    valid_url(source)
    count=sample["followers"]
    need(type(count) is int and count>0,"Provide the observed follower count.")
    values=[]
    seen=set()
    for post in sample["posts"]:
        url=urlsplit(valid_url(post["url"]))
        path=url.path.rstrip("/")
        media_id=""
        if path=="/watch":
            media_id=parse_qs(url.query).get("v",[""])[0]
        key=(url.hostname,path,media_id)
        need(key not in seen,"Repeated post in sample.")
        seen.add(key)
        views=post["views"]
        need(type(views) is int and views>=0 and nonempty(post["date"]),"Missing post data.")
        values.append(views)
    n=len(values)
    need(n>=3,"Need at least three different observations.")
    typical=median(values)
    trimmed=median(sorted(values)[:-1])
    return dict(n=n,above=sum(v>count for v in values),median=typical,
                multiple=round(typical/count,2),without_peak=round(trimmed/count,2),
                repeated=trimmed>count and sum(v>count for v in values)>n/2)


def screen(samples):
    """Return evidence in input order. A high ratio alone never selects talent."""
    rows=[]
    profiles=set()
    for sample in samples:
        profile=valid_url(sample["profile"])
        need(profile not in profiles,"Use one current snapshot per profile.")
        profiles.add(profile)
        stats=signal(sample)
        rows.append(dict(name=sample["name"],profile=profile,source=sample["source"],
                         followers=sample["followers"],**stats,caution=sample["caution"]))
    return rows


if __name__=="__main__":
    import argparse
    from .evidence import read, encode, Stop
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("samples",nargs="+",help="Local JSON arrays of public observations")
    try:
        print(encode(screen(x for f in cli.parse_args().samples for x in read(f))))
    except (KeyError,TypeError,OSError,ValueError,Stop) as error:
        cli.error(str(error) if isinstance(error,Stop) else "Check snapshot fields and files.")
