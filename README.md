# HopCIM built files (artifacts branch)

This branch has no shared history with `main`. It holds the built files that the results in `main` and in
`hopcim-digital-nor-cim` came from, so a board run or a check does not need a rebuild. Map of the whole backup:
`docs/BACKUP.md` on `main`. Every file's SHA-256 is in `SHA256SUMS` (`sha256sum -c SHA256SUMS`).
Snapshot of 2026-12-27.

| Folder | What | Source on the build machine |
|---|---|---|
| `bitstreams/original/` | every original HopCIM bitstream with its Vivado timing and utilization reports; the default design's live-audio bitstream is `xheep_nexys_bscan_cim128kdwu.bit` | `~/APlus_Project/planenest/hw/bitstreams/` |
| `bitstreams/nor_v1/` | digital NOR-flash version 1, D4 live-audio bitstream (sha256 `558675a8…`) | `~/APlus_Project/nor_work/bitstreams_nor/` |
| `bitstreams/nor_v2/` | digital NOR-flash version 2, D4 live-audio bitstream (sha256 `8cbfd858…`), the one of board gate V12 | `~/APlus_Project/nor_work/bitstreams_nor2/` |
| `elf/` | every firmware ELF the board scripts load (`board/board_run.sh <elf> <bit>`) | `~/APlus_Project/planenest/hw/*.elf` |
| `board_logs/` | board run logs (UART, GDB, OpenOCD, programming) and firmware build logs | `~/APlus_Project/planenest/hw/*.log` |
| `kws_gate/` | the accuracy-gate scripts and results (the dataset itself is not here; its SHA-256 is) | `~/APlus_Project/kws_gate/` |
| `illustrations/` | the verified figures project (`run_all.sh` rebuilds and checks every number) | `~/APlus_Project/HopCIM_Illustrations/` |
| `xheep_upstream/` | a bare copy of X-HEEP commit `b3eb3c8` (the pinned upstream), split in two parts | `HopCIM_Backup_2026-11-20/xheep_upstream/` |

Restore the X-HEEP copy and use it instead of upstream:

```bash
cat xheep_upstream/x-heep-b3eb3c8.git.tar.part* | tar -xf - -C /some/dir
XHEEP_URL=/some/dir/x-heep-b3eb3c8.git xheep/setup.sh <tree>      # xheep/setup.sh from main
```

To run on the board, put the files back where the scripts expect them (`~/APlus_Project/planenest/hw/` for ELFs,
`.../bitstreams/` for the original's bitstreams) or pass their paths: `board_run.sh <elf> <bit> <timeout>`.

Not here, by decision (see `docs/BACKUP.md`): the microphone and live-audio board logs and the voice recordings
(private audio); the anomaly-detection ELF and its logs (built from ToyCar data, CC BY-NC-SA 4.0); the public
datasets; third-party paper full texts.
