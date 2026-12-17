hopcim_ad: MLPerf Tiny's anomaly detection network (unchanged int8 model) in three parts of at most 128 weight tiles (docs/AD_BOARD_GATES.md).
Data: `~/venvs/kwsgate/bin/python model/gen_ad_board.py` (after `model/gen_ad_vectors.py`); not committed, because it is derived from the ToyCar recordings.
Needs a bitstream built with `use_cim_net2 use_cim_dense` and the 256-KiB configuration. Run it with `board/board_ad.sh`, which loads the weights.
