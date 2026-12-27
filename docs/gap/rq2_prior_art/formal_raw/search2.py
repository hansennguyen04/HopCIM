"""Second round, 2026-12-19: the Semantic Scholar queries that were refused, and follow-ups on the first round's hits."""
import json, sys, time, urllib.parse, os
D=os.path.dirname(os.path.abspath(__file__)); src=open(D+"/search.py").read().split("rows=[]; log=[]")[0]; exec(src)
rows=[]; log=[]
Q=[x for x in S2 if x[0]!="S3"]+[("S7","assessing performance of a hardware design using formal verification cycles between events"),("S8","formal verification of latency and throughput properties of RTL pipeline"),
   ("S9","worst-case latency network-on-chip RTL model checking induction proof"),("S10","formally verified timing predictable processor core RTL")]
for q,s in Q:
    for k in range(4):
        b=get("https://api.semanticscholar.org/graph/v1/paper/search?limit=40&fields=title,year,venue,externalIds,citationCount,abstract&query="+urllib.parse.quote(s))
        try: j=json.loads(b); assert "data" in j; break
        except Exception: j=None; time.sleep(12)
    log.append((q,s,j["total"] if j else "ERROR "+b[:80].decode(errors="replace"),len(j["data"]) if j else 0))
    for w in (j["data"] if j else []): rows.append(rec("S2",q,w["title"],w["year"],w["venue"],(w.get("externalIds") or {}).get("DOI"),w["citationCount"],w["abstract"]))
    time.sleep(4)
json.dump(dict(date="2026-12-19",log=log,rows=rows),open(D+"/raw_2.json","w"),indent=1)
for l in log: print(l[0],"total",l[2],"read",l[3],"|",l[1])
seen=set()
for r in rows:
    k=(r["title"] or "").lower()[:80]
    if k in seen: continue
    seen.add(k); print(r["year"],r["q"],"|",r["title"][:130],"|",(r["venue"] or "")[:28])
