hopcim_cnn: the fifth network, ARM ML-Zoo's CNN-S (unchanged int8 model: two 10 x 4 VALID convolutions and three fully connected layers), with the program the flow wrote (docs/NET5_GATES.md, gate G7).
Data: `~/venvs/kwsgate/bin/python model/gen_net5_board.py` (after `model/gen_net5_vectors.py`); not committed, it is generated.
Needs a bitstream built with `use_cim_net2 use_cim_dense use_cim_gconv` and the 256-KiB configuration (`xheep/build.sh <tree> gconv-256`).
System simulation (fixes K): `sim/run_cnn_soc.sh`. Board: `board/board_cnn.sh`.
