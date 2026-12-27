"""Search for earlier formal proofs of accelerator timing, 2026-12-19. OpenAlex (title and abstract), arXiv, Semantic Scholar. No personal data is sent."""
import json, sys, time, urllib.parse, urllib.request, re, os
import xml.etree.ElementTree as ET
D=os.path.dirname(os.path.abspath(__file__)); UA={"User-Agent":"literature-search/1.0"}
def get(u):
    for k in range(2):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read()
        except Exception as e:
            err=str(e); time.sleep(6)
    return ("ERR "+err).encode()
OA=[('O1','"formal verification" AND accelerator AND (latency OR timing OR "cycle count" OR performance) AND ("neural network" OR "deep learning" OR "machine learning")'),
    ('O2','("formally verify" OR "formally verified" OR "formal proof" OR "model checking") AND hardware AND ("latency bound" OR "worst-case latency" OR "exact latency" OR "cycle count" OR "performance bound")'),
    ('O3','("performance interface" OR "latency petri net" OR "timing contract" OR "timing interface" OR "latency contract") AND (hardware OR accelerator OR RTL)'),
    ('O4','("worst-case execution time" OR WCET) AND (RTL OR "register transfer level" OR "hardware design") AND ("model checking" OR "formal verification" OR induction OR proof)'),
    ('O5','("cycle-accurate model" OR "timing model" OR "performance model") AND (RTL OR hardware) AND ("equivalence checking" OR refinement OR "formally proven" OR "formal equivalence")'),
    ('O6','("temporal induction" OR "k-induction" OR IC3 OR "property directed reachability") AND (latency OR throughput OR performance) AND hardware'),
    ('O7','("in-memory computing" OR "compute-in-memory" OR "processing-in-memory") AND ("formal verification" OR "model checking" OR "theorem proving")'),
    ('O8','("systolic array" OR "dataflow accelerator" OR "tensor accelerator") AND ("formal verification" OR "formally verified" OR "refinement proof" OR "model checking")'),
    ('O9','("timing predictable" OR "timing predictability" OR "timing anomaly") AND ("formally verified" OR "formal proof" OR "machine-checked") AND (processor OR accelerator OR pipeline)'),
    ('O10','("quantitative properties" OR "performance verification") AND RTL AND ("formal" OR "model checking") AND (latency OR cycles)')]
AX=[('A1','all:"formal verification" AND all:accelerator AND (all:latency OR all:cycles)'),('A2','(all:"formally verified" OR all:"formal proof") AND all:RTL AND (all:latency OR all:timing) AND cat:cs.AR'),
    ('A3','all:"timing contract" OR all:"performance interface" OR all:"latency petri"'),('A4','cat:cs.AR AND all:"model checking" AND (all:performance OR all:latency)'),('A5','cat:cs.AR AND all:"cycle-accurate" AND (all:"equivalence checking" OR all:"formally" )'),
    ('A6','cat:cs.AR AND (all:"neural network accelerator" OR all:"deep learning accelerator") AND all:"formal verification"')]
S2=[('S1','formal verification of latency of neural network accelerator RTL'),('S2','formally proving cycle count of hardware accelerator'),('S3','formal verification of performance model against RTL'),('S4','RTL model checking worst-case latency bound hardware'),
    ('S5','machine-checked proof timing hardware accelerator pipeline cycles'),('S6','verify timing contract of hardware module RTL formal')]
def rec(src,q,t,y,v,doi,c,ab): return dict(src=src,q=q,title=t,year=y,venue=v,doi=doi,cites=c,abstract=(ab or "")[:1800])
rows=[]; log=[]
for q,s in OA:
    u="https://api.openalex.org/works?per-page=50&sort=relevance_score:desc&filter=title_and_abstract.search:"+urllib.parse.quote(s)+"&select=title,publication_year,primary_location,doi,cited_by_count,abstract_inverted_index"
    b=get(u); 
    try: j=json.loads(b)
    except Exception: log.append((q,s,"ERROR "+b[:120].decode(errors="replace"),0)); continue
    log.append((q,s,j["meta"]["count"] if "meta" in j else str(j)[:150],len(j.get("results",[]))))
    for w in j.get("results",[]):
        inv=w.get("abstract_inverted_index") or {}; pos=sorted((p,k) for k,ps in inv.items() for p in ps)
        rows.append(rec("OpenAlex",q,w["title"],w["publication_year"],((w.get("primary_location") or {}).get("source") or {}).get("display_name"),w["doi"],w["cited_by_count"]," ".join(k for _,k in pos)))
    time.sleep(1)
for q,s in AX:
    b=get("https://export.arxiv.org/api/query?max_results=40&sortBy=relevance&search_query="+urllib.parse.quote(s)); time.sleep(3.5)
    try: r=ET.fromstring(b)
    except Exception: log.append((q,s,"ERROR "+b[:100].decode(errors="replace"),0)); continue
    ns={"a":"http://www.w3.org/2005/Atom","o":"http://a9.com/-/spec/opensearch/1.1/"}; es=r.findall("a:entry",ns); log.append((q,s,int(r.find("o:totalResults",ns).text),len(es)))
    for e in es: rows.append(rec("arXiv",q," ".join(e.find("a:title",ns).text.split()),e.find("a:published",ns).text[:4],"arXiv",e.find("a:id",ns).text,None," ".join(e.find("a:summary",ns).text.split())))
for q,s in S2:
    b=get("https://api.semanticscholar.org/graph/v1/paper/search?limit=40&fields=title,year,venue,externalIds,citationCount,abstract&query="+urllib.parse.quote(s)); time.sleep(4)
    try: j=json.loads(b); assert "data" in j
    except Exception: log.append((q,s,"ERROR "+b[:100].decode(errors="replace"),0)); continue
    log.append((q,s,j["total"],len(j["data"])))
    for w in j["data"]: rows.append(rec("S2",q,w["title"],w["year"],w["venue"],(w.get("externalIds") or {}).get("DOI"),w["citationCount"],w["abstract"]))
json.dump(dict(date="2026-12-19",log=log,rows=rows),open(D+"/raw_1.json","w"),indent=1)
for l in log: print(l[0],"total",l[2],"read",l[3],"|",l[1][:110])
seen={}
for r in rows:
    k=re.sub(r"\W+","",(r["title"] or "").lower())[:80]
    if k in seen: seen[k]["qs"].append(r["q"]); seen[k]["abstract"]=seen[k]["abstract"] or r["abstract"]
    else: seen[k]=dict(r,qs=[r["q"]])
json.dump(list(seen.values()),open(D+"/unique_1.json","w"),indent=1); print(len(rows),"records,",len(seen),"unique")
