"""Third round, 2026-12-19: follow-ups in OpenAlex in place of the refused Semantic Scholar queries."""
import json, os, time, urllib.parse
D=os.path.dirname(os.path.abspath(__file__)); exec(open(D+"/search.py").read().split("rows=[]; log=[]")[0])
Q=[("O11",'"performance verification" AND ("network-on-chip" OR "on-chip" OR NoC) AND (formal OR "model checking" OR proof)'),
   ("O12",'("latency bounds" OR "end-to-end latency" OR "bounded latency") AND ("model checking" OR "inductive invariant" OR "inductive invariants") AND (RTL OR circuit OR hardware OR microarchitecture)'),
   ("O13",'("cycle-accurate" OR "cycle accurate" OR "cycle-exact") AND ("formally verified" OR "formal verification" OR "machine-checked" OR "proof assistant" OR Coq) AND (hardware OR processor OR RTL)'),
   ("O14",'("instruction latency" OR "instruction timing" OR "execution time") AND ("formal verification" OR "formally verify" OR "model checking") AND RTL'),
   ("O15",'("provably" OR "formally verified") AND ("timing-predictable" OR "time-predictable" OR "predictable timing") AND (hardware OR processor OR accelerator OR core)'),
   ("O16",'("deep learning accelerator" OR "neural network accelerator" OR NVDLA OR "machine learning accelerator") AND ("formal property verification" OR "theorem proving" OR "equivalence checking" OR "refinement checking")'),
   ("O17",'("static scheduling" OR "statically scheduled" OR schedule) AND accelerator AND ("formally verified" OR "formal verification" OR "translation validation" OR "equivalence checking") AND (cycle OR latency)'),
   ("O18",'("high-level synthesis") AND (latency OR "cycle count") AND ("formally verified" OR "formal proof" OR "proven correct")'),
   ("O19",'("pre-silicon" OR RTL) AND ("performance bugs" OR "performance bug" OR "performance correctness") AND (formal OR verification)')]
rows=[]; log=[]
for q,s in Q:
    b=get("https://api.openalex.org/works?per-page=50&sort=relevance_score:desc&filter=title_and_abstract.search:"+urllib.parse.quote(s)+"&select=title,publication_year,primary_location,doi,cited_by_count,abstract_inverted_index")
    try: j=json.loads(b)
    except Exception: log.append((q,s,"ERROR "+b[:100].decode(errors="replace"),0)); continue
    log.append((q,s,j["meta"]["count"],len(j["results"])))
    for w in j["results"]:
        inv=w.get("abstract_inverted_index") or {}; pos=sorted((p,k) for k,ps in inv.items() for p in ps)
        rows.append(rec("OpenAlex",q,w["title"],w["publication_year"],((w.get("primary_location") or {}).get("source") or {}).get("display_name"),w["doi"],w["cited_by_count"]," ".join(k for _,k in pos)))
    time.sleep(1)
json.dump(dict(date="2026-12-19",log=log,rows=rows),open(D+"/raw_3.json","w"),indent=1)
for l in log: print(l[0],"total",l[2],"read",l[3])
seen=set()
for r in rows:
    k=(r["title"] or "").lower()[:80]
    if k not in seen: seen.add(k); print(r["year"],r["q"],"|",(r["title"] or "")[:120],"|",(r["venue"] or "")[:26])
