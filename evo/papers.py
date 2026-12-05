"""Bibliography search with a small verified index and optional arXiv expansion."""
import re
import os
import xml.etree.ElementTree as ET
from functools import lru_cache

import httpx

# Each editorial annotation summarizes the linked paper; never used as a verbatim quotation.
INDEX = [
    ("1706.03762","Attention Is All You Need","Vaswani et al.",2017,"Transformers","Introduces the Transformer, a sequence model built around attention rather than recurrence."),
    ("2005.14165","Language Models are Few-Shot Learners","Brown et al.",2020,"Language models","Tests how a large autoregressive language model performs tasks from examples in its prompt."),
    ("2005.11401","Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks","Lewis et al.",2020,"Retrieval","Pairs a learned retriever with a generator so predictions can use passages from an external corpus."),
    ("2201.11903","Chain-of-Thought Prompting Elicits Reasoning in Large Language Models","Wei et al.",2022,"Reasoning","Studies prompting with worked intermediate steps on arithmetic, symbolic and commonsense tasks."),
    ("2210.03629","ReAct: Synergizing Reasoning and Acting in Language Models","Yao et al.",2022,"Agents","Interleaves reasoning traces and actions, allowing an agent to use observations when choosing its next step."),
    ("2302.04761","Toolformer: Language Models Can Teach Themselves to Use Tools","Schick et al.",2023,"Tool use","Trains a model to decide where to call external tools and how to incorporate the returned results."),
    ("2303.11366","Reflexion: Language Agents with Verbal Reinforcement Learning","Shinn et al.",2023,"Agent memory","Stores verbal reflections from prior attempts to guide later decisions without updating model weights."),
    ("2305.16291","Voyager: An Open-Ended Embodied Agent with Large Language Models","Wang et al.",2023,"Agents","Combines a curriculum, iterative feedback and a reusable skill library in a Minecraft agent."),
    ("2308.08155","AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation","Wu et al.",2023,"Multi-agent systems","Organizes LLM applications around conversations among agents with distinct capabilities.")
]
STOP = set("collect find get list show all papers paper research articles studies about like and the on of me some related to recent latest a an please i want need for give ai is you from in".split())
ALIASES = {"llm":"language model","llms":"language model","agents":"agent","agnets":"agent",
           "agnent":"agent","agentic":"agent","transformers":"transformer","rag":"retrieval","paparsabout":"papers about","papars":"papers"}


def words(text):
    raw = re.findall(r"[a-z0-9]+", text.lower())
    corrected = " ".join(ALIASES.get(s,s) for s in raw).split()
    return {s for s in corrected if s not in STOP}


def record(identifier,title,authors,year,topic,summary):
    return dict(id=identifier,title=title,authors=authors,year=year,topic=topic,summary=summary,
                url="https://arxiv.org/abs/"+identifier)


@lru_cache(maxsize=64)
def search_live(query, sort="relevance"):
    resp = httpx.get("https://export.arxiv.org/api/query", params={
        "search_query":query, "start":0, "max_results":20, "sortBy":sort,"sortOrder":"descending"}, timeout=6)
    resp.raise_for_status()
    if len(resp.content) > 600000:
        raise ValueError("Oversized feed")
    ns = {"a":"http://www.w3.org/2005/Atom"}
    result = []
    for e in ET.fromstring(resp.content).findall("a:entry",ns):
        identifier = re.sub(r"v\d+$","",e.findtext("a:id","",ns).split("/abs/")[-1])
        if not re.fullmatch(r"\d{4}\.\d{4,5}",identifier):
            continue
        title = " ".join(e.findtext("a:title","",ns).split())
        authors = e.findall("a:author/a:name",ns)
        date = e.findtext("a:published","",ns)[:4]
        if not (title and authors and date.isdigit()):
            continue
        summary = " ".join(e.findtext("a:summary","",ns).split())
        result.append(record(identifier,title,(authors[0].text or "")+(" et al." if len(authors)>1 else ""),
                             int(date),"arXiv",summary[:450]))
    return result


def assignment(goal):
    """Extract explicit bibliography constraints once, for both the tool and critic."""
    lower = goal.lower()
    number = re.search(r"\b(\d{1,3})\s+(?:(?:recent|latest|relevant|research|foundational)\s+)*papers?\b",lower)
    after = re.search(r"\b(since|after|from|in)\s+((?:19|20)\d{2})\b",lower)
    before = re.search(r"\b(before|through|until|to)\s+((?:19|20)\d{2})\b",lower)
    start = int(after[2]) + int(after[1]=="after") if after else None
    end = int(before[2]) - int(before[1]=="before") if before else None
    if after and after[1]=="in" and end is None:
        end = start
    return {"count":int(number[1]) if number else None, "from_year":start, "to_year":end,
            "latest":bool(re.search(r"\b(latest|newest|most recent)\b",lower))}


def collect(goal, constraints=None, broaden=False):
    constraints = constraints or assignment(goal)
    terms = {t for t in words(goal) if not t.isdigit()} - {"after","since","before","through","until","published","newest","most"}
    ranked = []
    for entry in INDEX:
        identifier,title,authors,year,topic,summary = entry
        tags = words(title+" "+topic)
        if terms & {"language","model"} and identifier in {"1706.03762","2005.14165","2005.11401","2201.11903"}:
            tags.update({"language","model"})
        if "agent" in terms and topic in {"Tool use","Agent memory","Multi-agent systems"}:
            tags.add("agent")
        score = len(terms & tags)
        if score:
            ranked.append((score,record(*entry)))
    ranked.sort(key=lambda pair:(-pair[0],pair[1]["year"]))
    records = [r for _,r in ranked]
    origin = "Verified offline index"
    if terms and os.getenv("EVO_PAPER_LIVE", "1") != "0":
        try:
            query = " AND ".join('all:"'+t+'"' for t in sorted(terms)[:7])
            # Scholarly names in a broad reading-list prompt are examples, not required search terms.
            if {"language","model","agent"} <= terms:
                query = '(all:"large language models" AND all:"agents")'
            if broaden and not {"language","model","agent"} <= terms:
                query = " OR ".join('ti:"'+t+'"' for t in sorted(terms)[:5])
            start, end = constraints["from_year"], constraints["to_year"]
            if start or end:
                query = f"({query}) AND submittedDate:[{start or 1900}01010000 TO {end or 2099}12312359]"
            additions = search_live(query, "submittedDate" if constraints["latest"] else "relevance")
            seen = {r["id"] for r in records}
            for item in additions:
                if item["id"] not in seen:
                    records.append(item)
                    seen.add(item["id"])
            origin = "arXiv search and verified index" if additions else "Verified index; arXiv returned no additional matches"
        except (httpx.HTTPError, ValueError, ET.ParseError):
            origin = "Verified offline index; live arXiv search was unavailable"
    records = [r for r in records if (constraints["from_year"] or 0)<=r["year"]<=(constraints["to_year"] or 9999)]
    if constraints["latest"]:
        records.sort(key=lambda r:(r["year"],r["id"]),reverse=True)
    limit = min(constraints["count"] if constraints["count"] is not None else 20,20)
    return {"kind":"papers","title":"Research reading list","papers":records[:limit],"origin":origin,
            "constraints":constraints, "live_available":origin.startswith("arXiv") or "no additional matches" in origin}
