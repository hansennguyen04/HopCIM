#!/usr/bin/env python3
"""MLPerf Tiny KWS open-division inputs as raw audio (td_samples), for the same 1,000 test clips as kws01.

MLPerf Tiny publishes the closed-division inputs (49 x 10 int8 MFCC, EEMBC energyrunner/datasets/kws01) but
for the open division's raw-audio option only the label file (tiny/benchmark/evaluation/datasets/kws01-open/
td_samples/y_labels.csv): make_bin_files.py --feature_type td_samples writes the clips from TFDS's
speech_commands test split, whose order TFDS sets. This script finds each of the 1,000 clips in the local
copy of the same test set (speech_commands_test_set_v0.02, 4,890 clips) by its features: it computes
MLPerf's MFCC (get_dataset.py, as kws_gate/gate2_eval.ref_mfcc) for every local clip, quantises it as
make_bin_files.py does (x / input_scale + input_zero_point, cast to int8, i.e. truncated), and matches the
1,000 official files. Then it writes each clip as make_bin_files.py writes td_samples: int16, the clip
zero-padded to 16,000 samples (td_samples is x / 2^15 quantised with scale 2^-15, i.e. the int16 samples).

  ~/venvs/kwsgate/bin/python mlperf/make_td_samples.py <out dir>      -> <out dir>/kws01/*.bin, y_labels.csv
Writes mlperf/td_samples_map.json: official name -> local clip, and how exactly the features matched.
"""
import csv
import glob
import hashlib
import json
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GATE = os.path.join(ROOT, "..", "kws_gate")
TINY = os.path.join(ROOT, "..", "mlperf_tiny")
CLOSED = os.path.join(TINY, "energyrunner", "datasets", "kws01")
OPEN_LABELS = os.path.join(TINY, "tiny", "benchmark", "evaluation", "datasets", "kws01-open", "td_samples", "y_labels.csv")
MAP = os.path.join(HERE, "td_samples_map.json")


def main():
    out = os.path.join(sys.argv[1], "kws01")
    sys.path.insert(0, GATE)
    import gate2_eval as g                                     # TensorFlow; ref_mfcc = MLPerf's get_dataset MFCC
    import tensorflow as tf
    it = tf.lite.Interpreter(model_path=g.MODELS["int8"])
    scale, zp = it.get_input_details()[0]["quantization"]

    rows = list(csv.reader(open(os.path.join(CLOSED, "y_labels.csv"))))
    official = {name: np.frombuffer(open(os.path.join(CLOSED, name), "rb").read(), np.int8).astype(int) for name, _, _ in rows}

    local = []                                                 # (label index, path, int16 clip, int8 features)
    for li, lab in enumerate(g.LABELS):
        for p in sorted(glob.glob(os.path.join(g.TEST, lab, "*.wav"))):
            x = g.read_wav(p)
            f = g.ref_mfcc(x)
            q = np.array(f / scale + zp, dtype=np.int8).ravel().astype(int)     # make_bin_files.py, mfcc
            local.append((li, p, x, q))
    print(f"{len(local)} local test clips; input scale {scale}, zero point {zp}")
    feats = np.stack([q for _, _, _, q in local])
    by_bytes = {}
    for k, (_, _, _, q) in enumerate(local):
        by_bytes.setdefault(q.astype(np.int8).tobytes(), []).append(k)

    os.makedirs(out, exist_ok=True)
    mapping, used, n_exact, worst = {}, set(), 0, 0
    def same_audio(ks):
        return all(np.array_equal(local[ks[0]][2], local[j][2]) for j in ks[1:])

    n_dup = 0
    for name, _, label in rows:
        o = official[name]
        cand = by_bytes.get(o.astype(np.int8).tobytes(), [])
        if cand:
            n_exact += 1
            how = "exact"
        else:                                                  # nearest by L1 (a TensorFlow version can move a truncation)
            dist = np.abs(feats - o).sum(1)
            d = int(dist.min())
            cand = [int(j) for j in np.flatnonzero(dist == d)]
            nxt = int(np.min(dist[dist > d]))
            assert nxt > 4 * max(d, 1), (name, d, nxt)         # unambiguous
            how = f"nearest (L1 {d}; next {nxt})"
            worst = max(worst, d)
        if len(cand) > 1:                                      # the test set holds 119 pairs of byte-identical recordings
            assert same_audio(cand), (name, [local[j][1] for j in cand])
            how += f", one of {len(cand)} identical recordings"
            n_dup += 1
        k = next(j for j in cand if j not in used)
        li, p, x, _ = local[k]
        assert li == int(label), (name, p)
        assert k not in used, (name, p)
        used.add(k)
        x16 = np.zeros(16000, np.int16)
        x16[:len(x)] = x[:16000]
        open(os.path.join(out, name), "wb").write(x16.astype("<i2").tobytes())
        mapping[name] = dict(clip=os.path.relpath(p, GATE), match=how, samples=int(len(x)))
    shutil.copy(OPEN_LABELS, os.path.join(out, "y_labels.csv"))
    open_names = [r[0] for r in csv.reader(open(OPEN_LABELS))]
    assert open_names == [r[0] for r in rows], "the open-division label file lists other files"
    sha = hashlib.sha256()
    for name, _, _ in rows:
        sha.update(name.encode() + open(os.path.join(out, name), "rb").read())
    json.dump(dict(inputs=len(rows), exact=n_exact, worst_l1=worst, identical_recordings=n_dup, td_sha256=sha.hexdigest(),
                   clips=mapping), open(MAP, "w"), indent=0)
    print(f"{len(rows)} official inputs matched: {n_exact} exactly, the rest nearest (worst L1 {worst}); labels all agree; "
          f"{n_dup} match a group of byte-identical recordings")
    print(f"td_samples written to {out} (sha256 of names + contents {sha.hexdigest()[:16]}); map -> {os.path.relpath(MAP, ROOT)}")


if __name__ == "__main__":
    main()
