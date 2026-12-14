"""Optional English retrieval trial. Run with python3 -m examples.compare_retrieval."""
from random import Random

from icarus.free.common import search

# Each row has five relevant texts followed by four distractors. Shuffle before ranking.
CASES = [
    ("repair tents", [
        "Repair leaking tents", "Tent repair at home", "Repair tents for rain",
        "Repair a tent before camping", "Tent repairs in class", "Buy new tents",
        "Boat repair appointment", "Repair dented pans", "A patch for your outdoor shelter"]),
    ("trim roses", [
        "Trim roses in March", "How to trim the red roses", "Trimming a climbing rose",
        "Rose trimming for summer", "A rose needs a spring trim", "Watch Rose trim hedges",
        "Roses for delivery", "Trim door frames", "Pruning the garden"]),
    ("frame prints", [
        "Frame small prints", "Choosing frames for prints", "Frame prints on paper",
        "Framing a print", "Print frames to hang", "How to print a window frame diagram",
        "Buy a desk frame", "Room for art", "Match mats"]),
    ("pack lunches", [
        "Pack lunches in a cooler", "Pack your work lunch", "Packing a lunch for camp",
        "Lunch packing hacks", "Pack family lunches", "Pack picnic equipment", "Packing boxes",
        "Pack a bag", "A midday meal to go"]),
    ("sharpen pencils", [
        "Sharpen pencils without mess", "Sharpen a pencil", "Sharpen drawing pencils",
        "Sharpening colored pencils", "Pencil sharpening for pupils",
        "Sharpen your technique with pencils", "Sketch in pencil", "Using a crayon", "Draw a line"])
]


def rank(method, query, corpus):
    if method == "literal":
        return [i for i, text in enumerate(corpus) if query in text.lower()]
    if method in ("exact", "porter"):
        return search(corpus, query, stem=method == "porter")
    from sklearn.feature_extraction.text import TfidfVectorizer
    vectorizer = TfidfVectorizer(analyzer=method, ngram_range=(1,1) if method=="word" else (3,5))
    matrix = vectorizer.fit_transform(corpus)
    similarities = (matrix @ vectorizer.transform([query]).T).toarray().ravel()
    return [i for i in sorted(range(len(corpus)),key=lambda i:-similarities[i]) if similarities[i]>0]


def compare(method):
    rng = Random(102)
    hits, shown = 0, 0
    for query, examples in CASES:
        order = list(range(len(examples)))
        rng.shuffle(order)
        top = rank(method, query, [examples[i] for i in order])[:5]
        hits += sum(order[i] < 5 for i in top)
        shown += len(top)
    return hits, shown


if __name__ == "__main__":
    for method in ("literal","exact","porter","word","char_wb"):
        relevant, returned = compare(method)
        print(f"{method}  {relevant}/25 relevant texts found, {returned} returned")
