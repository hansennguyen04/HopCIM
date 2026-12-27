#!/usr/bin/env python3
"""Systematic prior-art screen: FFT / MFCC / audio front-end computed on CIM.

OpenAlex (title + abstract + some full text) is queried with several query
families; every hit is screened automatically for (a CIM/PIM term) AND
(an FFT/DFT/Fourier or MFCC/mel/spectrogram term) in title or abstract.
Survivors are written for manual review. IEEE Xplore's own search endpoint
rejects scripted requests (HTTP 418), so the equivalent IEEE query strings are
printed for manual re-run in the Xplore UI.
"""
import json, re, sys, time, urllib.parse, urllib.request

QUERIES = [
    "compute-in-memory FFT", "computing-in-memory FFT", "in-memory computing FFT",
    "compute-in-memory fast Fourier transform", "in-memory computing discrete Fourier transform",
    "processing-in-memory FFT", "computing-in-memory DFT", "SRAM computing-in-memory Fourier",
    "compute-in-memory MFCC", "computing-in-memory MFCC keyword spotting",
    "in-memory computing feature extraction keyword spotting", "computing-in-memory mel filter bank",
    "in-memory computing spectrogram audio", "compute-in-memory audio front-end",
    "processing-in-memory speech feature extraction", "memristor crossbar Fourier transform",
    "near-memory computing FFT accelerator", "digital compute-in-memory signal processing FFT",
    "keyword spotting processor FFT MFCC computing-in-memory macro",
]
CIM = re.compile(r"(in[- ]memory|in[- ]sram|computing[- ]on[- ]memory|processing[- ]in[- ]memory|"
                 r"compute[- ]in[- ]memory|computing[- ]in[- ]memory|computation[- ]in[- ]memory|\bcim\b|\bpim\b|"
                 r"\bimc\b|crossbar|memristi|near[- ]memory)", re.I)
SIG = re.compile(r"(\bfft\b|fast fourier|\bdft\b|fourier|\bmfcc|mel[- ]|mel frequency|spectrogram|filter ?bank|"
                 r"feature extraction)", re.I)


def get(url):
    for _ in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "kwsgate/1.0 (mailto:none)"}), timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            time.sleep(3)
    return {}


def abstract(w):
    inv = w.get("abstract_inverted_index") or {}
    pos = {}
    for word, idx in inv.items():
        for i in idx:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def main(out):
    seen, rows = set(), []
    for q in QUERIES:
        for page in (1, 2):
            url = ("https://api.openalex.org/works?search=" + urllib.parse.quote(q) +
                   f"&per-page=50&page={page}&select=id,display_name,publication_year,doi,primary_location,abstract_inverted_index")
            d = get(url)
            for w in d.get("results", []):
                if w["id"] in seen:
                    continue
                seen.add(w["id"])
                ab = abstract(w)
                text = (w["display_name"] or "") + " " + ab
                if CIM.search(text) and SIG.search(text):
                    src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name")
                    rows.append(dict(year=w["publication_year"], title=w["display_name"], venue=src,
                                     doi=w.get("doi"), ieee=bool(w.get("doi") and "10.1109/" in w["doi"]),
                                     audio=bool(re.search(r"(keyword|speech|audio|voice|acoustic|sound)", text, re.I)),
                                     abstract=ab))
            time.sleep(0.3)
    rows.sort(key=lambda r: (-r["audio"], -(r["year"] or 0)))
    json.dump(dict(queries=QUERIES, screened_unique=len(seen), survivors=rows), open(out, "w"), indent=1)
    print(f"unique works screened: {len(seen)}; survivors (CIM term + FFT/MFCC term): {len(rows)}; "
          f"with an audio/speech term: {sum(r['audio'] for r in rows)}; IEEE DOIs among survivors: {sum(r['ieee'] for r in rows)}")
    for r in rows:
        print(f"{'A' if r['audio'] else ' '} {'IEEE' if r['ieee'] else '    '} {r['year']} | {r['title'][:110]} | {r['venue']} | {r['doi']}")
    print("\nIEEE Xplore manual query strings (Command Search):")
    print('("compute-in-memory" OR "computing-in-memory" OR "in-memory computing" OR "computing-on-memory" OR "processing-in-memory") '
          'AND (FFT OR "Fourier" OR MFCC OR "Mel" OR spectrogram) AND ("keyword spotting" OR speech OR audio)')
    print('("compute-in-memory" OR "computing-in-memory" OR "in-memory computing") AND ("FFT" OR "fast Fourier transform" OR "DFT")')


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "lit_search_results.json")
