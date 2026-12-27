"""Collect the title/abstract text of the appraised records (core + KWS-related) into appraisal_texts.json.
Abstracts come from raw/ (search.py); a record without one gets one OpenAlex lookup by DOI (logged in
abstract_lookups.csv; free single-entity calls). Text is third-party data: read, never executed."""
import csv, datetime as dt, glob, json, os, re, sys, time, urllib.request, urllib.error, urllib.parse
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.expanduser("~/APlus_Project/.claude/skills/paper-lookup/scripts"))
import openalex_abstract
HERE = os.path.dirname(os.path.abspath(__file__))
KWS_RELATED = {"KWS chip", "KWS FPGA", "KWS front-end", "RISC-V KWS", "compiler (DIANA)", "CIM (KWS benchmark)", "neuromorphic"}
def k(t): return re.sub(r"[^a-z0-9]", "", (t or "").lower())
ab = {}
for f in glob.glob(os.path.join(HERE, "raw/*_openalex.json")):
    for w in json.load(open(f)).get("results", []):
        if w.get("abstract_inverted_index"): ab.setdefault(k(w["title"]), openalex_abstract.reconstruct(w["abstract_inverted_index"])[0])
for f in glob.glob(os.path.join(HERE, "raw/*_s2.json")):
    try: d = json.load(open(f)).get("data") or []
    except Exception: d = []
    for w in d:
        if w.get("abstract"): ab.setdefault(k(w["title"]), w["abstract"])
for f in glob.glob(os.path.join(HERE, "raw/*_crossref.json")):
    for w in json.load(open(f))["message"]["items"]:
        if w.get("abstract"): ab.setdefault(k((w.get("title") or [""])[0]), re.sub(r"<[^>]+>", " ", w["abstract"]))
ns = {"a": "http://www.w3.org/2005/Atom"}
for f in glob.glob(os.path.join(HERE, "raw/*_arxiv.xml")):
    for e in ET.parse(f).getroot().findall("a:entry", ns):
        ab.setdefault(k(e.findtext("a:title", namespaces=ns)), " ".join((e.findtext("a:summary", namespaces=ns) or "").split()))
rows = [r for r in csv.DictReader(open(os.path.join(HERE, "sources.csv")))
        if r["relevance"] == "core" or (r["relevance"] == "related" and r["group"] in KWS_RELATED)]
log = []
out = []
for r in rows:
    a = ab.get(k(r["title"]), "")
    src = "search abstract" if a else ""
    if not a and r["doi"]:
        url = "https://api.openalex.org/works/doi:" + urllib.parse.quote(r["doi"], safe="/")
        when = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        st, err = None, ""
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "hopcim-litsearch/1.0"}), timeout=30) as resp:
                st, w = resp.status, json.loads(resp.read())
            if w.get("abstract_inverted_index"):
                a = openalex_abstract.reconstruct(w["abstract_inverted_index"])[0]; src = "OpenAlex DOI lookup"
            else:
                err = "no abstract in OpenAlex"
        except urllib.error.HTTPError as e:
            st, err = e.code, f"HTTP {e.code}"
        log.append(dict(doi=r["doi"], endpoint=url, accessed_utc=when, http_status=st, result=err or "abstract found"))
        time.sleep(0.5)
    out.append(dict(title=r["title"], year=r["year"], venue=r["venue"], doi=r["doi"], arxiv_id=r["arxiv_id"],
                    relevance=r["relevance"], group=r["group"], abstract=a, abstract_source=src or "none"))
json.dump(out, open(os.path.join(HERE, "appraisal_texts.json"), "w"), indent=1, ensure_ascii=False)
with open(os.path.join(HERE, "abstract_lookups.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["doi", "endpoint", "accessed_utc", "http_status", "result"]); w.writeheader(); w.writerows(log)
print(len(out), "records;", sum(1 for o in out if o["abstract"]), "with an abstract;", len(log), "lookups:", [l["result"] for l in log])
