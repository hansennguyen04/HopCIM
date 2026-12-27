# Backup and reproduction map

Written 2026-12-27. Everything needed to rebuild, test and benchmark HopCIM and get the same results is in the
private GitHub repository `hansennguyen04/HopCIM`, except the items in "Not on GitHub", each with the reason and
how to get it back.

## Where everything is

| What | Where |
|---|---|
| Original HopCIM: RTL, benches, proofs, firmware, models, gates, results, logs, paper and review documents | branch `main` |
| Digital NOR-flash HopCIM, versions 1 and 2 (results `docs/nor/NOR_RESULTS.md`, `NOR2_RESULTS.md`) | branch `hopcim-digital-nor-cim` |
| Built files: every bitstream (original, NOR v1, NOR v2) with its timing and utilization reports, every firmware ELF, the board logs, the accuracy-gate scripts (`kws_gate`), the figures project (`HopCIM_Illustrations`), a copy of the pinned X-HEEP commit | branch `artifacts` (no shared history with `main`; `README.md` and `SHA256SUMS` there) |
| Frozen states | tags `freeze-2026-11-07` … `freeze-2026-11-13` |
| Release tarballs of `freeze-2026-11-08b1` | GitHub release of that tag (staged in `~/APlus_Project/hopcim_backup/`) |
| Tool versions and Python packages | `env/tools.txt`, `env/venv_*.txt`, `env/verible-verilog-format` |

To clone only the sources: `git clone --single-branch --branch main git@github.com:hansennguyen04/HopCIM.git`.
The `artifacts` branch is large (about 340 MB of files); fetch it only when the built files are needed:
`git fetch origin artifacts && git worktree add ../hopcim-artifacts origin/artifacts`.

## Not on GitHub, by decision

| Item | Why | How to get it back |
|---|---|---|
| Voice recordings (`hopcim_recordings/`, `pdm_capture_*.wav`), and the microphone and live-audio board logs (`hopcim_live*`, `hopcim_micrec*`, `hopcim_kwlog*`, `hopcim_kwtest*`, `pdm_capture*`, `khop_*`) | private audio | recorded again on the board (`board/board_khop.sh`); results are in the documents |
| ToyCar recordings and everything derived from them (`tb/ad_vec`, `sim/ad_all_vec`, `sw/applications/hopcim_ad/advec.h`, the `hopcim_ad` ELF, its board logs) | CC BY-NC-SA 4.0 | MLPerf Tiny's anomaly-detection data (`docs/MLPERF_TINY.md`); `model/gen_ad_vectors.py` checks every input's hash and stops on a mismatch (`docs/AD_RESULTS.md`) |
| Public datasets | downloadable | Google Speech Commands v0.02 test set, `speech_commands_test_set_v0.02.tar.gz`, sha256 `cc2a00c1147c2254e9be3fa0f779d8c17421dc349b86366567a8edfa9acd51df`, into `~/APlus_Project/kws_gate/data/`; CIFAR-10 python version, `cifar-10-python.tar.gz`, sha256 `6d958be074577803d12ecdefd02955f39262c83c16fe9348329d7fe0b5c001ce`, into `~/APlus_Project/planenest/data/`; MLPerf Tiny and the energy runner at the commits in `docs/MLPERF_TINY.md` |
| Test vectors made from the datasets (`tb/seq_vec_all`, `sim/net4_all_vec`, `sim/net5_all_vec`, …) | regenerated | `model/gen_seq_allclips.py`, `gen_net4_vectors.py`, `gen_net5_vectors.py` (each checks hashes against the frozen values) |
| Literature PDFs and third-party full texts | copyright | DOIs and links in `docs/gap/` and `docs/LITERATURE_REVIEW.md` |
| The memory partner's NOR-flash deck (`ShareToNYCU.pptx`) | the partner's material | its model is re-implemented in `rtl/nor_flash.sv` on the NOR branch; the values used are listed in `docs/nor/NOR2_DESIGN.md` |
| Earlier research directions (before HopCIM) | the student's decision | kept locally only |

## Rebuilding, in order

1. Tools at the versions in `env/tools.txt`; Python environments from `env/venv_*.txt`. Put
   `env/verible-verilog-format` (a stub) on the PATH: the X-HEEP generator's output, and `xheep/generated*.sha256`,
   depend on it. Build the Verilator SoC models with `OBJCACHE=` set (no ccache on the machine).
2. `source board/xheep_env.sh`, then `xheep/setup.sh <tree>` (if X-HEEP's upstream ever loses commit `b3eb3c8`,
   unpack the copy on the `artifacts` branch and set `XHEEP_URL` to it).
3. Download the datasets above and regenerate the vectors.
4. Run the reproduction section of the result document in question: `README.md` lists them; for example
   `sim/run_all.sh 4` (68 benches), `sim/run_seq_allclips.sh d4` (4,890 clips), `formal/prove*.sh`,
   `docs/EVALUATION.md`, `docs/MLPERF_TINY.md`, and on the NOR branch `docs/nor/NOR2_RESULTS.md` §8.
5. Bitstreams were shown to rebuild bit-identically from a clean clone (`xheep/build.sh <tree> <target>`); the `artifacts` branch
   holds the ones the board runs used, with their SHA-256 sums, so a board run does not need Vivado.

Check after restoring: `sha256sum -c SHA256SUMS` on the `artifacts` branch; the gate files' own
`docs/*.sha256` and `formal/*.sha256` (`sha256sum -c`).
