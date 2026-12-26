# synthesis only, cell counts by type: vivado -mode batch -source synth_only.tcl -tclargs <rtl dir> <out dir> <name=value ...>
set rtl [lindex $argv 0]; set out [lindex $argv 1]; file mkdir $out
read_verilog -sv $::env(HOME)/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv
read_verilog -sv [list $rtl/nor_flash.sv $rtl/cim_engine.sv $rtl/cim_fe.sv $rtl/mfcc_ded.sv $rtl/cim_log2fix16.sv $rtl/cim_seq.sv $rtl/pdm_dec.sv $rtl/cim_audio.sv $rtl/cim_gseq.sv $rtl/cim_endpoint.sv]
set g {}; foreach x [lrange $argv 2 end] { lappend g -generic $x }
synth_design -top cim_endpoint -part xc7a100tcsg324-1 -mode out_of_context -include_dirs $rtl {*}$g
report_utilization -file $out/utilization.rpt
report_utilization -hierarchical -file $out/utilization_hier.rpt
set f [open $out/cells.txt w]; set d [dict create]
foreach c [get_cells -hierarchical -filter {IS_PRIMITIVE}] { dict incr d [get_property REF_NAME $c] }
foreach k [lsort [dict keys $d]] { puts $f "$k [dict get $d $k]" }; close $f
