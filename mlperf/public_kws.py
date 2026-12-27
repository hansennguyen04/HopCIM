#!/usr/bin/env python3
"""MLPerf Tiny's published keyword-spotting results, from MLCommons' result repositories, next to HopCIM's.

Reads sparse clones of github.com/mlcommons/tiny_results_v{0.5,...,1.3} (only systems/*.json and the kws result
files: see the clone commands below), and for every KWS submission takes the runner's own numbers: the median
throughput (performance mode; latency = 1 / throughput), the top-1 accuracy (accuracy mode) and, where measured,
the median energy per inference, with the processor, accelerator and clocks the submitter's system description
states. Cycles per inference = latency x the stated clock: a normalisation, not a speed (see MLPERF_TINY.md §9).
Writes mlperf/public_kws_results.json (every row, with each repository's commit) and prints the rows.

  git clone --filter=blob:none --no-checkout https://github.com/mlcommons/tiny_results_v1.3 ...; then in each:
  git sparse-checkout set --no-cone '/*/*/systems/*.json' '/*/*/results/*/kws/*/result*.txt' \\
      '/*/*/results/*/kws/*/*/result*.txt' '/README.md' && git checkout
  python3 mlperf/public_kws.py [<directory holding the clones>]     (default ~/APlus_Project/mlperf_tiny/results)
"""
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "public_kws_results.json")


def system_json(path):
    """Some submitters' JSON files do not parse (comments, trailing commas): read the string fields instead."""
    text = open(path, errors="replace").read()
    try:
        return json.loads(text)
    except ValueError:
        return {k: v for k, v in re.findall(r'"([^"]+)"\s*:\s*"([^"]*)"', text)}


def mhz(text):
    """the first clock in a 'Frequencies' field, in MHz, as [low, high] ('100-143MHz' is a range; None if no clock
    is stated)"""
    m = re.search(r"([\d.]+)(?:\s*-\s*([\d.]+))?\s*([GMk]?)hz", text or "", re.I)
    if not m:
        return None
    f = {"g": 1e3, "m": 1.0, "k": 1e-3, "": 1e-6}[m.group(3).lower()]
    return [float(m.group(1)) * f, float(m.group(2) or m.group(1)) * f]


def norm(name):
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("system_description", ""))


def first(pattern, files):
    for f in files:
        m = re.search(pattern, open(f, errors="replace").read())
        if m:
            return m
    return None


def main():
    root = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/APlus_Project/mlperf_tiny/results")
    repos, rows = {}, []
    for repo in sorted(glob.glob(os.path.join(root, "tiny_results_v*"))):
        ver = os.path.basename(repo).replace("tiny_results_", "")
        repos[ver] = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        perf_dirs = glob.glob(os.path.join(repo, "*", "*", "results", "*", "kws", "performance")) + \
            glob.glob(os.path.join(repo, "*", "*", "results", "*", "kws", "*", "performance"))   # <impl>/performance (v0.7 open)
        for perf_dir in sorted(perf_dirs):
            parts = os.path.relpath(perf_dir, repo).split(os.sep)
            division, org, sysid = parts[0], parts[1], parts[3]
            perf = sorted(glob.glob(os.path.join(perf_dir, "**", "result*.txt"), recursive=True))
            m = first(r"Median throughput is\s+([\d.]+)", perf)
            if not m:
                continue
            thr = float(m.group(1))
            kws = os.path.dirname(perf_dir)
            acc = first(r"Top[- ]?1%?\s*[=:]\s*([\d.]+)", sorted(glob.glob(os.path.join(kws, "accuracy", "**", "result*.txt"), recursive=True)))
            en = first(r"Median energy (?:cost )?is\s+([\d.]+)\s*(\w+)",
                       sorted(glob.glob(os.path.join(kws, "energy", "**", "result*.txt"), recursive=True) +
                              glob.glob(os.path.join(kws, "power", "**", "result*.txt"), recursive=True)))
            sj = {}
            cands = glob.glob(os.path.join(repo, division, org, "systems", "*.json"))
            name = lambda c: norm(os.path.splitext(os.path.basename(c))[0])   # noqa: E731
            exact = [c for c in cands if name(c) == norm(sysid)]
            loose = [c for c in cands if norm(sysid).startswith(name(c)) or name(c).startswith(norm(sysid))]
            # e.g. system_description_arty.json for arty-a7-100t, Nucleo_L4R5ZI_System_Description.json for Nucleo-L4R5ZI
            if exact or len(loose) == 1:
                sj = system_json((exact or loose)[0])
            pf, af = mhz(sj.get("Processor(s) Frequencies")), mhz(sj.get("Accelerator(s) Frequencies"))
            lat_ms = 1e3 / thr
            rows.append({
                "round": ver, "division": division, "submitter": org, "system": sysid,
                "board": sj.get("Board Name", ""), "processor": sj.get("Processor(s) Name", ""),
                "processor_mhz": pf, "accelerator": sj.get("Accelerator", "") or sj.get("Accelerator(s) Name", ""),
                "accelerator_mhz": af, "framework": sj.get("Inference Framework", ""),
                "median_throughput_inf_s": thr, "latency_ms": round(lat_ms, 4),
                "top1_percent": float(acc.group(1)) if acc else None,
                "median_energy": f"{en.group(1)} {en.group(2)}" if en else None,
                "kcycles_at_processor_clock": [round(lat_ms * f, 1) for f in pf] if pf else None,
                "kcycles_at_accelerator_clock": [round(lat_ms * f, 1) for f in af] if af else None,
                "files": os.path.relpath(kws, root),
            })
    json.dump({"source": "github.com/mlcommons/tiny_results_v*", "commits": repos, "rows": rows}, open(OUT, "w"), indent=1)
    for r in rows:
        kc = r["kcycles_at_accelerator_clock"] or r["kcycles_at_processor_clock"]
        kcs = "" if kc is None else "-".join(f"{k:,.0f}" for k in sorted(set(kc))) + " kcyc"
        print(f"{r['round']:5s} {r['division']:6s} {r['submitter'][:18]:18s} {r['system'][:34]:34s} {r['latency_ms']:10.3f} ms "
              f"top1 {r['top1_percent']}  {r['processor'][:28]:28s} {r['processor_mhz']} MHz  acc {r['accelerator'][:22]} "
              f"{r['accelerator_mhz']}  {kcs}  E {r['median_energy']}")
    print(f"{len(rows)} KWS submissions; commits: {repos}; written {os.path.relpath(OUT)}")


if __name__ == "__main__":
    main()
