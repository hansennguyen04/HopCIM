"""The structure registry of figures 13 and 14: every module box and every connection they draw, with the source
lines that prove it.

  NODES[id] = (figure, label, parent id or None, [(file, regex), ...])
  EDGES[id] = (figure, from id, to id, kind, [(file, regex), ...])

Files are under ~/APlus_Project. X-HEEP files are read from the live tree planenest/hw/x-heep (upstream b3eb3c8 with
hopcim/xheep/patches applied); verify.py checks that the generated ones equal the hashes pinned in
hopcim/xheep/generated.sha256, so the evidence is the configuration that HopCIM builds. make_figures.py records
which ids it drew (data/figures_manifest.json); verify.py checks that every regex matches (re.S) and that the drawn
ids are exactly the registered ones. Standard library only.
"""

XH = "planenest/hw/x-heep/"
MCU = XH + "hw/core-v-mini-mcu/core_v_mini_mcu.sv"
SYS = XH + "hw/system/x_heep_system.sv"
BUS = XH + "hw/core-v-mini-mcu/system_bus.sv"
CPU = XH + "hw/core-v-mini-mcu/cpu_subsystem.sv"
DBG = XH + "hw/core-v-mini-mcu/debug_subsystem.sv"
MEM = XH + "hw/core-v-mini-mcu/memory_subsystem.sv"
AO = XH + "hw/core-v-mini-mcu/ao_peripheral_subsystem.sv"
PER = XH + "hw/core-v-mini-mcu/peripheral_subsystem.sv"
PKG = XH + "hw/core-v-mini-mcu/include/core_v_mini_mcu_pkg.sv"
BSC = XH + "hw/vendor/pulp_platform/riscv_dbg/src/dmi_bscane_tap.sv"
DBC = XH + "hw/vendor/pulp_platform_riscv_dbg.core"
PIN = XH + "hw/fpga/xheep_fpga_support/constraints/nexys/pin_assign.xdc"
P2 = "hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch"
P3 = "hopcim/xheep/patches/0003-HopCIM-endpoint-hw-ip-hopcim-behind-FuseSoC-flags.patch"
EP = "hopcim/rtl/cim_endpoint.sv"
AU = "hopcim/rtl/cim_audio.sv"
FE = "hopcim/rtl/cim_fe.sv"
SQ = "hopcim/rtl/cim_seq.sv"
EN = "hopcim/rtl/cim_engine.sv"
PD = "hopcim/rtl/pdm_dec.sv"
FW = "hopcim/sw/applications/hopcim_live/main.c"
BR = "planenest/hw/board_run.sh"


def inst(f, mod, name):
    """Module `mod` instantiated as `name` in file f (parameter lists may span lines)."""
    return (f, rf"\b{mod}\b[^;]*?\b{name}\s*\(")


NODES = {
    # ---------------------------------------------------------------- figure 13: board, FPGA top, X-HEEP
    "host": (13, "host PC: OpenOCD + GDB, UART log", None,
             [(BR, r'riscv64-unknown-elf-gdb -batch .*?-ex "load" -ex "continue"'), (BR, r"exec openocd")]),
    "board": (13, "Nexys A7-100T", None, [("hopcim/docs/LIVE_AUDIO.md", r"The Nexys A7-100T has an on-board PDM")]),
    "usb": (13, "FT2232H USB", "board", [(P2, r"Digilent on-board FT2232H"), (P2, r"ftdi_channel 0")]),
    "leds": (13, "LEDs", "board", [(FW, r"GPIO 5\.\.8 \(LD10\.\.LD13\)"), (FW, r"GPIO 9 \(LD14\)"), (FW, r"GPIO 10 \(LD0\)")]),
    "mic": (13, "ADMP421", "board", [(P2, r"PDM pins J5 \(M_CLK\) and H5 \(M_DATA\) of the on-board ADMP421")]),
    "fpga": (13, "xilinx_core_v_mini_mcu_wrapper", "board", [(P3, r"\+\+\+ b/hw/fpga/xilinx_core_v_mini_mcu_wrapper\.sv")]),
    "mmcm": (13, "xilinx_clk_wizard_wrapper_i", "fpga",
             [(P3, r"xilinx_clk_wizard_wrapper xilinx_clk_wizard_wrapper_i \(\s*\.clk_100MHz\(clk_i\),\s*\.clk_out1_0\(clk_gen\)")]),
    "xhs": (13, "x_heep_system_i", "fpga", [(P3, r"\) x_heep_system_i \(")]),
    "pad": (13, "pad_ring_i", "xhs", [inst(SYS, "pad_ring", "pad_ring_i")]),
    "mcu": (13, "core_v_mini_mcu_i", "xhs", [(SYS, r"\) core_v_mini_mcu_i \(")]),
    "dbg": (13, "debug_subsystem_i", "mcu", [(MCU, r"\) debug_subsystem_i \(")]),
    "dmi": (13, "dmi_jtag_i", "dbg", [inst(DBG, "dmi_jtag", "dmi_jtag_i"), (BSC, r"BSCANE2 #\("),
                                       (DBC, r'"use_bscane_xilinx\? \(bscane-tap\)"')]),
    "dm": (13, "dm_obi_top_i", "dbg", [inst(DBG, "dm_obi_top", "dm_obi_top_i")]),
    "cpu_ss": (13, "cpu_subsystem_i", "mcu", [(MCU, r"\) cpu_subsystem_i \(")]),
    "cpu": (13, "cv32e20_i", "cpu_ss", [inst(CPU, "cve2_xif_wrapper", "cv32e20_i")]),
    "bus": (13, "system_bus_i", "mcu", [(MCU, r"\) system_bus_i \(")]),
    "demux": (13, "demux_xbar_i", "bus", [inst(BUS, "xbar_varlat_one_to_n", "demux_xbar_i"),
                                           (PKG, r"SYSTEM_XBAR_NMASTER = 9;")]),
    "xbar": (13, "system_xbar_i", "bus", [inst(BUS, "system_xbar", "system_xbar_i"), (PKG, r"SYSTEM_XBAR_NSLAVE = 9;")]),
    "mem": (13, "memory_subsystem_i", "mcu", [(MCU, r"\) memory_subsystem_i \(")]),
    "ram0": (13, "ram0_i", "mem", [inst(MEM, "sram_wrapper", "ram0_i"), (MEM, r"NumWords \(8192\)")]),
    "ram1": (13, "ram1_i", "mem", [inst(MEM, "sram_wrapper", "ram1_i")]),
    "ram2": (13, "ram2_i", "mem", [inst(MEM, "sram_wrapper", "ram2_i")]),
    "ram3": (13, "ram3_i", "mem", [inst(MEM, "sram_wrapper", "ram3_i")]),
    "ao": (13, "ao_peripheral_subsystem_i", "mcu", [(MCU, r"\) ao_peripheral_subsystem_i \(")]),
    "soc_ctrl": (13, "soc_ctrl_i", "ao", [inst(AO, "soc_ctrl", "soc_ctrl_i")]),
    "boot_rom": (13, "boot_rom_i", "ao", [inst(AO, "boot_rom", "boot_rom_i")]),
    "spi_ss": (13, "spi_subsystem_i", "ao", [inst(AO, "spi_subsystem", "spi_subsystem_i")]),
    "power": (13, "power_manager_i", "ao", [inst(AO, "power_manager", "power_manager_i")]),
    "timer01": (13, "rv_timer_0_1_i", "ao", [inst(AO, "rv_timer", "rv_timer_0_1_i")]),
    "dma": (13, "dma_subsystem_i", "ao", [inst(AO, "dma_subsystem", "dma_subsystem_i")]),
    "fic": (13, "fast_intr_ctrl_i", "ao", [inst(AO, "fast_intr_ctrl", "fast_intr_ctrl_i")]),
    "gpio_ao": (13, "gpio_ao_i", "ao", [inst(AO, "gpio", "gpio_ao_i")]),
    "per": (13, "peripheral_subsystem_i", "mcu", [(MCU, r"\) peripheral_subsystem_i \(")]),
    "plic": (13, "rv_plic_i", "per", [inst(PER, "rv_plic", "rv_plic_i")]),
    "uart": (13, "uart_i", "per", [inst(PER, "uart", "uart_i")]),
    "gpio": (13, "gpio_i", "per", [inst(PER, "gpio", "gpio_i")]),
    "spi_host": (13, "spi_host_dma_i", "per", [inst(PER, "spi_host", "spi_host_dma_i")]),
    "i2c": (13, "i2c_i", "per", [inst(PER, "i2c", "i2c_i")]),
    "timer23": (13, "rv_timer_2_3_i", "per", [inst(PER, "rv_timer", "rv_timer_2_3_i")]),
    "spi2": (13, "spi2_host", "per", [inst(PER, "spi_host", "spi2_host")]),
    "pdm2pcm": (13, "pdm2pcm_i", "per", [inst(PER, "pdm2pcm", "pdm2pcm_i")]),
    "i2s": (13, "i2s_i", "per", [inst(PER, "i2s", "i2s_i")]),
    # ---------------------------------------------------------------- figure 13: the endpoint's modules (detail: 14)
    "ep": (13, "cim_endpoint_i", "fpga", [inst(P3, "cim_endpoint", "cim_endpoint_i")]),
    "ep_aud": (13, "i_audio", "ep", [inst(EP, "cim_audio", "i_audio")]),
    "ep_dec": (13, "i_dec", "ep_aud", [inst(AU, "pdm_dec", "i_dec")]),
    "ep_ring": (13, "ring", "ep", [(EP, r'\(\* ram_style = "block" \*\) logic \[15:0\] ring \[1024\];')]),
    "ep_fe": (13, "i_fe", "ep", [inst(EP, "cim_fe", "i_fe")]),
    "ep_seq": (13, "i_seq", "ep", [inst(EP, "cim_seq", "i_seq")]),
    "ep_log2": (13, "i_log2", "ep_seq", [inst(SQ, "cim_log2fix16", "i_log2")]),
    "ep_eng": (13, "i_engine", "ep", [inst(EP, "cim_engine", "i_engine")]),

    # ---------------------------------------------------------------- figure 14: inside the endpoint
    "obi": (14, "OBI slave, registers", None, [(EP, r"assign off      = obi_req_i\.addr\[17:0\];"),
                                               (EP, r"always_comb begin\s*if \(go\)\s*gnt = ")]),
    "ring": (14, "audio ring", None, [(EP, r'\(\* ram_style = "block" \*\) logic \[15:0\] ring \[1024\];')]),
    "aud": (14, "cim_audio", None, [inst(EP, "cim_audio", "i_audio")]),
    "dec": (14, "pdm_dec", "aud", [inst(AU, "pdm_dec", "i_dec"), (PD, r"CIC  5 integrators per bit"),
                                    (PD, r"DC blocker \(the microphone's PDM has a DC offset\)")]),
    "hc": (14, "hop controller", "aud", [(AU, r"typedef enum logic \[2:0\] \{HC_IDLE, HC_FE, HC_FEW, HC_SEQ, HC_SEQW\} hstate_e;")]),
    "fe": (14, "cim_fe", None, [inst(EP, "cim_fe", "i_fe"),
                                (FE, r"PEAK  480 window products -> peak -> block exponent sh")]),
    "fe_bbuf": (14, "bbuf", "fe", [(FE, r"logic \[33:0\] bbuf \[512\];")]),
    "fe_ribuf": (14, "ribuf", "fe", [(FE, r"logic \[41:0\] ribuf \[128\];")]),
    "fe_mag": (14, "magbuf", "fe", [(FE, r"logic \[20:0\] magbuf \[128\];")]),
    "fe_mel": (14, "mel_ram", "fe", [(FE, r"logic \[39:0\] mel_ram \[64\];\s*// 40 used")]),
    "fe_lraw": (14, "lraw_q", "fe", [(FE, r"logic \[31:0\] lraw_q \[64\];"), (FE, r"assign lraw_o = lraw_q\[lraw_addr_i\];")]),
    "wp": (14, "window path", "seq", [(SQ, r"Window path \(R5b, wp_i\): before the network")]),
    "wp_lr": (14, "lraw ring", "wp", [(SQ, r'\(\* ram_style = "block" \*\) logic \[31:0\] lr_m \[2048\];')]),
    "wp_bm": (14, "hop-max ring", "wp", [(SQ, r"logic \[15:0\]  bm_m \[50\];")]),
    "wp_log2": (14, "cim_log2fix16", "wp", [inst(SQ, "cim_log2fix16", "i_log2")]),
    "seq": (14, "cim_seq", None, [inst(EP, "cim_seq", "i_seq")]),
    "feat": (14, "FEAT ring", "seq", [(SQ, r'\(\* ram_style = "distributed" \*\) logic \[7:0\] fm \[256\];'),
                                       (SQ, r"for \(genvar b = 0; b < 4; b\+\+\) begin : g_feat")]),
    "gather": (14, "gather", "seq", [(SQ, r"Pipeline: gather \(one chunk of up to 8 X rows per cycle into the idle engine bank\)")]),
    "rq": (14, "requantise", "seq", [(SQ, r"RQ_2L   a second requantisation lane: two results per cycle")]),
    "prm": (14, "PARAMS", "seq", [(SQ, r'for \(genvar k = 0; k < 2; k\+\+\) begin : g_bank\s*\(\* ram_style = "block" \*\) '
                                       r"logic \[23:0\] bias_m \[512\];\s*\(\* ram_style = \"block\" \*\) logic \[30:0\] qm_m "
                                       r"\[512\];\s*\(\* ram_style = \"block\" \*\) logic \[3:0\]  e_m \[512\];")]),
    "act": (14, "ACT", "seq", [(SQ, r'for \(genvar l = 0; l < 7; l\+\+\) begin : g_act\s*\(\* ram_style = "block" \*\) '
                                    r"logic \[7:0\] am \[4096\];")]),
    "pool": (14, "POOL", "seq", [(SQ, r"logic signed \[15:0\] pool_e \[32\], pool_o \[32\];")]),
    "logit": (14, "LOGITS, argmax", "seq", [(SQ, r"logic \[7:0\]  logit \[16\];"), (SQ, r"assign class_o     = cls;")]),
    "eng": (14, "cim_engine", None, [inst(EP, "cim_engine", "i_engine")]),
    "emux": (14, "engine master select", "eng",
             [(EP, r"\.start_i  \(seq_busy \? seq_pass : \(fe_owns \? fe_pass : \(gnt && go\)\)\),")]),
    "xrf": (14, "X register file", "eng", [(EN, r'\(\* ram_style = "distributed" \*\) logic \[XB-1:0\] xm \[16\];'),
                                           (EN, r"localparam int unsigned LANES = 8;")]),
    "wmem": (14, "weight banks", "eng", [(EN, r'for \(genvar q = 0; q < 4; q\+\+\) begin : g_word\s*\(\* ram_style = "block" \*\) '
                                              r"logic \[31:0\] mem \[TILES\*8\];")]),
    "mac": (14, "128 DSPs, adders", "eng", [(EN, r'\(\* use_dsp = "yes" \*\) logic signed \[PW-1:0\] prod \[LANES\]\[N\];'),
                                             (EN, r"logic signed \[ACCW-1:0\] acc \[N\];")]),
}

EDGES = {
    # ---------------------------------------------------------------- figure 13 ① instruction fetch
    "i_cpu_bus": (13, "cpu", "bus", "instr", [(CPU, r"\.instr_addr_o  \(core_instr_req_o\.addr\)"),
                                               (BUS, r"int_master_req\[core_v_mini_mcu_pkg::CORE_INSTR_IDX\] = core_instr_req_i;")]),
    "i_bus_ram": (13, "bus", "mem", "instr", [(PKG, r"idx: RAM0_IDX, start_addr: RAM0_START_ADDRESS"),
                                               (P2, r'LinkerSection\.by_size\("code", 0, 0x00000E800\)')]),
    "i_bus_rom": (13, "bus", "boot_rom", "instr", [(MCU, r"localparam BOOT_ADDR = core_v_mini_mcu_pkg::BOOTROM_START_ADDRESS;"),
                                                    (PKG, r"BOOTROM_START_ADDRESS = AO_PERIPHERAL_START_ADDRESS \+ 32'h10000")]),
    "i_bus_dm": (13, "bus", "dm", "instr", [(MCU, r"DM_HALTADDRESS = core_v_mini_mcu_pkg::DEBUG_START_ADDRESS \+ 32'h00000800"),
                                             (PKG, r"idx: DEBUG_IDX, start_addr: DEBUG_START_ADDRESS"),
                                             (DBG, r"\.slave_req_i   \(debug_slave_req_i\.req\)")]),
    # ② CPU loads and stores
    "d_cpu_bus": (13, "cpu", "bus", "data", [(CPU, r"\.data_addr_o  \(core_data_req_o\.addr\)"),
                                              (BUS, r"int_master_req\[core_v_mini_mcu_pkg::CORE_DATA_IDX\] = core_data_req_i;")]),
    "d_bus_ram": (13, "bus", "mem", "data", [(P2, r'LinkerSection\("data", 0x00000E800, None\)')]),
    "d_bus_ao": (13, "bus", "ao", "data", [(PKG, r"idx: AO_PERIPHERAL_IDX, start_addr: AO_PERIPHERAL_START_ADDRESS")]),
    "d_bus_per": (13, "bus", "per", "data", [(PKG, r"idx: PERIPHERAL_IDX, start_addr: PERIPHERAL_START_ADDRESS")]),
    "d_ext_ep": (13, "demux", "ep", "data",
                 [(BUS, r"assign ext_core_data_req_o = demux_xbar_req\[CORE_DATA_IDX\]\[DEMUX_XBAR_EXT_SLAVE_IDX\];"),
                  (PKG, r"EXT_SLAVE_START_ADDRESS = 32'hC0000000;"), (P3, r"\.ext_core_data_req_o\(cim_obi_req\),"),
                  (P3, r"\.obi_req_i \(cim_obi_req\),"), (P3, r"\.obi_rsp_o \(cim_obi_rsp\),")]),
    # ③ program load and debug
    "g_host_usb": (13, "host", "usb", "debug", [(BR, r'-ex "load" -ex "continue"'), (P2, r"ftdi_vid_pid 0x0403 0x6010")]),
    "g_usb_dmi": (13, "usb", "dmi", "debug", [(P2, r"riscv set_ir dtmcs 0x22"), (P2, r"riscv set_ir dmi 0x23"),
                                               (P2, r"places the RISC-V DTM behind the Artix-7 BSCANE2 USER3 \(dtmcs\) and USER4")]),
    "g_dmi_dm": (13, "dmi", "dm", "debug", [(DBG, r"\.dmi_req_o       \(dmi_req\)"), (DBG, r"\.dmi_req_i       \(dmi_req\)")]),
    "g_dm_cpu": (13, "dm", "cpu", "debug", [(DBG, r"\.debug_req_o  \(debug_core_req_o\)"),
                                             (MCU, r"assign debug_core_req = debug_req;"), (MCU, r"\.debug_req_i\(debug_core_req\)"),
                                             (P2, r"riscv set_prefer_sba off")]),
    # ④ the decision interrupt
    "q_ep_plic": (13, "ep", "plic", "irq", [(P3, r"\.irq_o     \(cim_irq\),"), (P3, r"cim_intr_vector\[3\] = cim_irq;"),
                                             (P3, r"\.intr_vector_ext_i\(cim_intr_vector\),"),
                                             (PER, r"assign intr_vector\[i\+PLIC_USED_NINT\] = intr_vector_ext_i\[i\];")]),
    "q_plic_cpu": (13, "plic", "cpu", "irq", [(MCU, r"\.irq_plic_o\(irq_external\)"), (CPU, r"\.irq_external_i\(irq_i\[11\]\)"),
                                               (FW, r"CSR_SET_BITS\(CSR_REG_MIE, 1u << 11\);"),
                                               (FW, r"plic_assign_external_irq_handler\(EXT_INTR_3, &cim_irq_handler\);")]),
    # ⑤ the microphone
    "a_mic_pad": (13, "mic", "pad", "audio", [(P2, r"\+set_property -dict \{ PACKAGE_PIN H5 IOSTANDARD LVCMOS33\} \[get_ports \{ pdm2pcm_pdm_io \}\]")]),
    "a_pad_ep": (13, "pad", "ep", "audio", [(P3, r"assign cim_pdm_data_o = pdm2pcm_pdm_in_x_muxed;"),
                                             (P3, r"\.cim_pdm_data_o\(cim_pdm_data\),"), (P3, r"\.pdm_data_i\(cim_pdm_data\)")]),
    "a_ep_pad": (13, "ep", "pad", "audio", [(P3, r"\.pdm_clk_o \(cim_pdm_clk\),"), (P3, r"\.cim_pdm_clk_i \(cim_pdm_clk\),"),
                                             (P3, r"\.pdm2pcm_clk_i\(cim_pdm_clk_i\),")]),
    "a_pad_mic": (13, "pad", "mic", "audio", [(P2, r"\+set_property -dict \{ PACKAGE_PIN J5 IOSTANDARD LVCMOS33\} \[get_ports \{ pdm2pcm_clk_io \}\]")]),
    # ⑥ console and LEDs
    "o_uart_pad": (13, "uart", "pad", "out", [(PIN, r"PACKAGE_PIN D4 IOSTANDARD LVCMOS33\} \[get_ports \{uart_tx_o\}\]; #[^\n]*Sch=uart_rxd_out")]),
    "o_pad_usb": (13, "pad", "usb", "out", [(BR, r'UART="\$\{UART:-/dev/ttyUSB1\}"')]),
    "o_gpio_pad": (13, "gpio", "pad", "out", [(FW, r"#define GPIO_PER  \(\(volatile gpio \*\)GPIO_START_ADDRESS\)      // GPIO 8\.\.31"),
                                               (FW, r"#define GPIO_AO   \(\(volatile gpio \*\)GPIO_AO_START_ADDRESS\)   // GPIO 0\.\.7")]),
    "o_pad_leds": (13, "pad", "leds", "out", [(PIN, r"PACKAGE_PIN U14 IOSTANDARD LVCMOS33\} \[get_ports \{gpio_io\[5\]\}\]")]),

    # ---------------------------------------------------------------- figure 14: data
    "x_pins_dec": (14, "pins", "dec", "audio", [(AU, r"i_dec \([^;]*?\.pdm_data_i,"), (PD, r"through a\s*\n//\s*2-flip-flop synchroniser")]),
    "x_dec_pins": (14, "dec", "pins", "ctrl", [(AU, r"i_dec \([^;]*?\.pdm_clk_o,"), (PD, r"pdm_clk_o = clk / CLKDIV")]),
    "x_dec_ring": (14, "dec", "ring", "audio", [(AU, r"assign ring_data_o = smp;"),
                                                 (EP, r"assign ring_wd = aud_en \? aud_ring_data : obi_req_i\.wdata\[15:0\];")]),
    "x_dec_hc": (14, "dec", "hc", "ctrl", [(AU, r"\.smp_valid_o\(sv\),"), (AU, r"assign hop_end     = sv && \(hs == 9'd319\);")]),
    "x_ring_fe": (14, "ring", "fe", "audio", [(EP, r"samp_q <= ring\[fe_busy \? samp_addr : off\[11:2\]\];"),
                                               (EP, r"\.samp_i     \(signed'\(samp_q\)\),")]),
    "x_hc_fe": (14, "hc", "fe", "ctrl", [(EP, r"\.start_i    \(\(gnt && fe_go && !aud_en\) \|\| aud_fe_go\),"),
                                          (EP, r"\.base_i     \(aud_fe_go \? aud_fe_base : obi_req_i\.wdata\[9:0\]\),")]),
    "x_fe_hc": (14, "fe", "hc", "ctrl", [(EP, r"\.fe_done_i  \(fe_done\),")]),
    "x_hc_seq": (14, "hc", "seq", "ctrl", [(EP, r"assign seq_cfg = aud_seq_go \? aud_seq_word : obi_req_i\.wdata;"),
                                            (EP, r"\.start_i     \(\(gnt && seq_go && !aud_en\) \|\| aud_seq_go\),")]),
    "x_seq_hc": (14, "seq", "hc", "ctrl", [(EP, r"\.seq_done_i \(seq_done\),"), (EP, r"\.seq_class_i\(seq_class\),")]),
    "x_hc_bm": (14, "hc", "wp_bm", "audio", [(EP, r"\.bmax_i      \(aud_en \? aud_bmax : blk_max\),"),
                                              (SQ, r"assign bmax_take_o = \(ws == W_PUSH\);")]),
    "x_fe_x1": (14, "fe", "xrf", "fe", [(EP, r"\.x_data_i \(fe_owns \? fe_x_data : obi_req_i\.wdata\[23:0\]\),"),
                                         (EN, r"Port 1 writes row x_idx_i of bank 0 \(CPU, front-end\)")]),
    "x_fe_go": (14, "fe", "emux", "ctrl", [(EP, r"\.go_o       \(fe_pass\),")]),
    "x_seq_go": (14, "seq", "emux", "ctrl", [(EP, r"\.go_o        \(seq_pass\),"), (SQ, r"assign go_o    = wp_on \? wp_go : issue;")]),
    "x_emux_eng": (14, "emux", "mac", "ctrl", [(EP, r"\.tile_i   \(seq_busy \? seq_tile : \(fe_owns \? fe_tile : obi_req_i\.wdata\[TW-1:0\]\)\),")]),
    "x_gather_x2": (14, "gather", "xrf", "seq", [(SQ, r"assign xw_data_o\[l\] = wp_on \? ld_x : XB'\(g2_x\[l\]\);"),
                                                  (EP, r"\.xw_data_i\(seq_xw_data\),"),
                                                  (EN, r"Port 2 writes up to 8\s*\n\s*// consecutive rows")]),
    "x_wp_x2": (14, "wp", "xrf", "wp", [(SQ, r"D = rounded, floored lmq driving the X write"),
                                         (SQ, r"assign xw_we_o   = wp_on \? ld_v : g2_v;")]),
    "x_xrf_mac": (14, "xrf", "mac", "cim", [(EN, r"logic \[XB-1:0\] xrd \[LANES\];\s*// stage-2 read of lane l")]),
    "x_wmem_mac": (14, "wmem", "mac", "cim", [(EN, r"assign wword\[l\]\[q\] = mem\[ra_q\];")]),
    "x_res_fe": (14, "mac", "fe", "cim", [(EP, r"\.res_i      \(res\)"), (EN, r"output logic signed \[ACCW-1:0\] res_o \[16\]")]),
    "x_res_seq": (14, "mac", "rq", "cim", [(EP, r"\.res_i       \(res\)")]),
    "x_res_wp": (14, "mac", "wp", "cim", [(SQ, r"W_IDLE, W_COPY, W_PUSH, W_MAX, W_LOG, W_LMQ, W_PASS, W_WAIT, W_RQ,")]),
    "x_fe_lraw": (14, "fe_lraw", "wp_lr", "fe", [(EP, r"\.lraw_i      \(lraw_rdata\),"), (EP, r"\.lraw_o     \(lraw_rdata\)"),
                                                  (SQ, r"if \(cp_v\) lr_m\[lr_addr\(w_new, cp_n\)\] <= cp_d;")]),
    "x_log2": (14, "wp_bm", "wp_log2", "wp", [(SQ, r"assign lg_v = \(\$signed\(w_max\) <= 16'sd0\) \? 15'd1 : w_max\[14:0\];")]),
    "x_wp_feat": (14, "wp", "feat", "wp", [(SQ, r"assign feat_we = feat_we_i \|\| wp_fw_we;"),
                                            (SQ, r"assign wp_fw_we   = \(ws == W_FEAT\);")]),
    "x_feat_gather": (14, "feat", "gather", "wp", [(SQ, r"feat_q\[b\] <= fm\[run \? fa\[b\] : feat_addr_i\];")]),
    "x_act_gather": (14, "act", "gather", "seq", [(SQ, r"act_q\[l\] <= am\[act_ra\];")]),
    "x_pool_gather": (14, "pool", "gather", "seq", [(SQ, r"pool sum of channel g_k \(FC gather; write-back\)")]),
    "x_prm_rq": (14, "prm", "rq", "seq", [(SQ, r"assign bias_q = bias_m\[prm_ra_q\];"), (SQ, r"assign bias1_q = bias_m\[prm_ra_q\];")]),
    "x_rq_act": (14, "rq", "act", "seq", [(SQ, r"if \(w0 \|\| w1\) am\[w0 \? act_wa : act_wa1\] <= w0 \? q4_y : r4_y;")]),
    "x_rq_pool": (14, "rq", "pool", "seq", [(SQ, r"pool_e\[q4_d\.c\[5:1\]\] <= ")]),
    "x_rq_logit": (14, "rq", "logit", "seq", [(SQ, r"if \(q4_v && \(lay == 4'd9\)\) logit\[q4_d\.c\[3:0\]\] <= q4_y;")]),
    "x_irq": (14, "obi", "cpu", "ctrl", [(EP, r"\(aud_pend && irq_en\[3\]\);"), (AU, r"pend_o  <= 1'b1;")]),
    # figure 14: the CPU's accesses (OBI slave → target; reads come back on rdata)
    "c_aud": (14, "obi", "aud", "cpu", [(EP, r"aud_ctrl    <= obi_req_i\.wdata\[14:0\];"),
                                        (EP, r"8'h38:      rdata_d = \{aud_ndec, 8'd0, aud_class, 1'b0, aud_ovr, aud_pend, aud_en\};")]),
    "c_ring": (14, "obi", "ring", "cpu", [(EP, r"assign ring_we = aud_en \? aud_ring_we : \(gnt && wr && is_samp\);"),
                                          (EP, r"samp_rd_q \? \{\{16\{samp_q\[15\]\}\}, samp_q\}")]),
    "c_lraw": (14, "obi", "fe_lraw", "cpu", [(EP, r"else if \(is_lraw\) rdata_d = lraw_rdata;")]),
    "c_x": (14, "obi", "xrf", "cpu", [(EP, r"\.x_we_i   \(fe_owns \? fe_x_we : \(gnt && wr && is_x\)\),")]),
    "c_w": (14, "obi", "wmem", "cpu", [(EP, r"\.w_we_i   \(gnt && wr && is_w\),"), (EP, r"\.w_data_i \(obi_req_i\.wdata\),")]),
    "c_res": (14, "obi", "mac", "cpu", [(EP, r"res_lat\[n\] <= res\[n\];")]),
    "c_feat": (14, "obi", "feat", "cpu", [(EP, r"\.feat_we_i   \(gnt && wr && is_feat\),"), (EP, r"feat_rd_q \? feat_rdata")]),
    "c_prm": (14, "obi", "prm", "cpu", [(EP, r"\.prm_we_i    \(gnt && wr && is_prm\),")]),
    "c_act": (14, "obi", "act", "cpu", [(EP, r"act_rd_q \? \{\{24\{act_rdata\[7\]\}\}, act_rdata\}")]),
    "c_logit": (14, "obi", "logit", "cpu", [(EP, r"else if \(is_logit\) rdata_d = \{\{24\{logit_rdata\[7\]\}\}, logit_rdata\};")]),
}
