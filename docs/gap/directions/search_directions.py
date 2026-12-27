"""Prior-art search for candidate HopCIM paper directions (2016-2026). Reuses ../search.py's API clients (cached raw/).
Run here: python3 search_directions.py   -> queries.csv (every call), records.csv (deduplicated, not screened)"""
import csv, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import search as S
S.RAW = os.path.join(HERE, "raw"); S.YEARS = (2016, 2026); S.N = 25
Q = [
 ("D1", "ABFT on CIM", "algorithm-based fault tolerance checksum compute-in-memory", '(all:"compute-in-memory" OR all:"in-memory computing" OR all:"computing-in-memory") AND (all:checksum OR all:"algorithm-based fault tolerance" OR all:ABFT)'),
 ("D2", "low-voltage CIM errors", "digital compute-in-memory low voltage SRAM bit errors error detection correction", '(all:"compute-in-memory" OR all:"computing-in-memory") AND all:SRAM AND (all:"error correction" OR all:"bit error" OR all:"fault tolerant")'),
 ("D3", "undervolted DNN accelerator with ABFT", "voltage underscaling neural network accelerator checksum error detection recovery", 'all:accelerator AND (all:undervolting OR all:"voltage scaling" OR all:"voltage underscaling") AND (all:checksum OR all:ABFT OR all:"algorithm-based fault tolerance" OR all:resilience)'),
 ("D4", "numerical fidelity of deployment", "bit-exact deployment quantized neural network accelerator numerical mismatch validation", '(all:"bit-exact" OR all:"bit-accurate") AND all:quantized AND all:accelerator'),
 ("D5", "formal / translation validation", "formal verification equivalence checking machine learning accelerator compiler translation validation", '(all:"translation validation" OR all:"equivalence checking" OR all:"formal verification") AND all:accelerator AND (all:"deep learning" OR all:"machine learning" OR all:"neural network")'),
 ("D6", "leakage / duty cycle of CIM", "compute-in-memory system-level energy leakage duty cycle always-on TinyML break-even", '(all:"compute-in-memory" OR all:"in-memory computing") AND (all:leakage OR all:"duty cycle" OR all:"always-on") AND (all:TinyML OR all:edge)'),
 ("D7", "system-level CIM modelling", "compute-in-memory system-level modeling end-to-end macro efficiency versus system efficiency", '(all:"compute-in-memory" OR all:"in-memory computing") AND (all:"system-level" OR all:"full-stack") AND (all:modeling OR all:benchmarking)'),
 ("D8", "weight integrity / bit-flip detection", "run-time detection of weight bit-flip neural network checksum integrity accelerator", 'all:"bit-flip" AND all:"neural network" AND (all:checksum OR all:detection) AND (all:accelerator OR all:memory)'),
]
Q2 = [
 ("E1", "memory-to-compute ratio of digital CIM", "digital compute-in-memory design space exploration memory-to-compute ratio storage compute density", '(all:"compute-in-memory" OR all:"computing-in-memory" OR all:"in-memory computing") AND all:digital AND (all:"compute ratio" OR all:"compute density" OR all:"storage capacity" OR all:"design space exploration")'),
 ("E2", "CIM versus conventional accelerator", "when is compute-in-memory beneficial comparison with conventional digital accelerator systolic array energy", '(all:"compute-in-memory" OR all:"compute in memory" OR all:"in-memory computing") AND (all:"systolic array" OR all:"digital accelerator") AND (all:when OR all:compare) AND all:energy'),
 ("E3", "leakage or idle power of CIM", "leakage power compute-in-memory macro idle standby power gating digital CIM", '(all:"compute-in-memory" OR all:"computing-in-memory" OR all:"in-memory computing") AND all:SRAM AND (all:leakage OR all:"static power" OR all:"power gating" OR all:"idle power")'),
 ("E4", "duty-cycled inference energy", "duty-cycled TinyML inference idle energy dominates accelerator leakage event rate", '(all:"duty-cycled" OR all:"duty cycling" OR all:"idle power" OR all:"idle energy") AND all:inference AND (all:accelerator OR all:TinyML)'),
 ("E5", "requantisation cost and exactness", "integer-only requantization hardware cost accuracy approximate requantization accelerator", '(all:requantization OR all:requantisation) AND (all:hardware OR all:accelerator)'),
]
def main(Q=Q, suffix=''):
    os.makedirs(S.RAW, exist_ok=True); merged = {}
    for qid, topic, q, aq in Q:
        for db, fn, arg in (("OpenAlex", S.openalex, q), ("Semantic Scholar", S.s2, q), ("arXiv", S.arxiv, aq), ("Crossref", S.crossref, q)):
            recs, total = fn(qid, arg)
            S.LOG[-1].update(query_topic=topic, query_text=arg, reported_total="" if total is None else total, retrieved=len(recs))
            print(qid, db, S.LOG[-1]["http_status"], total, len(recs), S.LOG[-1]["error"], flush=True)
            for rank, r in enumerate(recs, 1):
                k = S.norm_title(r["title"])
                h = merged.setdefault(k, dict(r, found_by=[]))
                for f in ("doi", "arxiv_id", "abstract", "venue"):
                    h[f] = h[f] or r[f]
                h["found_by"].append(f"{qid}/{db}#{rank}")
    rows = [dict(year=m["year"], title=re.sub(r"\s+", " ", m["title"] or "").strip(), venue=m["venue"], doi=m["doi"], arxiv_id=m["arxiv_id"],
                 authors=m["authors"], n_hits=len(m["found_by"]), found_by=" | ".join(m["found_by"]), abstract=re.sub(r"\s+", " ", m["abstract"] or "")) for m in merged.values()]
    rows.sort(key=lambda r: (-r["n_hits"], str(r["year"])))
    for name, data, cols in ((f"records{suffix}.csv", rows, list(rows[0])), (f"queries{suffix}.csv", S.LOG, ["query_id","query_topic","database","query_text","endpoint","params","accessed_utc","http_status","error","reported_total","retrieved","raw_file"])):
        with open(os.path.join(HERE, name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(data)
    print(len(S.LOG), "calls,", len(rows), "records")
if __name__ == "__main__":
    main(Q2, "_round2") if "2" in sys.argv[1:] else main()
