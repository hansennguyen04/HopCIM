hopcim_dnn: the fourth network, ARM ML-Zoo's DNN-S (unchanged int8 model, four fully connected layers), with the program the flow wrote (docs/NET4_GATES.md, gate N7).
Data: `~/venvs/kwsgate/bin/python model/gen_net4_board.py` (after `model/gen_net4_vectors.py`); not committed, it is generated.
Needs a bitstream built with `use_cim_net2 use_cim_dense` and the 256-KiB configuration (the anomaly detection bitstream).
System simulation (fixes K): `sim/run_dnn_soc.sh`. Board: `board/board_dnn.sh`.
