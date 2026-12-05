"""Read-only evidence tools. Source numbers are stable within each task."""
import re

STOP = set("a an and as at be by for from in into is it of on or our that the their this to with compare propose create launch strategy plan startup business small assess recommend evaluate".split())


def terms(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP}


def search_sources(goal, sources):
    return rank(goal, sources, 1)


def compare_sources(goal, sources):
    return rank(goal, sources, 4)


def rank(goal, sources, limit):
    query = terms(goal)
    ranked = sorted(enumerate(sources, 1), key=lambda pair: (
        -len(query & terms(pair[1]["title"] + " " + pair[1]["text"])), pair[0]))
    return [{"id": i, **source} for i, source in ranked[:limit]]
