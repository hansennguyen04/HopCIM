"""Literature search, 2024-2026: digital SRAM compute-in-memory for keyword spotting, and RISC-V SoCs with CIM.

Runs a fixed set of queries against four scholarly APIs (OpenAlex, Semantic Scholar, arXiv, Crossref), saves every raw
response under raw/, logs every call in queries.csv, and writes the deduplicated, screened records to sources.csv.
Parsing uses the paper-lookup skill's parsers (arxiv_atom.py, openalex_abstract.py). No API key is used; Crossref is
called without mailto (public pool). Screening is automatic on title + abstract and must be checked by hand.
Run from this directory: python3 search.py            (about 28 calls, 2-3 minutes)
"""
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SKILL = os.path.expanduser("~/APlus_Project/.claude/skills/paper-lookup/scripts")
sys.path.insert(0, SKILL)
import arxiv_atom  # noqa: E402
import openalex_abstract  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
YEARS = (2024, 2026)
N = 50                                                     # records per call
UA = "hopcim-litsearch/1.0 (academic literature search)"   # generic client name, no personal contact

# id, topic, plain-text query (OpenAlex, Semantic Scholar, Crossref), arXiv search_query (fielded)
QUERIES = [
    ("A1", "CIM-KWS", "digital SRAM compute-in-memory keyword spotting",
     'all:"compute-in-memory" AND all:SRAM AND all:"keyword spotting"'),
    ("A2", "CIM-KWS", "compute-in-memory keyword spotting",
     'all:"compute-in-memory" AND all:"keyword spotting"'),
    ("A3", "CIM-KWS", "in-memory computing keyword spotting",
     'all:"in-memory computing" AND all:"keyword spotting"'),
    ("A4", "CIM-KWS", "computing-in-memory macro keyword spotting chip",
     'all:"computing-in-memory" AND all:"keyword spotting"'),
    ("B1", "RISC-V-CIM", "RISC-V compute-in-memory SoC",
     'all:"RISC-V" AND all:"compute-in-memory"'),
    ("B2", "RISC-V-CIM", "RISC-V in-memory computing accelerator",
     'all:"RISC-V" AND all:"in-memory computing"'),
    ("B3", "RISC-V-CIM", "RISC-V SRAM computing-in-memory processor",
     'all:"RISC-V" AND all:"computing-in-memory"'),
]

LOG = []


def get(db, qid, url, params, headers=None, raw_name=None, tries=2):
    """One call. A call that succeeded before (raw/<name>.meta.json with status 200) is reused, with its original
    access time, so a rerun repeats only the failed calls."""
    meta_p = os.path.join(RAW, raw_name + ".meta.json") if raw_name else None
    if meta_p and os.path.exists(meta_p):
        meta = json.load(open(meta_p))
        if meta.get("http_status") == 200:
            LOG.append(dict(meta, error=(meta.get("error") or ""), cached="yes"))
            return 200, open(os.path.join(RAW, raw_name), "rb").read()
    full = url + "?" + urllib.parse.urlencode(params, safe=":,")
    req = urllib.request.Request(full, headers={"User-Agent": UA, **(headers or {})})
    when = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    status, body, err = None, b"", ""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                status, body = r.status, r.read()
            err = "" if attempt == 0 else f"succeeded on retry {attempt} after {err}"
            break
        except urllib.error.HTTPError as e:
            status, body, err = e.code, e.read(), f"HTTP {e.code}"
            if e.code in (429, 503) and attempt + 1 < tries:
                wait = int(e.headers.get("Retry-After", "10") or 10)
                time.sleep(min(max(wait, 5), 60))
                continue
            break
        except Exception as e:                              # network error
            err = repr(e)
            break
    if raw_name:
        with open(os.path.join(RAW, raw_name), "wb") as f:
            f.write(body)
    entry = dict(query_id=qid, database=db, endpoint=url, params=json.dumps(params, ensure_ascii=False),
                 accessed_utc=when, http_status=status, error=err, raw_file=raw_name or "", cached="")
    LOG.append(entry)
    if meta_p:
        json.dump({k: v for k, v in entry.items() if k != "cached"}, open(meta_p, "w"), indent=1)
    return status, body


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def rec(**k):
    base = dict(title="", year="", venue="", authors="", doi="", arxiv_id="", url="", abstract="", type="")
    base.update({a: ("" if v is None else v) for a, v in k.items()})
    return base


def openalex(qid, q):
    st, b = get("OpenAlex", qid, "https://api.openalex.org/works",
                {"search": q, "filter": f"publication_year:{YEARS[0]}-{YEARS[1]}", "per_page": N},
                raw_name=f"{qid}_openalex.json")
    out, total = [], None
    if st == 200:
        p = json.loads(b)
        total = p.get("meta", {}).get("count")
        for w in p.get("results", []):
            ab = ""
            if w.get("abstract_inverted_index"):
                ab, _ = openalex_abstract.reconstruct(w["abstract_inverted_index"])
            src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name")
            doi = (w.get("doi") or "").replace("https://doi.org/", "")
            out.append(rec(title=w.get("title"), year=w.get("publication_year"), venue=src,
                           authors="; ".join(a["author"]["display_name"] for a in w.get("authorships", [])[:8]),
                           doi=doi.lower(), url=w.get("id"), abstract=ab, type=w.get("type")))
    return out, total


def s2(qid, q):
    st, b = get("Semantic Scholar", qid, "https://api.semanticscholar.org/graph/v1/paper/search",
                {"query": q, "year": f"{YEARS[0]}-{YEARS[1]}", "limit": N,
                 "fields": "title,year,venue,authors,externalIds,abstract,url,publicationTypes"},
                raw_name=f"{qid}_s2.json")
    out, total = [], None
    if st == 200:
        p = json.loads(b)
        total = p.get("total")
        for w in p.get("data", []) or []:
            ids = w.get("externalIds") or {}
            out.append(rec(title=w.get("title"), year=w.get("year"), venue=w.get("venue"),
                           authors="; ".join(a.get("name", "") for a in (w.get("authors") or [])[:8]),
                           doi=(ids.get("DOI") or "").lower(), arxiv_id=ids.get("ArXiv") or "",
                           url=w.get("url"), abstract=w.get("abstract"),
                           type=",".join(w.get("publicationTypes") or [])))
    return out, total


def arxiv(qid, aq):
    sq = f"({aq}) AND submittedDate:[{YEARS[0]}01010000 TO {YEARS[1]}12312359]"
    st, b = get("arXiv", qid, "https://export.arxiv.org/api/query",
                {"search_query": sq, "start": 0, "max_results": N, "sortBy": "relevance"},
                raw_name=f"{qid}_arxiv.xml")
    time.sleep(3.5)                                          # 1 request per 3 s
    out, total = [], None
    if st == 200 and b.lstrip().startswith(b"<"):
        root = ET.fromstring(b)
        ns = {"a": "http://www.w3.org/2005/Atom", "os": "http://a9.com/-/spec/opensearch/1.1/"}
        t = root.find("os:totalResults", ns)
        total = int(t.text) if t is not None else None
        for e in root.findall("a:entry", ns):
            r = arxiv_atom.parse_entry(e)
            if (r.get("title") or "").strip().lower() == "error":
                LOG[-1]["error"] = "arXiv error feed: " + (r.get("abstract") or "")[:200]
                return [], None
            aid = r.get("arxiv_id") or ""
            out.append(rec(title=r.get("title"), year=(r.get("published") or "")[:4], venue="arXiv",
                           authors="; ".join((r.get("authors") or [])[:8]), doi=(r.get("doi") or "").lower(),
                           arxiv_id=aid, url=f"https://arxiv.org/abs/{aid}", abstract=r.get("abstract"),
                           type="preprint"))
    elif st == 200:
        LOG[-1]["error"] = "non-XML body (throttled?)"
    return out, total


def crossref(qid, q):
    st, b = get("Crossref", qid, "https://api.crossref.org/works",
                {"query.bibliographic": q, "filter": f"from-pub-date:{YEARS[0]},until-pub-date:{YEARS[1]}",
                 "rows": N, "select": "DOI,title,issued,container-title,author,type,abstract"},
                raw_name=f"{qid}_crossref.json")
    time.sleep(1.1)
    out, total = [], None
    if st == 200:
        p = json.loads(b).get("message", {})
        total = p.get("total-results")
        for w in p.get("items", []):
            y = ((w.get("issued") or {}).get("date-parts") or [[None]])[0][0]
            ab = re.sub(r"<[^>]+>", " ", w.get("abstract") or "")
            out.append(rec(title=(w.get("title") or [""])[0], year=y, venue=(w.get("container-title") or [""])[0],
                           authors="; ".join(f"{a.get('given', '')} {a.get('family', '')}".strip()
                                             for a in (w.get("author") or [])[:8]),
                           doi=(w.get("DOI") or "").lower(), url=f"https://doi.org/{w.get('DOI')}",
                           abstract=ab, type=w.get("type")))
    return out, total


CIM = re.compile(r"comput\w*[- ]in[- ]memory|in[- ]memory comput\w*|\bcim\b|\bimc\b|processing[- ]in[- ]memory|"
                 r"\bpim\b|in[- ]sram|compute[- ]in[- ]sram|near[- ]memory", re.I)
KWS = re.compile(r"keyword[- ]spotting|\bkws\b|wake[- ]?up word|wake[- ]word|speech command|voice command|"
                 r"keyword recognition", re.I)
RV = re.compile(r"risc[- ]?v", re.I)
SRAM = re.compile(r"\bsram\b", re.I)
DIGITAL = re.compile(r"\bdigital\b|\bdcim\b|bit[- ]serial", re.I)
ANALOG = re.compile(r"\banalog\w*\b|\bacim\b|charge[- ]domain|current[- ]domain|time[- ]domain", re.I)


def screen(r):
    text = f"{r['title']} {r['abstract']}"
    y = int(r["year"]) if str(r["year"]).isdigit() else None
    tags = []
    if CIM.search(text) and KWS.search(text):
        tags.append("CIM-KWS")
    if RV.search(text) and CIM.search(text):
        tags.append("RISC-V-CIM")
    if y is None or not (YEARS[0] <= y <= YEARS[1]):
        return tags, "exclude", f"year {r['year']} outside {YEARS[0]}-{YEARS[1]}"
    if not tags:
        miss = []
        if not CIM.search(text):
            miss.append("no CIM term")
        if not (KWS.search(text) or RV.search(text)):
            miss.append("no KWS or RISC-V term")
        return tags, "exclude", ("; ".join(miss) or "terms not co-occurring") + (" (no abstract)" if not r["abstract"] else "")
    return tags, "include", "title/abstract match"


def known_ids():
    """DOIs and arXiv ids already cited in the project's literature review (for the in_review column)."""
    s = ""
    for f in ("../LITERATURE_REVIEW.md", "../NOVELTY_SYSTEM.md", "../../figures/lit_data.py"):
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            s += open(p, encoding="utf-8").read().lower()
    return s


def main():
    os.makedirs(RAW, exist_ok=True)
    merged = {}
    for qid, topic, q, aq in QUERIES:
        for db, fn, arg in (("OpenAlex", openalex, q), ("Semantic Scholar", s2, q), ("arXiv", arxiv, aq),
                            ("Crossref", crossref, q)):
            recs, total = fn(qid, arg)
            LOG[-1].update(query_topic=topic, query_text=arg, reported_total=total if total is not None else "",
                           retrieved=len(recs))
            print(f"{qid} {db:16s} status {LOG[-1]['http_status']} total {total} retrieved {len(recs)} {LOG[-1]['error']}",
                  flush=True)
            for rank, r in enumerate(recs, 1):
                key = ("doi:" + r["doi"]) if r["doi"] else ("arxiv:" + r["arxiv_id"]) if r["arxiv_id"] \
                    else ("title:" + norm_title(r["title"]))
                tkey = "title:" + norm_title(r["title"])
                hit = merged.get(key) or next((m for m in merged.values() if m["_tkey"] == tkey), None)
                if hit is None:
                    hit = dict(r, _tkey=tkey, found_by=[])
                    merged[key] = hit
                else:
                    for f in ("doi", "arxiv_id", "abstract", "venue", "authors"):
                        if not hit[f] and r[f]:
                            hit[f] = r[f]
                hit["found_by"].append(f"{qid}/{db}#{rank}")
            if db == "Semantic Scholar" and not LOG[-1].get("cached"):
                time.sleep(20)                               # shared pool without a key: 429s at shorter spacing
    known = known_ids()
    rows = []
    for m in merged.values():
        tags, dec, why = screen(m)
        ids = [x for x in (m["doi"], m["arxiv_id"]) if x]
        rows.append(dict(
            screen=dec, screen_reason=why, topics=";".join(tags),
            sram_mentioned="yes" if SRAM.search(m["title"] + " " + m["abstract"]) else "",
            digital_mentioned="yes" if DIGITAL.search(m["title"] + " " + m["abstract"]) else "",
            analog_mentioned="yes" if ANALOG.search(m["title"] + " " + m["abstract"]) else "",
            in_lit_review="yes" if any(i.lower() in known for i in ids) else "",
            year=m["year"], title=re.sub(r"\s+", " ", m["title"] or "").strip(), authors=m["authors"],
            venue=m["venue"], type=m["type"], doi=m["doi"], arxiv_id=m["arxiv_id"], url=m["url"],
            n_hits=len(m["found_by"]), found_by=" | ".join(m["found_by"]),
            has_abstract="yes" if m["abstract"] else "no"))
    rows.sort(key=lambda r: (r["screen"] != "include", r["topics"], -r["n_hits"], str(r["year"])))
    with open(os.path.join(HERE, "sources.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    cols = ["query_id", "query_topic", "database", "query_text", "endpoint", "params", "accessed_utc", "http_status",
            "error", "reported_total", "retrieved", "raw_file", "cached"]
    with open(os.path.join(HERE, "queries.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(LOG)
    inc = [r for r in rows if r["screen"] == "include"]
    print(f"calls {len(LOG)}; unique records {len(rows)}; included {len(inc)} "
          f"(CIM-KWS {sum('CIM-KWS' in r['topics'] for r in inc)}, RISC-V-CIM {sum('RISC-V-CIM' in r['topics'] for r in inc)})")


if __name__ == "__main__":
    main()
