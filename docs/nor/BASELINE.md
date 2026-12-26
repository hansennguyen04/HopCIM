# The original HopCIM this branch starts from

| Item | Value |
|---|---|
| Baseline commit | `50aff35` (main), "Keyword-spotting sequencer under the cycle proof: gates Q1 to Q7 pass" |
| Branch | `hopcim-digital-nor-cim`, worktree `~/APlus_Project/hopcim-nor`, created 2026-12-26 from `50aff35` |
| Default design | D4 = baseline S + the digital depthwise unit on every depthwise layer (`docs/DESIGNS.md`); HopCIM-AP domains-only as the power variant |
| Reference bitstreams | `xheep_nexys_bscan_cim128kdwu.bit` (D4, 15.36 MHz), `xheep_nexys_bscan_cim128kap.bit`; sha256 in `baseline_fingerprint.txt` |
| Reference results | `sim/logs/*` at `50aff35` (e.g. `seq_allclips_d4.log`: 4,890 clips, 0 errors, 67,789 cycles) |
| Tools | Verilator 5.040; Vivado 2024.1; OSS CAD Suite 20261218 (yosys, yosys-smtbmc, bitwuzla, z3, yices); Python ~/venvs/kwsgate |
| Machine | 16 cores, 30 GB RAM, Linux 6.8 |

**How the baseline is rebuilt.** `git archive 50aff35 | tar -x -C <dir>` gives the exact baseline sources
outside both worktrees. Every baseline run for comparison uses such a copy, so neither the main worktree
nor its tracked logs are written.

**The main worktree is not used.** At the start its state was fingerprinted
(`baseline_fingerprint.txt`):
- `git status`;
- the blob ids of every tracked file;
- the hashes of its 5 modified files and of all untracked files;
- the hashes of all bitstreams.

The same fingerprint is taken again at the end (gate N1).
