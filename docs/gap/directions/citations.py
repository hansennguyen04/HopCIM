"""Citation chaining (OpenAlex): works citing the CIM cost-model papers, filtered for leakage / idle / duty cycle. -> citing.csv"""
import csv, json, re, sys, time, urllib.parse, urllib.request, datetime as dt
sys.path.insert(0, "/home/hansen0411/APlus_Project/.claude/skills/paper-lookup/scripts")
import openalex_abstract as oa
UA = {"User-Agent": "hopcim-litsearch/1.0 (academic literature search)"}
def get(u):
    time.sleep(0.5); return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
SEEDS = {"Houshmand ICCAD 2023": "10.1109/iccad57390.2023.10323763", "Houshmand arXiv 2305.18335": "10.48550/arxiv.2305.18335",
         "CiMLoop ISPASS 2024": "10.1109/ispass61541.2024.00012", "WWW-CiM 2312.15896": "10.48550/arxiv.2312.15896",
         "nvSRAM always-on SoC 2024": "10.1109/tcsi.2024.3368453", "iMCU JSSC 2024": None}
rows = []
for name, doi in SEEDS.items():
    try:
        w = get(f"https://api.openalex.org/works/doi:{doi}") if doi else get("https://api.openalex.org/works?filter=title.search:" + urllib.parse.quote("iMCU digital in-memory computing microcontroller"))["results"][0]
    except Exception as e:
        print(name, "FAILED", e); continue
    wid = w["id"].rsplit("/", 1)[1]; n = 0; page = 1
    while True:
        p = get(f"https://api.openalex.org/works?filter=cites:{wid}&per_page=200&page={page}")
        for c in p["results"]:
            ab = oa.reconstruct(c["abstract_inverted_index"])[0] if c.get("abstract_inverted_index") else ""
            rows.append(dict(seed=name, year=c["publication_year"], title=c["title"], doi=(c.get("doi") or "").replace("https://doi.org/", ""), abstract=ab)); n += 1
        if page * 200 >= p["meta"]["count"]: break
        page += 1
    print(name, "|", w["title"][:80], "| citing:", p["meta"]["count"], "retrieved", n)
with open("citing.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
seen = set()
for r in rows:
    t = f"{r['title']} {r['abstract']}"
    if r["title"] not in seen and re.search(r"leakage|static power|idle|duty[- ]cycl|always-on|standby|power[- ]gat", t, re.I):
        seen.add(r["title"]); s = re.search(r".{90}(leakage|static power|idle|duty[- ]cycl|always-on|standby|power[- ]gat).{110}", t, re.I)
        print(f"  {r['year']} {r['title'][:110]} [{r['doi']}]\n       ...{s[0] if s else ''}")
print(len(rows), "citing records;", dt.date.today())
