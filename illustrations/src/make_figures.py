#!/usr/bin/env python3
"""Step 2 of 3: draw the HopCIM illustrations.

    ~/venvs/defines/bin/python HopCIM_Illustrations/src/make_figures.py [name ...]

Every number printed comes from src/facts.py (v("key")) or from data/extract.json / extract.npz, which
src/extract.py computed with HopCIM's bit-exact models; nothing is typed in. Each figure is written as
figures/<name>.svg (text kept as text, so verify.py can audit every printed number), .pdf (fonts embedded)
and .png (200 dpi). data/figures_manifest.json records the hashes and each figure's declared structural
numbers (indices, axis ticks) for the audit.
"""
import hashlib
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, to_rgb  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True                # never import a stale facts.pyc
sys.path.insert(0, os.path.join(ROOT, "src"))
from facts import n, v  # noqa: E402

E = json.load(open(os.path.join(ROOT, "data", "extract.json")))
A = dict(np.load(os.path.join(ROOT, "data", "extract.npz")))
OUT = os.path.join(ROOT, "figures")

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8, "svg.fonttype": "none", "pdf.fonttype": 42,
    "svg.hashsalt": "hopcim-illustrations", "axes.linewidth": 0.6, "xtick.major.width": 0.6,
    "ytick.major.width": 0.6, "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.titlesize": 8.5,
    "axes.labelsize": 7.5, "axes.edgecolor": "#8a8984", "xtick.color": "#52514e", "ytick.color": "#52514e",
})

# ------------------------------------------------------------------ colours: one per RTL block (labels carry identity too)
INK, INK2, MUTED, RULE = "#0b0b0b", "#52514e", "#8a8984", "#d9d8d4"
C = {
    "cpu": "#52514e",        # X-HEEP, CPU, software
    "audio": "#d55181",      # pdm_dec, cim_audio
    "fe": "#eb6834",         # cim_fe, the front-end epilogue
    "wp": "#1baf7a",         # cim_seq window path
    "seq": "#6250d6",        # cim_seq layer sequencer
    "cim": "#2a78d6",        # cim_engine, the CIM tiles
    "free": "#b9b8b2",
}
NAMES = {"cpu": "X-HEEP / CPU", "audio": "pdm_dec, cim_audio (audio path)", "fe": "cim_fe (front-end epilogue)",
         "wp": "cim_seq: window path", "seq": "cim_seq: layer sequencer", "cim": "cim_engine (CIM tiles)"}
DIV = LinearSegmentedColormap.from_list("div", ["#2a78d6", "#f0efec", "#eb6834"])
SEQ_BLUE = LinearSegmentedColormap.from_list("seqb", ["#f4f7fc", "#2a78d6", "#0d366b"])
SEQ_AQUA = LinearSegmentedColormap.from_list("seqa", ["#f3fbf8", "#1baf7a", "#0a4d35"])
SEQ_VIOLET = LinearSegmentedColormap.from_list("seqv", ["#f6f5fd", "#6250d6", "#231a63"])


def tint(c, a=0.14):
    r, g, b = to_rgb(c)
    return (1 - a + a * r, 1 - a + a * g, 1 - a + a * b)


def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, title=None, body=None, kind="cpu", fs=7.2, tfs=8.2, alpha=0.13, lw=1.0, ls="-",
        fill=None, ec=None, z=2, r=0.05, align="center", tcolor=INK, title_top=True, lsp=1.25):
    col = ec or C[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fill or tint(col, alpha),
                                ec=col, lw=lw, ls=ls, zorder=z))
    cx = x + w / 2 if align == "center" else x + 0.08
    if title and body:
        nl = body.count("\n") + 1
        blk = tfs / 72 * 1.45 + nl * fs / 72 * lsp * 1.18
        ty = y + h - 0.07 if title_top else y + h / 2 + blk / 2
        ax.text(cx, ty, title, ha=align, va="top", fontsize=tfs, weight="bold", color=tcolor, zorder=z + 1)
        ax.text(cx, ty - tfs / 72 * 1.45, body, ha=align, va="top", fontsize=fs, color=INK, zorder=z + 1,
                linespacing=lsp)
    elif title:
        ax.text(cx, y + h / 2, title, ha=align, va="center", fontsize=tfs, weight="bold", color=tcolor, zorder=z + 1,
                linespacing=lsp)
    elif body:
        ax.text(cx, y + h / 2, body, ha=align, va="center", fontsize=fs, color=INK, zorder=z + 1, linespacing=lsp)


def arrow(ax, p, q, text=None, color=INK, lw=1.0, ls="-", style="-|>", fs=6.8, toff=(0, 0.07), ha="center",
          va="bottom", rot=0, conn="arc3", z=5, tcolor=None, ms=8):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=ms, lw=lw, color=color, linestyle=ls,
                                 connectionstyle=conn, shrinkA=0, shrinkB=0, zorder=z))
    if text:
        mx, my = (p[0] + q[0]) / 2 + toff[0], (p[1] + q[1]) / 2 + toff[1]
        ax.text(mx, my, text, ha=ha, va=va, fontsize=fs, color=tcolor or INK2, rotation=rot, zorder=z + 1,
                linespacing=1.2)


def path(ax, pts, text=None, tidx=0, color=INK, lw=1.0, ls="-", fs=6.8, toff=(0, 0.06), ha="center", va="bottom",
         z=5, style="-|>"):
    """A polyline with an arrow head on its last segment; text at the middle of segment tidx."""
    xs, ys = zip(*pts)
    ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt")
    arrow(ax, pts[-2], pts[-1], color=color, lw=lw, ls=ls, z=z, style=style)
    if text:
        (x1, y1), (x2, y2) = pts[tidx], pts[tidx + 1]
        ax.text((x1 + x2) / 2 + toff[0], (y1 + y2) / 2 + toff[1], text, ha=ha, va=va, fontsize=fs, color=INK2,
                zorder=z + 1, linespacing=1.2)


def title(ax, w, h, t, sub=None):
    ax.text(0.25, h - 0.22, t, ha="left", va="top", fontsize=12, weight="bold", color=INK)
    if sub:
        ax.text(0.25, h - 0.50, sub, ha="left", va="top", fontsize=8, color=INK2)


def legend_row(ax, x, y, kinds, fs=7, gap=0.25):
    for k in kinds:
        ax.add_patch(Rectangle((x, y - 0.06), 0.22, 0.13, fc=tint(C[k], 0.35), ec=C[k], lw=0.9))
        t = ax.text(x + 0.3, y, NAMES[k], va="center", fontsize=fs, color=INK)
        x += 0.3 + len(NAMES[k]) * fs / 72 * 0.56 + gap
    return x


MANIFEST = {}


def save(fig, name, structural=(), drawn=None, hex_audit=False):
    os.makedirs(OUT, exist_ok=True)
    fig.canvas.draw()
    ticks = set()
    for a in fig.axes:
        for t in a.get_xticklabels() + a.get_yticklabels():
            if t.get_text() and t.get_visible():
                ticks.add(t.get_text().replace("\u2212", "-"))
    structural = list(structural) + sorted(ticks)
    hashes = {}
    for ext in ("svg", "pdf", "png"):
        p = os.path.join(OUT, f"{name}.{ext}")
        md = {"svg": {"Date": None}, "pdf": {"CreationDate": None, "ModDate": None}, "png": {}}[ext]
        fig.savefig(p, dpi=200, metadata=md, facecolor="white")
        hashes[ext] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    plt.close(fig)
    MANIFEST[name] = {"name": name, "sha256": hashes, "structural": sorted({str(s) for s in structural})}
    if drawn is not None:
        MANIFEST[name]["drawn"] = sorted(drawn)
    if hex_audit:
        MANIFEST[name]["hex_audit"] = True
    print(f"  {name}")


# ================================================================== 01 system architecture
def fig01():
    W, H = 13.0, 8.75
    fig, ax = canvas(W, H)
    title(ax, W, H, "HopCIM system architecture",
          "A digital bit-serial SRAM compute-in-memory (CIM) endpoint inside the X-HEEP RISC-V microcontroller: "
          "microphone to keyword decision in hardware; the CPU only reads the decision")
    # board, FPGA
    box(ax, 0.2, 0.42, 12.6, 7.6, kind="cpu", fill="#fbfbfa", alpha=0, lw=0.8, r=0.08)
    ax.text(0.35, 7.9, f"{v('board')} board", fontsize=8.5, weight="bold", color=INK2, va="top")
    box(ax, 0.4, 1.62, 12.2, 6.0, kind="cpu", fill="#f6f6f4", lw=1.0, r=0.08)
    ax.text(0.55, 7.5, f"FPGA {v('fpga')}  ·  system clock {v('clk_mhz')} MHz (MMCM: VCO = {v('mmcm_vco')}, "
            f"divided by {v('mmcm_div')}); real time down to {v('min_clk_mhz')} MHz", fontsize=7.5, color=INK2, va="top")
    # microphone and host link
    box(ax, 0.55, 0.6, 2.45, 0.62, f"PDM MEMS microphone {v('mic')}", "on the board; 1-bit pulse-density output",
        kind="audio", tfs=7.5, fs=6.6, alpha=0.08, title_top=False)
    ax.text(12.65, 0.62, "USB: UART console and JTAG debug (BSCANE2) to the host PC", ha="right", fontsize=7,
            color=INK2, va="center")
    # ---------------- X-HEEP
    xl, xr = 0.6, 3.7
    box(ax, xl, 1.82, xr - xl, 5.38, kind="cpu", alpha=0.07, lw=1.1)
    ax.text(xl + 0.15, 7.1, "X-HEEP RISC-V MCU", fontsize=9, weight="bold", va="top")
    ax.text(xl + 0.15, 6.86, f"upstream commit {v('xheep_commit')} + 5 patches", fontsize=6.8, color=INK2, va="top")
    ix0, iw = xl + 0.2, xr - xl - 0.4
    box(ax, ix0, 5.5, iw, 1.05, f"{v('cpu').upper()} core",
        "loads tiles and parameters once,\nthen sleeps (WFI); per decision it\nwakes, reads the class: "
        f"{v('cpu_active')} cycles", kind="cpu", tfs=8, fs=6.6, alpha=0.18, title_top=False)
    ax.add_patch(Rectangle((ix0, 4.95), iw, 0.22, fc=tint(C["cpu"], 0.3), ec=C["cpu"], lw=0.8, zorder=2))
    ax.text(ix0 + iw / 2, 5.06, "OBI system bus", ha="center", va="center", fontsize=6.8, weight="bold")
    arrow(ax, (ix0 + iw / 2, 5.5), (ix0 + iw / 2, 5.17), style="<|-|>", lw=0.9)
    peri = [("SRAM", f"{v('ram_banks')} × {v('ram_kib')} KiB banks"), ("PLIC", "interrupt controller"),
            ("UART", "console"), ("Debug module", "JTAG over USB"), ("GPIO", "LEDs")]
    for i, (t, b) in enumerate(peri):
        yy = 4.3 - i * 0.5
        box(ax, ix0, yy, iw, 0.4, t, None, kind="cpu", tfs=7.2, alpha=0.1, align="left")
        ax.text(ix0 + iw - 0.08, yy + 0.2, b, ha="right", va="center", fontsize=6.6, color=INK2, zorder=4)
        ax.plot([xl + 0.08, ix0], [yy + 0.2, yy + 0.2], color=C["cpu"], lw=0.8)
    ax.plot([xl + 0.08, xl + 0.08], [5.06, 2.5], color=C["cpu"], lw=0.8)
    ax.plot([xl + 0.08, ix0], [5.06, 5.06], color=C["cpu"], lw=0.8)
    arrow(ax, (ix0 + 0.35, 4.7), (ix0 + 0.35, 5.5), lw=0.8, ls="--")          # PLIC -> core
    # ---------------- endpoint
    ex0, ex1 = 4.55, 12.4
    box(ax, ex0, 1.82, ex1 - ex0, 5.38, kind="cim", alpha=0.035, lw=1.3)
    ax.text(ex0 + 0.15, 7.1, "HopCIM endpoint", fontsize=9, weight="bold", va="top", color=C["cim"])
    ax.text(ex0 + 1.55, 7.1, "(rtl/cim_endpoint.sv)", fontsize=7, va="top", color=INK2)
    box(ax, ex0 + 0.2, 6.36, ex1 - ex0 - 0.4, 0.5, None,
        "32-bit OBI slave · registers CTRL, STATUS, FE_*, SEQ_*, AUD_*, CYCLES · engine arbiter: sequencer > front-end > CPU\n"
        "memory windows: X, SAMPLES, LRAW, FEAT, LOGITS, PARAMS, ACT (debug), WEIGHTS", kind="cpu", fs=6.6, alpha=0.12)
    # CPU data port -> endpoint; IRQ back
    path(ax, [(xr - 0.2, 6.3), (4.1, 6.3), (4.1, 6.6), (ex0 + 0.2, 6.6)], color=INK, lw=1.1)
    ax.text(3.76, 6.2, f"CPU data\nport: direct\ntap, no\ncrossbar;\n{v('cim_base')},\n{v('cim_window_kib')} KiB\nwindow",
            fontsize=6.1, color=INK2, va="top", ha="left", linespacing=1.15)
    path(ax, [(ex0 + 0.2, 4.15), (4.15, 4.15), (4.15, 3.95), (xr - 0.2, 3.95)], color=INK, lw=1.0, ls="--")
    ax.text(3.78, 3.83, f"decision\nIRQ (ext.\nline {v('irq_line')})", fontsize=6.2, color=INK2, va="top", ha="left")
    # audio column
    ax_, aw = ex0 + 0.2, 2.0
    box(ax, ax_, 2.02, aw, 1.75, "pdm_dec", f"PDM bits at {v('pdm_mhz')} MHz\n→ CIC, order {v('cic_order')}, ÷{v('cic_r')}\n"
        f"→ FIR, {v('fir_taps')} taps (Q{v('fir_q')})\n→ DC blocker\n→ int16 samples at {v('fs_khz')} kHz\n"
        f"({v('clk_mhz')} MHz ÷ {v('pdm_div')} ÷ {v('cic_r')}, exact)", kind="audio", tfs=8, fs=6.6, title_top=False)
    box(ax, ax_, 4.02, aw, 2.03, "cim_audio", f"audio ring {v('ring')} × int16\nhop controller, every {v('hop')} samples\n"
        f"({v('hop_ms')} ms):\n1. snapshot the hop maximum\n2. start cim_fe on frame h−1\n3. start cim_seq: window path;\n"
        "    network every k hops\n4. latch the class, raise IRQ", kind="audio", tfs=8, fs=6.4, align="left",
        title_top=False)
    # front-end
    fx_ = ax_ + aw + 0.25
    box(ax, fx_, 4.02, 2.0, 2.03, "cim_fe", f"per frame ({v('win')} samples, {v('win_ms')} ms):\nHann window (Q15), block exponent\n"
        f"▸ FFT step 1 on the CIM: {v('p_f1')} passes\ntwiddles (Q14)\n▸ FFT step 3 on the CIM: {v('p_f3')} passes\n"
        f"magnitude: exact isqrt\n▸ mel on the CIM: {v('p_mel')} passes\nlog2 (64-entry table) → lraw[{v('nmel')}]",
        kind="fe", tfs=8, fs=6.25, align="left", title_top=False)
    # sequencer
    sx = fx_ + 2.25
    sw = ex1 - 0.2 - sx
    box(ax, sx, 4.02, sw, 2.03, kind="seq", alpha=0.05, lw=1.0)
    ax.text(sx + 0.1, 5.98, "cim_seq", fontsize=8, weight="bold", va="top")
    box(ax, sx + 0.1, 5.0, sw - 0.2, 0.72, None, f"window path: lraw ring {v('nfr')} × {v('nmel')}, hop-max ring "
        f"{v('block_ring')},\nlog2fix16 → normalise → ▸ DCT on the CIM (2 passes\nper row) → requantise → FEAT {v('nfr')} × "
        f"{v('nmfcc')} int8", kind="wp", fs=6.2, alpha=0.16, align="left")
    box(ax, sx + 0.1, 4.1, sw - 0.2, 0.83, None, "layer sequencer: gather → ▸ passes on the CIM →\nrequantise (TFLite-exact; "
        "S: sign gate, 2 lanes)\n→ write back · ACT 2 × 25×5×64 int8 · PARAMS " + v("params") + "\nentries · POOL 64 · LOGITS 12, argmax",
        kind="seq", fs=6.2, alpha=0.16, align="left")
    # engine
    box(ax, fx_, 2.02, ex1 - 0.2 - fx_, 1.75, kind="cim", alpha=0.10, lw=1.1)
    ax.text(fx_ + 0.1, 3.7, "cim_engine: the CIM", fontsize=8, weight="bold", va="top")
    ax.text(fx_ + 0.1, 3.47, f"{v('tiles')} resident tiles × ({v('rows')} rows × {v('cols')} int8 columns) = "
            f"{v('weights_kib')} KiB\ninput x[{v('rows')}] of b ≤ {v('xb_max')} bits, bit-serial; {v('cols')} results "
            f"of {v('accw')} bits\npass issue interval D = max({v('d_min')}, b); result at t0 + D + {v('d_lat')}\n"
            f"FPGA emulation: {v('bram_banks')} weight banks of {v('bram_words')} × 32 bits\n({v('bram_tiles')} BRAM tiles), "
            f"{v('dsp')} DSPs (8 rows × 16 columns per cycle)", fontsize=6.5, va="top", linespacing=1.25)
    tl = E["tiles"]["tile_layer"]
    x0, y0, s = 10.45, 2.12, 0.105
    for t in range(128):
        r, c = divmod(t, 16)
        k = "free" if str(t) not in tl else ("fe" if t < 6 else ("wp" if t < 8 else "seq"))
        ax.add_patch(Rectangle((x0 + c * s, y0 + (7 - r) * s), s * 0.86, s * 0.86,
                               fc=tint(C[k], 0.6 if k != "free" else 0.3), ec="none", zorder=4))
    ax.text(x0 + 8 * s, y0 + 8 * s + 0.05, "the 128 tiles (figure 06)", fontsize=6, ha="center", color=INK2, va="bottom")
    # arrows
    mx = 1.8
    path(ax, [(mx, 1.22), (mx, 1.5), (ax_ + 0.6, 1.5), (ax_ + 0.6, 2.02)], color=C["audio"], lw=1.1)
    path(ax, [(ax_ + 1.4, 2.02), (ax_ + 1.4, 1.38), (2.6, 1.38), (2.6, 1.22)], color=C["audio"], lw=1.1, ls="--")
    ax.text(2.0, 1.53, f"PDM data, 1 bit per clock (pin {v('mic_pin_d')})", fontsize=6.3, color=INK2, va="bottom")
    ax.text(2.75, 1.27, f"PDM clock {v('pdm_mhz')} MHz = system clock ÷ {v('pdm_div')} (pin {v('mic_pins')})",
            fontsize=6.3, color=INK2, va="center")
    arrow(ax, (ax_ + 1.0, 3.77), (ax_ + 1.0, 4.02), lw=1.1, color=C["audio"])
    ax.text(ax_ + 1.08, 3.895, "samples", fontsize=6.0, color=INK2, va="center")
    arrow(ax, (ax_ + aw, 4.3), (fx_, 4.3), lw=1.1, color=C["audio"])
    ax.text(ax_ + aw + 0.125, 4.36, "frame", fontsize=5.8, color=INK2, va="bottom", ha="center")
    arrow(ax, (fx_ + 2.0, 5.3), (sx + 0.1, 5.3), lw=1.1, color=C["fe"])
    ax.text(fx_ + 2.125, 5.37, "lraw", fontsize=5.8, color=INK2, va="bottom", ha="center")
    path(ax, [(ax_ + 1.6, 6.05), (ax_ + 1.6, 6.14), (sx + 1.4, 6.14), (sx + 1.4, 6.05)], color=C["audio"], lw=1.0,
         style="<|-|>")
    ax.text((ax_ + sx) / 2 + 1.5, 6.165, "per hop: go and the hop maximum →;  ← done and the class", fontsize=5.9,
            color=INK2, va="bottom", ha="center")
    arrow(ax, (fx_ + 0.6, 4.02), (fx_ + 0.6, 3.77), lw=1.1, color=C["fe"], style="<|-|>")
    ax.text(fx_ + 0.68, 3.895, f"{v('p_fe_frame')} passes per frame, tiles 0–5", fontsize=5.8, color=INK2, va="center")
    arrow(ax, (sx + 0.35, 4.1), (sx + 0.35, 3.77), lw=1.1, color=C["seq"], style="<|-|>")
    ax.text(sx + 0.43, 3.935, f"DCT: 2 passes per row, tiles 6–7; network: {v('p_net')}\npasses per inference, tiles "
            f"{v('t_conv1')}–{v('t_fc')}", fontsize=5.8, color=INK2, va="center")
    ax.text(fx_ + 0.1, 2.1, "▸ = a step computed on the CIM tiles", fontsize=6.0, color=INK2, va="bottom")
    legend_row(ax, 0.3, 0.2, ["cpu", "audio", "fe", "wp", "seq", "cim"], fs=6.6)
    save(fig, "01_system_architecture", structural=[])



def axin(fig, W, H, x, y, w, h):
    return fig.add_axes([x / W, y / H, w / W, h / H])


def clean(a, keep=("bottom", "left")):
    for k in ("top", "right", "bottom", "left"):
        a.spines[k].set_visible(k in keep)


# ================================================================== 02 one hop, stage by stage
def fig02():
    W, H = 13.0, 7.6
    fig, ax = canvas(W, H)
    title(ax, W, H, "How it works: one 20 ms hop, stage by stage",
          f"Baseline S, a decision every hop, worst case (all {v('nfr')} feature rows recomputed). Time axis: cycles after "
          f"the hop's {v('hop')}th sample is written; system clock {v('clk_mhz')} MHz")
    g = axin(fig, W, H, 2.05, 3.05, 10.6, 3.55)
    clean(g, ("bottom",))
    lanes = [("audio", "pdm_dec, cim_audio"), ("fe", "cim_fe"), ("wp", "cim_seq: window path"),
             ("seq", "cim_seq: network"), ("cim", "cim_engine"), ("cpu", "CPU (CV32E20)")]
    ny = len(lanes)
    yc = {k: ny - 1 - i for i, (k, _) in enumerate(lanes)}
    XMAX = 98000
    g.set_xlim(0, XMAX)
    g.set_ylim(-0.6, ny + 0.05)
    g.set_yticks([])
    for k, lab in lanes:
        g.text(-1200, yc[k], lab, ha="right", va="center", fontsize=7.5, color=INK, weight="bold")
        g.add_patch(Rectangle((-900, yc[k] - 0.18), 500, 0.36, fc=tint(C[k], 0.45), ec=C[k], lw=0.8, clip_on=False))
        g.axhline(yc[k], color=RULE, lw=0.4, zorder=0)
    t_fe, t_wp, t_net = n("fe_lat_max"), n("wp_all_max"), n("cyc_net_s")
    t1, t2 = t_fe, t_fe + t_wp
    t3 = t2 + t_net
    hb = 0.5

    def bar(k, x0, w, fc=None, ec=None, hatch=None, lw=0.8, a=0.5):
        g.add_patch(Rectangle((x0, yc[k] - hb / 2), w, hb, fc=fc or tint(C[k], a), ec=ec or C[k], lw=lw, hatch=hatch,
                              zorder=3))
    bar("audio", 0, XMAX, a=0.18, lw=0.5)
    g.text(1500, yc["audio"], f"a 16 kHz sample is written to the ring every {v('cyc_per_sample')} cycles; the next hop "
           f"ends at cycle {v('hop_cycles')} ({v('clk_mhz')} MHz)", va="center", fontsize=6.8, zorder=4)
    bar("fe", 0, t_fe)
    g.text(t_fe + 600, yc["fe"], f"frame h−1 (480 samples) → lraw[{v('nmel')}]: ≤ {v('fe_lat_max')} cycles", va="center",
           fontsize=6.8)
    bar("wp", t1, t_wp)
    g.text(t2 + 600, yc["wp"], f"≤ {v('wp_all_max')} cycles for all {v('nfr')} rows ({v('wp_new')} when only the new row is "
           f"computed) → FEAT {v('nfr')} × {v('nmfcc')}", va="center", fontsize=6.8)
    segs = [("L0", n("cyc_L0"))]
    for l in range(4):
        segs += [(f"L{1 + 2 * l} dw", n("cyc_dw")), (f"L{2 + 2 * l} pw", n("cyc_pw"))]
    segs += [("", n("cyc_fc"))]
    x = t2
    for i, (lab, w) in enumerate(segs):
        bar("seq", x, w, a=0.62 if "dw" in lab else 0.32)
        if lab:
            g.text(x + w / 2, yc["seq"], lab, ha="center", va="center", fontsize=6.0, zorder=5)
        x += w
    g.text(t2, yc["seq"] + 0.38, f"{v('p_net')} passes: L0 {v('cyc_L0')}, each depthwise {v('cyc_dw')}, each pointwise "
           f"{v('cyc_pw')}, pool + FC {v('cyc_fc')}: {v('cyc_net_s')} cycles", fontsize=6.6, va="bottom", color=INK2)
    bar("cim", 0, t_fe, hatch="////", a=0.25)
    bar("cim", t1, t_wp, hatch="////", a=0.25)
    bar("cim", t2, t_net, a=0.45)
    g.text(t_fe / 2, yc["cim"] - 0.42, f"{v('p_fe_frame')} passes", ha="center", va="top", fontsize=6.3, color=INK2)
    g.text(t1 + t_wp / 2, yc["cim"] - 0.42, f"{n('nfr') * n('p_dct')} passes", ha="center", va="top", fontsize=6.3,
           color=INK2)
    g.text(t2 + t_net / 2, yc["cim"], f"busy {v('eng_busy_net')} of {v('cyc_net_s')} cycles ({v('eng_busy_pct')} %): "
           f"{v('p_net')} passes × {v('xb_net')} cycles", ha="center", va="center", fontsize=6.6, zorder=5)
    bar("cpu", 0, t3, fc="white", hatch="....", a=0.2, lw=0.5)
    g.text(t3 / 2, yc["cpu"], "asleep (WFI)", ha="center", va="center", fontsize=6.8, zorder=5,
           bbox=dict(fc="white", ec="none", pad=1.0))
    g.add_patch(Rectangle((t3, yc["cpu"] - hb / 2), 700, hb, fc=C["cpu"], ec=C["cpu"], zorder=4))
    g.annotate(f"IRQ: the CPU wakes, reads the class\nand sleeps again: {v('cpu_active')} cycles", xy=(t3 + 700, yc["cpu"]),
               xytext=(t3 + 2500, yc["cpu"] + 0.1), fontsize=6.6, va="center", arrowprops=dict(arrowstyle="-", lw=0.6,
               color=INK2))
    for xv, lab, yy, ha in [(n("worst_hop"), f"worst hop measured on the live path: {v('worst_hop')}", ny, "right"),
                            (n("hop_cycles_4m"), f"one hop at {v('min_clk_mhz')} MHz: {v('hop_cycles_4m')}", ny, "left")]:
        g.axvline(xv, color=INK, lw=0.7, ls=(0, (3, 2)), zorder=2)
        g.text(xv + (-500 if ha == "right" else 500), yy, lab, ha=ha, va="top", fontsize=6.6, color=INK)
    g.set_xticks(range(0, 100000, 10000))
    g.set_xticklabels([f"{t:,}" for t in range(0, 100000, 10000)])
    g.set_xlabel("cycles after the hop's last sample")
    ax.text(2.05, 2.62, f"Bars: each stage's worst case, measured in its own RTL testbench and drawn in hardware order. "
            f"Their sum, {v('stage_sum')}, is {v('stage_gap')} cycles below the worst hop measured on the live path "
            f"({v('worst_hop')}, hop monitor, 150 hops).",
            fontsize=6.8, color=INK2, va="top")
    # whole-hop budget
    b = axin(fig, W, H, 1.45, 0.55, 4.3, 1.35)
    clean(b, ("bottom",))
    b.set_xlim(0, n("hop_cycles"))
    b.set_ylim(-0.6, 1.6)
    b.set_yticks([])
    rows = [(1, f"{v('clk_mhz')} MHz", n("hop_cycles")), (0, f"{v('min_clk_mhz')} MHz", n("hop_cycles_4m"))]
    for y, lab, hc in rows:
        b.add_patch(Rectangle((0, y - 0.28), hc, 0.56, fc="#f2f1ee", ec=MUTED, lw=0.6))
        b.add_patch(Rectangle((0, y - 0.28), n("worst_hop"), 0.56, fc=tint(C["seq"], 0.5), ec=C["seq"], lw=0.8))
        b.text(-8000, y, lab, ha="right", va="center", fontsize=7.0, weight="bold")
    b.text(n("worst_hop") + 5000, 1, f"worst hop {v('worst_hop')} = {v('hop_util')} %\nof {v('hop_cycles')}; the rest is idle",
           va="center", fontsize=6.4)
    b.text(n("hop_cycles_4m") + 5000, 0, f"{v('hop_util_4m')} % of {v('hop_cycles_4m')}:\nmargin {v('margin_4m')} cycles",
           va="center", fontsize=6.4)
    b.set_xticks([0, 100000, 200000, 300000])
    b.set_xticklabels(["0", "100,000", "200,000", "300,000"])
    b.set_xlabel("cycles in one 20 ms hop", fontsize=7)
    ax.text(0.25, 2.2, "The whole hop", fontsize=8.5, weight="bold", va="top")
    ax.text(0.25, 1.86, "same work at\ntwo clocks", fontsize=6.6, color=INK2, va="top")
    # step list
    steps = [
        f"pdm_dec writes a {v('fs_khz')} kHz sample into the audio ring every {v('cyc_per_sample')} cycles.",
        f"At the hop's {v('hop')}th sample, cim_audio snapshots the hop maximum\nand starts cim_fe on frame h−1.",
        f"cim_fe: window, block exponent, {v('p_fe_frame')} CIM passes (FFT steps 1 and 3, mel)\nand its epilogue → lraw[{v('nmel')}].",
        f"Window path: lraw into the ring, log2 of the window maximum; then 1 or\n{v('nfr')} feature rows, {v('p_dct')} DCT passes each → FEAT.",
        f"Every k hops, the network: {v('p_net')} CIM passes, requantised between\nlayers → 12 logits.",
        f"cim_audio latches the argmax and raises the IRQ; the CPU reads the class\n({v('cpu_active')} cycles) and sleeps.",
    ]
    ax.text(7.75, 2.2, "The stages in order", fontsize=8.5, weight="bold", va="top")
    for i, st in enumerate(steps):
        yy = 1.93 - i * 0.31
        ax.add_patch(plt.Circle((7.87, yy - 0.06), 0.085, fc=INK, ec="none"))
        ax.text(7.87, yy - 0.06, str(i + 1), ha="center", va="center", fontsize=6.2, color="white", weight="bold")
        ax.text(8.03, yy, st, fontsize=6.5, va="top", linespacing=1.15)
    save(fig, "02_hop_operation", structural=[])


# ================================================================== 03 the whole pipeline
def step(ax, x, y, w, h, text, kind, cim=False, out=None, fs=6.4):
    col = C["cim"] if cim else C[kind]
    box(ax, x, y - h / 2, w, h, None, text, kind="cim" if cim else kind, fs=fs, alpha=0.22 if cim else 0.13,
        lw=1.3 if cim else 0.9, lsp=1.18)
    if cim:
        ax.add_patch(FancyBboxPatch((x + w - 0.36, y + h / 2 - 0.1), 0.32, 0.17, boxstyle="round,pad=0,rounding_size=0.03",
                                    fc=C["cim"], ec="none", zorder=4))
        ax.text(x + w - 0.2, y + h / 2 - 0.015, "CIM", ha="center", va="center", fontsize=5.6, color="white",
                weight="bold", zorder=5)
    if out:
        ax.text(x + w / 2, y - h / 2 - 0.05, out, ha="center", va="top", fontsize=5.9, color=INK2, family="DejaVu Sans Mono")


def fig03():
    W, H = 13.0, 8.0
    fig, ax = canvas(W, H)
    title(ax, W, H, "The whole pipeline: microphone to decision",
          "Every stage, the block that runs it (colour), the steps computed on the CIM tiles (CIM badge), and what each "
          "stage outputs (grey, below)")
    rows = [
        ("audio", "Audio path", "pdm_dec, cim_audio\ncontinuous", 6.5, [
            (f"PDM microphone\n1 bit per clock\n{v('pdm_mhz')} MHz", False, "1-bit stream"),
            (f"CIC filter\norder {v('cic_order')}, ÷{v('cic_r')}\n32-bit wrap-around", False, f"{v('fs_khz')} kHz"),
            (f"FIR filter\n{v('fir_taps')} taps, Q{v('fir_q')}\nundoes CIC droop", False, f"{v('fs_khz')} kHz"),
            ("DC blocker\nfirst order\n→ int16", False, f"int16, {v('fs_khz')} kHz"),
            (f"audio ring\n{v('ring')} × int16", False, "ring"),
            (f"hop controller\nevery {v('hop')} samples\n= {v('hop_ms')} ms", False, "go: frame h−1"),
        ]),
        ("fe", "Frame path", "cim_fe + CIM\nonce per hop", 4.75, [
            (f"frame\n{v('win')} samples\n({v('win_ms')} ms)", False, f"int16[{v('win')}]"),
            ("Hann window\nint16 × Q15", False, f"[{v('nfft')}] (zero pad)"),
            ("block exponent\npeak to [2¹⁴, 2¹⁵)\nround half up", False, f"X[{v('n1')}×{v('n2')}]"),
            (f"FFT step 1\n{v('n2')} × {v('n1')}-point DFT\ntile F1, {v('p_f1')} passes", True, f"A[{v('n1')}×{v('n2')}] cplx"),
            ("twiddles\nQ14 complex\nmultiply", False, f"B[{v('n1')}×{v('n2')}] cplx"),
            (f"FFT step 3\n{v('n1')} × {v('n2')}-point DFT\ntile F3, {v('p_f3')} passes", True, f"X[{v('bins')}] cplx"),
            (f"magnitude\nexact isqrt\n{v('bins')} bins", False, f"|X|[{v('bins')}]"),
            (f"mel filterbank\n{v('nmel')} bands\n4 tiles, {v('p_mel')} passes", True, f"mel[{v('nmel')}]"),
            ("log2\nleading one +\n64-entry table", False, f"lraw[{v('nmel')}] Q16"),
        ]),
        ("wp", "Window path", "cim_seq + CIM\nonce per hop", 3.0, [
            (f"lraw ring\n{v('nfr')} frames × {v('nmel')}", False, f"Q16 [{v('nfr')}×{v('nmel')}]"),
            (f"hop-max ring\n{v('block_ring')} hops\n→ window max", False, "max of 1 s"),
            ("log2fix16\n16 squarings\n(window max)", False, "lmx16, Q16"),
            (f"changed?\nyes: all {v('nfr')} rows\nno: the new row", False, "rows to do"),
            ("normalise\n(lraw − lmx16)·ln2\nfloor at ln 10⁻⁶", False, f"lmq[{v('nmel')}] Q8"),
            (f"DCT, {v('nmfcc')} of {v('nmel')}\ntiles D1, D2\n{v('p_dct')} passes per row", True, f"acc[{v('nmfcc')}]"),
            (f"requantise\n× M / 2^{v('rq_f')} + {v('in_zp')}\nsaturate to int8", False, f"int8[{v('nmfcc')}]"),
            (f"FEAT ring\n{v('nfr')} × {v('nmfcc')} int8\n= the model input", False, f"int8[{v('nfr')}×{v('nmfcc')}]"),
        ]),
        ("seq", "Network", "cim_seq + CIM\nevery k hops\n(k = 1, 2, 4)", 1.25, [
            (f"conv1 10×4, stride 2\ntiles {v('t_conv1')}–11\n{v('p_conv1')} passes", True, f"int8 {v('map_h')}×{v('map_w')}×{v('map_c')}"),
            (f"depthwise 3×3\n10 tiles per layer\n{v('p_dw')} passes", True, f"int8 {v('map_h')}×{v('map_w')}×{v('map_c')}"),
            (f"pointwise 1×1\n4 tiles per layer\n{v('p_pw')} passes", True, f"int8 {v('map_h')}×{v('map_w')}×{v('map_c')}"),
            (f"average pool\n{v('map_h')}×{v('map_w')} → 1\n(sums during L8)", False, f"int8[{v('map_c')}]"),
            (f"fully connected\n64 → 12, tile {v('t_fc')}\n{v('p_fc')} pass", True, "int8[12] logits"),
            ("argmax\nfirst maximum\n→ class", False, "class 0..11"),
            (f"IRQ → CPU\nreads the class\n{v('cpu_active')} cycles", False, None),
        ]),
    ]
    x0, x1 = 1.95, 12.8
    bh = 0.78
    for kind, lab, sub, y, steps_ in rows:
        ax.text(0.25, y + 0.2, lab, fontsize=8.5, weight="bold", va="center", color=C[kind])
        ax.text(0.25, y - 0.02, sub, fontsize=6.6, va="top", color=INK2, linespacing=1.2)
        k = len(steps_)
        gap = 0.24
        bw = (x1 - x0 - gap * (k - 1)) / k
        if kind == "seq":
            bw = 1.08
        xs = [x0 + i * (bw + gap) for i in range(k)]
        for i, (t, cim, out) in enumerate(steps_):
            kk = "cpu" if (kind == "seq" and i == k - 1) else kind
            step(ax, xs[i], y, bw, bh, t, kk, cim=cim, out=out)
            if i:
                arrow(ax, (xs[i - 1] + bw, y), (xs[i], y), lw=1.0, color=INK)
        rows_xs = (xs, bw)
        if kind == "seq":
            ax.add_patch(FancyBboxPatch((xs[1] - 0.06, y - bh / 2 - 0.3), 2 * bw + gap + 0.12, bh + 0.55,
                                        boxstyle="round,pad=0,rounding_size=0.06", fc="none", ec=C["seq"], lw=1.0,
                                        ls=(0, (4, 2)), zorder=1))
            ax.text(xs[1] + bw + gap / 2, y + bh / 2 + 0.13, "× 4 blocks (L1 … L8)", ha="center", va="bottom", fontsize=6.6,
                    color=C["seq"], weight="bold")
            ax.text(xs[-1] + bw + 0.12, y + 0.02, "Between layers every result\nis requantised as TFLite's\n"
                    "reference kernels do and\nwritten back to ACT; zero\npoints and SAME padding\nare applied as the next\n"
                    "layer's inputs are gathered.", fontsize=6.2, va="center", color=INK2, linespacing=1.18)
        if kind != "seq":
            xe = xs[-1] + bw / 2
            ny_ = [r for r in rows if r[3] < y][0]
            yn = ny_[3]
            path(ax, [(xe, y - bh / 2 - 0.2), (xe, (y + yn) / 2 - 0.05), (x0 + 0.3, (y + yn) / 2 - 0.05),
                      (x0 + 0.3, yn + bh / 2)], color=INK, lw=1.0)
    legend_row(ax, 0.25, 0.3, ["cpu", "audio", "fe", "wp", "seq", "cim"], fs=6.6)
    save(fig, "03_pipeline", structural=[])



def hm(a, data, cmap, vmin, vmax, xlabel=None, ylabel=None, title_=None, origin="upper", extent=None):
    im = a.imshow(data, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto", interpolation="nearest", origin=origin,
                  extent=extent)
    if xlabel:
        a.set_xlabel(xlabel, labelpad=1.5)
    if ylabel:
        a.set_ylabel(ylabel, labelpad=1.5)
    if title_:
        a.set_title(title_, loc="left", fontsize=8, weight="bold", pad=4)
    a.tick_params(length=2, pad=1.5)
    return im


def cap(ax, x, y, text, w=None, fs=6.5):
    ax.text(x, y, text, fontsize=fs, va="top", ha="left", color=INK, linespacing=1.22)


# ================================================================== 04 data flow through the frame path
def fig04():
    W, H = 13.0, 9.0
    fig, ax = canvas(W, H)
    title(ax, W, H, "Data flow through the front-end (frame path): one 30 ms frame to lraw[40]",
          f"Real values: frame {v('ex_frame')} of the test clip {v('ex_clip')}, computed by the bit-exact mapping model "
          "(model/cim_map.py = model/mfcc_int.py). Blue panels: computed on the CIM tiles")
    fr, X, Ar, Br = A["fe_fr16"], A["fe_X"], A["fe_Ar"], A["fe_Br"]
    xs = [0.6, 3.82, 7.04, 10.26]
    pw, ph = 2.45, 1.75
    y1, y2 = 6.25, 2.95
    # a waveform
    a = axin(fig, W, H, xs[0], y1, pw, ph)
    a.plot(np.arange(len(fr)), fr, color=INK, lw=0.6)
    hann = A["hann_q15"].astype(float) / 32768 * np.abs(fr).max()
    a.plot(np.arange(len(hann)), hann, color=C["fe"], lw=1.0, ls="--")
    a.set_xlim(0, n("win"))
    a.set_xticks([0, 160, 320, n("frame_last")])
    a.set_xlabel("sample n in the frame", labelpad=1.5)
    a.set_title(f"a  frame h−1: int16[{v('win')}]", loc="left", fontsize=8, weight="bold", pad=4)
    clean(a)
    a.tick_params(length=2, pad=1.5)
    # b X matrix
    m = np.abs(X).max()
    a = axin(fig, W, H, xs[1], y1, pw, ph)
    hm(a, X, DIV, -m, m, "n2 (column: one pass each)", "n1", f"b  X[n1][n2] = xb[32·n1 + n2]")
    a.set_xticks([0, 8, 16, 24, 31])
    a.set_yticks([0, 5, 10, 15])
    # c Re A
    for i, (dat, tt) in enumerate([(Ar, "c  FFT step 1 → Re A[k1][n2]"), (Br, "d  twiddled → Re B[k1][n2]")]):
        a = axin(fig, W, H, xs[2 + i], y1, pw, ph)
        mm = np.abs(dat).max()
        hm(a, dat, DIV, -mm, mm, "n2", "k1", tt)
        a.set_xticks([0, 8, 16, 24, 31])
        a.set_yticks([0, 5, 10, 15])
        if i == 0:
            for sp in a.spines.values():
                sp.set_edgecolor(C["cim"])
                sp.set_linewidth(1.6)
    capt1 = [
        f"Samples 320(h−1) … 320(h−1) + {v('frame_last')} of the audio\nring, multiplied by the Hann window (Q15;\n"
        f"dashed, scaled) and zero-padded to {v('nfft')} (epilogue).",
        f"Block exponent: the peak is shifted into\n[2¹⁴, 2¹⁵), round half up (here sh = {v('ex_sh')}).\n"
        f"The {v('nfft')} values are read as a {v('n1')} × {v('n2')} matrix;\nrow n1 = 15 is the padding.",
        f"Tile F1, one pass per column n2 ({v('p_f1')}\npasses, x = X[0..14][n2], b = {v('w_f1')} bits):\n"
        f"a {v('n1')}-point DFT, >> {v('sh_f1')}. The tile gives Re\nk1 = 0..8, Im k1 = 1..7; k1 = 9..15 by symmetry.",
        f"B[k1][n2] = A[k1][n2] · W^(k1·n2), W = e^(−i·2π/{v('nfft')}):\none Q14 complex multiply per element\n"
        f"({v('nfft')} per frame, epilogue), >> {v('sh_tw')}.",
    ]
    for i, t in enumerate(capt1):
        cap(ax, xs[i], y1 - 0.42, t)
    # arrows row 1
    for i in range(3):
        arrow(ax, (xs[i] + pw + 0.08, y1 + ph / 2), (xs[i + 1] - 0.38, y1 + ph / 2), lw=1.2,
              color=C["cim"] if i == 1 else C["fe"])
    # e |X|
    mag = A["fe_mag"]
    a = axin(fig, W, H, xs[0], y2, pw, ph)
    a.bar(np.arange(len(mag)), mag, width=1.0, color=tint(C["cim"], 0.75), ec="none")
    a.set_xlim(-0.5, n("bins") - 0.5)
    a.set_xticks([0, 32, 64, 96, n("bins") - 1])
    a.set_xlabel(f"bin k = k1 + 16·k2 (k · {v('fs')} / {v('nfft')} Hz)", labelpad=1.5)
    a.set_title(f"e  FFT step 3, |X[k]|, {v('bins')} bins", loc="left", fontsize=8, weight="bold", pad=4)
    clean(a)
    a.tick_params(length=2, pad=1.5)
    for sp in ("bottom", "left"):
        a.spines[sp].set_edgecolor(C["cim"])
    # f mel matrix with tiles
    M = A["mel_q"].astype(float)
    a = axin(fig, W, H, xs[1], y2, pw, ph)
    Mm = np.ma.masked_equal(M, 0)
    hm(a, Mm, SEQ_BLUE, 0, M.max(), "mel filter (column)", "bin k (row)", "f  mel matrix on 4 tiles")
    a.set_facecolor("white")
    for (r0, c0, w_, lab, ty, tx) in [(0, 0, 16, "MEL00", 46, 7.5), (0, 16, 16, "MEL01", 10, 23.5),
                                      (64, 16, 16, "MEL11", 112, 21), (64, 32, 8, "MEL12", 74, 35.5)]:
        a.add_patch(Rectangle((c0 - 0.5, r0 - 0.5), w_, 64, fill=False, ec=C["cim"], lw=1.2, zorder=3))
        a.text(tx, ty, lab, ha="center", va="center", fontsize=5.8, color=C["cim"], weight="bold")
    for tx, ty in [(7.5, 96), (35.5, 28)]:
        a.text(tx, ty, "not\nstored", ha="center", va="center", fontsize=5.4, color=MUTED, linespacing=1.1)
    a.set_xticks([0, 16, 32, n("nmel") - 1])
    a.set_yticks([0, 64, n("bins") - 1])
    # g mel
    mel = A["fe_mel"]
    a = axin(fig, W, H, xs[2], y2, pw, ph)
    a.bar(np.arange(len(mel)), mel, width=0.8, color=tint(C["cim"], 0.75), ec="none")
    a.set_yscale("log")
    a.set_xlim(-0.6, n("nmel") - 0.4)
    a.set_xticks([0, 16, 32, n("nmel") - 1])
    a.set_xlabel("mel band", labelpad=1.5)
    a.set_title(f"g  mel[{v('nmel')}] (log scale)", loc="left", fontsize=8, weight="bold", pad=4)
    clean(a)
    a.tick_params(length=2, pad=1.5, which="both")
    a.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    # h lraw
    lr = A["fe_lraw"] / 65536.0
    a = axin(fig, W, H, xs[3], y2, pw, ph)
    a.bar(np.arange(len(lr)), lr, width=0.8, color=tint(C["fe"], 0.75), ec="none")
    a.set_xlim(-0.6, n("nmel") - 0.4)
    a.set_ylim(0, lr.max() * 1.1)
    a.set_xticks([0, 16, 32, n("nmel") - 1])
    a.set_xlabel("mel band", labelpad=1.5)
    a.set_ylabel("lraw / 2¹⁶", labelpad=1.5)
    a.set_title(f"h  lraw[{v('nmel')}], Q16 log2", loc="left", fontsize=8, weight="bold", pad=4)
    clean(a)
    a.tick_params(length=2, pad=1.5)
    capt2 = [
        f"Tile F3, one pass per row k1 ({v('p_f3')} passes): x = [Re B[k1] |\nIm B[k1]] (64 rows, b = {v('w_f3')}), a "
        f"{v('n2')}-point DFT for\nk2 = 0..7 only (the mel filters use bins {v('mel_lo_bin')}..{v('mel_hi_bin')}), >> {v('sh_f3')};\n"
        "then |X| = isqrt(re² + im²), exact (epilogue).",
        f"The int8 mel matrix ({v('bins')} bins × {v('nmel')} filters). Only\nits 4 non-zero 64 × 16 blocks are stored "
        f"as\ntiles (outlined); the empty blocks are never\nrun. Input |X|, b = {v('w_mel')} bits.",
        f"{v('p_mel')} passes: filters 0–15 from MEL00, 16–31 from\nMEL01 plus MEL11 (accumulated in the engine),\n"
        "32–39 from MEL12.",
        f"log2 by leading one + 64-entry table (Q8);\nlraw = log2(mel)·{v('q8_to_q16')} + {v('q16_one')}·(sh + 5) − K16.\n"
        "Goes to the window path (figure 05).",
    ]
    for i, t in enumerate(capt2):
        cap(ax, xs[i], y2 - 0.42, t)
    for i in range(3):
        arrow(ax, (xs[i] + pw + 0.08, y2 + ph / 2), (xs[i + 1] - 0.38, y2 + ph / 2), lw=1.2,
              color=C["cim"] if i < 2 else C["fe"])
    path(ax, [(xs[3] + pw + 0.12, y1 + ph / 2), (xs[3] + pw + 0.25, y1 + ph / 2), (xs[3] + pw + 0.25, 5.15),
              (xs[0] + 0.25, 5.15), (xs[0] + 0.25, y2 + ph + 0.28)], color=C["cim"], lw=1.2)
    # bottom: four-step FFT and the per-frame CIM work
    box(ax, 0.6, 0.3, 5.6, 1.48, kind="cim", alpha=0.06, lw=0.9)
    ax.text(0.75, 1.68, f"Four-step FFT, {v('nfft')} = {v('n1')} × {v('n2')}", fontsize=8, weight="bold", va="top")
    ax.text(0.75, 1.42, f"input index n = 32·n1 + n2   (n1 = 0..15, n2 = 0..31)\n"
            f"step 1: a {v('n1')}-point DFT over n1 for each n2  → A[k1][n2]       (tile F1)\n"
            f"step 2: twiddle  B = A · W^(k1·n2)                                  (epilogue)\n"
            f"step 3: a {v('n2')}-point DFT over n2 for each k1  → bin k = k1 + 16·k2  (tile F3)\n\n"
            f"Exact reductions: a {v('n1')}-point DFT of real data has {v('n1')} real outputs (conjugate\n"
            f"symmetry), so step 1 is one {v('cols')}-column pass per n2; bins ≥ {v('bins')} are never computed\n"
            "because the mel matrix is zero there.",
            fontsize=6.4, va="top", family="DejaVu Sans Mono", linespacing=1.32)
    tx = 6.55
    ax.text(tx, 1.68, "CIM work per frame", fontsize=8, weight="bold", va="top")
    hdr = ["step", "tiles", "passes", "input b", "engine cycles"]
    rows_ = [["FFT step 1", "1 (F1)", v("p_f1"), v("w_f1"), v("ec_f1")], ["FFT step 3", "1 (F3)", v("p_f3"), v("w_f3"), v("ec_f3")],
             ["mel", "4", v("p_mel"), v("w_mel"), v("ec_mel")], ["frame path", "6", v("p_fe_frame"), "", v("ec_frame")],
             ["DCT (window path, per row)", "2 (D1, D2)", v("p_dct"), v("w_dct"), v("ec_dct")]]
    cx = [tx, tx + 1.85, tx + 2.75, tx + 3.45, tx + 4.2]
    for j, h_ in enumerate(hdr):
        ax.text(cx[j], 1.43, h_, fontsize=6.6, weight="bold", va="top", color=INK2)
    for i, r in enumerate(rows_):
        for j, c_ in enumerate(r):
            ax.text(cx[j], 1.24 - i * 0.175, c_, fontsize=6.6, va="top", weight="bold" if i == 3 else "normal")
    ax.text(tx, 0.08, f"A pass takes D = max({v('d_min')}, b) engine cycles. With the DCT the front-end uses "
            f"{v('fe_tiles')} tiles, {v('p_fe_total')} passes,\n{v('eng_cyc_fe')} engine cycles; the whole frame path, "
            f"epilogue included, takes ≤ {v('fe_lat_max')} cycles (RTL testbench).", fontsize=6.4, color=INK2, va="bottom")
    save(fig, "04_dataflow_frontend", structural=[])


# ================================================================== 05 data flow through the window path
def fig05():
    W, H = 13.0, 6.6
    fig, ax = canvas(W, H)
    title(ax, W, H, "Data flow through the window path: 49 frames of lraw to the int8 model input",
          f"Real values: the whole 1 s window of {v('ex_clip')} (window maximum {v('ex_clipmax')}, "
          f"lmx16 = log2fix16({v('ex_clipmax')}) = {v('ex_lmx16')}), bit-exact mapping model")
    L, Q, D, ACC, F = A["wp_lraw"] / 65536.0, A["wp_lmq"], A["dct_q"], A["wp_dct_acc"], A["feat"]
    y0, ph = 2.35, 3.25
    panels = [(0.6, 2.0), (3.6, 2.0), (6.95, 1.2), (8.75, 1.2), (10.45, 1.2)]
    a = axin(fig, W, H, panels[0][0], y0, panels[0][1], ph)
    im = hm(a, L, SEQ_AQUA, L.min(), L.max(), "mel band", "frame in the window",
            f"a  lraw ring {v('nfr')} × {v('nmel')} (÷ 2¹⁶)")
    cb = fig.colorbar(im, cax=axin(fig, W, H, panels[0][0] + panels[0][1] + 0.05, y0, 0.06, ph))
    cb.ax.tick_params(labelsize=5.5, length=2)
    a.set_xticks([0, 16, 32, n("nmel") - 1]); a.set_yticks([0, 12, 24, 36, n("nfr") - 1])
    a = axin(fig, W, H, panels[1][0], y0, panels[1][1], ph)
    im = hm(a, Q, SEQ_AQUA, Q.min(), Q.max(), "mel band", None, f"b  lmq: {v('nfr')} × {v('nmel')}, Q8")
    cb = fig.colorbar(im, cax=axin(fig, W, H, panels[1][0] + panels[1][1] + 0.05, y0, 0.06, ph))
    cb.ax.tick_params(labelsize=5.5, length=2)
    a.set_xticks([0, 16, 32, n("nmel") - 1]); a.set_yticks([0, 12, 24, 36, n("nfr") - 1])
    a = axin(fig, W, H, panels[2][0], y0, panels[2][1], ph)
    md = np.abs(D).max()
    hm(a, D, DIV, -md, md, "coefficient k", "mel band n", "c  DCT matrix")
    a.set_xticks([0, 5, 9]); a.set_yticks([0, 10, 20, 30, n("nmel") - 1])
    for sp in a.spines.values():
        sp.set_edgecolor(C["cim"]); sp.set_linewidth(1.6)
    a = axin(fig, W, H, panels[3][0], y0, panels[3][1], ph)
    ma = np.abs(ACC).max()
    hm(a, ACC, DIV, -ma, ma, "coefficient k", None, f"d  DCT out {v('nfr')} × {v('nmfcc')}")
    a.set_xticks([0, 5, 9]); a.set_yticks([0, 12, 24, 36, n("nfr") - 1])
    for sp in a.spines.values():
        sp.set_edgecolor(C["cim"]); sp.set_linewidth(1.6)
    a = axin(fig, W, H, panels[4][0], y0, panels[4][1], ph)
    zp = n("in_zp")
    mf = max(abs(F.max() - zp), abs(F.min() - zp))
    im = hm(a, F, DIV, zp - mf, zp + mf, "MFCC k", None, f"e  FEAT int8 {v('nfr')} × {v('nmfcc')}")
    a.set_xticks([0, 5, 9]); a.set_yticks([0, 12, 24, 36, n("nfr") - 1])
    cb = fig.colorbar(im, cax=axin(fig, W, H, 11.75, y0, 0.08, ph))
    cb.ax.tick_params(labelsize=6, length=2)
    cb.set_label(f"int8 (zero point {v('in_zp')} at the centre)", fontsize=6.2)
    for (xa, xb_) in [(3.05, 3.35), (6.1, 6.45), (8.2, 8.48), (9.98, 10.2)]:
        arrow(ax, (xa, y0 + ph * 0.62), (xb_, y0 + ph * 0.62), lw=1.2, color=C["wp"])
    caps = [
        (panels[0][0], f"Each hop the front-end's new lraw[{v('nmel')}] is copied\ninto ring row (h−1) mod {v('nfr')} "
         f"({v('lraw_copy')} cycles).\nFrames are normalised per 1 s window, so\nall {v('nfr')} rows are kept."),
        (panels[1][0], f"lmq = max(round((lraw − lmx16)·ln2), floor)\nln2 = {v('ln2q16')} / 2¹⁶, floor = {v('floor_q8')}\n"
         f"(= ln 10⁻⁶ in Q8). lmx16 = log2fix16 of the\nmaximum of the last {v('block_ring')} hop maxima."),
        (panels[2][0], f"int16 coefficients c =\n{v('dct_scale_bits')}·hi + lo, stored as\ntwo int8 halves:\n"
         f"D1: hi k 0..9, lo k 0..5\nD2: lo k 6..9"),
        (panels[3][0], f"Per row: {v('p_dct')} passes\n(tiles D1, D2; b = {v('w_dct')}),\nacc = {v('dct_scale_bits')}·y_hi + y_lo."),
        (panels[4][0], f"q = trunc(acc·M / 2^{v('rq_f')}\n+ {v('in_zp')}), saturated;\nM = {v('rq_m')}: the\nmodel's input "
         "scale."),
    ]
    for x_, t in caps:
        cap(ax, x_, y0 - 0.45, t)
    box(ax, 0.6, 0.2, 12.2, 0.72, kind="wp", alpha=0.08, lw=0.9)
    ax.text(0.75, 0.82, "Streaming rule (model/stream_int.py, in cim_seq):", fontsize=7, weight="bold", va="top")
    ax.text(0.75, 0.6, f"every hop the window moves by {v('hop')} samples. If log2fix16(window maximum) is unchanged, only "
            f"the new frame's row is computed ({v('wp_new')} cycles); if it changed, all {v('nfr')} rows are recomputed "
            f"(≤ {v('wp_all_max')} cycles).\nAfter every hop all rows are normalised with the current maximum, so every "
            "decision's features equal the reference computed on that 1 s window alone.", fontsize=6.6, va="top",
            linespacing=1.3)
    save(fig, "05_dataflow_windowpath", structural=[])


# ================================================================== 06 data flow through the network
def fig06():
    W, H = 13.0, 9.4
    fig, ax = canvas(W, H)
    title(ax, W, H, "Data flow through the network: the MLPerf Tiny int8 DS-CNN on the CIM",
          f"Real activations of {v('ex_clip')} (bit-exact to TFLite's reference kernels). Each 25×5×64 map is shown as "
          "it is stored in ACT: 125 positions (rows, p = 5·y + x) × 64 channels (columns)")
    names = ["feat", "L0_conv1", "L1_dw0", "L2_pw0", "L3_dw1", "L4_pw1", "L5_dw2", "L6_pw2", "L7_dw3", "L8_pw3", "pool", "L9_fc"]
    tiles_dw = [(v("t_dw0"), v("t_dw0e")), (v("t_dw1"), v("t_dw1e")), (v("t_dw2"), v("t_dw2e")), (v("t_dw3"), v("t_dw3e"))]
    tiles_pw = [(v("t_pw0"), v("t_pw0e")), (v("t_pw1"), v("t_pw1e")), (v("t_pw2"), v("t_pw2e")), (v("t_pw3"), v("t_pw3e"))]
    cards = {
        "feat": ("input FEAT", f"int8 {v('nfr')} × {v('nmfcc')} × 1\nfrom the window path\nzero point {v('in_zp')}", "wp"),
        "L0_conv1": ("L0 conv 10×4, stride 2", f"W 64×10×4×1, {v('macs_conv1')} MAC\ntiles {v('t_conv1')}–{v('t_c1e')}, "
                     f"4 passes × 125\nx = F − {v('in_zp')}; S: {v('cyc_L0')} cycles", "seq"),
        "pool": ("average pool", f"25×5 → 1 per channel\nsums during L8, then\n(a·{v('pool_m')}) >> {v('pool_s')} = ÷125", "seq"),
        "L9_fc": ("L9 fully connected", f"W 12×64, {v('macs_fc')} MAC\ntile {v('t_fc')}, {v('p_fc')} pass; out zero\n"
                  f"point {v('zp_logit')}; argmax → class", "seq"),
    }
    for l in range(4):
        cards[f"L{1 + 2 * l}_dw{l}"] = (f"L{1 + 2 * l} depthwise 3×3", f"W 1×3×3×64, {v('macs_dw')} MAC\ntiles "
                                        f"{tiles_dw[l][0]}–{tiles_dw[l][1]}, 10 passes × 125\nx = a + 128; S: {v('cyc_dw')} cycles", "seq")
        cards[f"L{2 + 2 * l}_pw{l}"] = (f"L{2 + 2 * l} pointwise 1×1", f"W 64×1×1×64, {v('macs_pw')} MAC\ntiles "
                                        f"{tiles_pw[l][0]}–{tiles_pw[l][1]}, 4 passes × 125\nx = a + 128; S: {v('cyc_pw')} cycles", "seq")
    cw, gap = 1.82, 0.2
    x0 = 0.55
    rows_y = [5.1, 1.05]
    hh = 2.35
    vmax = max(int(A[f"act_{k}"].max()) for k in names[1:10])
    for idx, k in enumerate(names):
        r, c = divmod(idx, 6)
        x = x0 + c * (cw + gap)
        y = rows_y[r]
        t, body, kind = cards[k]
        box(ax, x, y + hh + 0.12, cw, 0.74, t, body, kind=kind, tfs=7.2, fs=6.0, alpha=0.12, align="left", lsp=1.18)
        a = axin(fig, W, H, x + 0.28, y, cw - 0.3, hh)
        if k == "feat":
            F = A["feat"]
            zp = n("in_zp")
            mf = max(abs(F.max() - zp), abs(F.min() - zp))
            hm(a, F, DIV, zp - mf, zp + mf, "k", "frame")
            a.set_xticks([0, 9]); a.set_yticks([0, n("nfr") - 1])
        elif k == "pool":
            p = A["act_pool"]
            a.barh(np.arange(64), p - (-128), left=-128, height=0.8, color=tint(C["seq"], 0.7), ec="none")
            a.set_ylim(63.5, -0.5); a.set_xlim(-128, max(int(p.max()) + 10, -60))
            a.set_yticks([0, 63]); a.set_xticks([-128, int(np.ceil(p.max() / 10.0) * 10) if p.max() > -100 else -100])
            a.set_ylabel("channel", labelpad=1.5); a.set_xlabel("int8", labelpad=1.5)
            clean(a); a.tick_params(length=2, pad=1.5)
        elif k == "L9_fc":
            lg = A["act_L9_fc"]
            cls = int(np.argmax(lg))
            cols_ = [C["seq"] if i == cls else tint(C["seq"], 0.35) for i in range(12)]
            a.barh(np.arange(12), lg - (-128), left=-128, height=0.75, color=cols_, ec="none")
            a.set_ylim(11.6, -0.6)
            a.set_yticks(range(12))
            a.set_yticklabels(["down", "go", "left", "no", "off", "on", "right", "stop", "up", "yes", "silence", "unknown"],
                              fontsize=6)
            a.set_xlim(-128, 140); a.set_xticks([-128, 0, 127])
            a.text(lg[cls] + 3, cls, v("ex_logit_yes"), va="center", fontsize=6.2, weight="bold")
            a.set_xlabel("logit (int8)", labelpad=1.5)
            clean(a); a.tick_params(length=2, pad=1.5)
        else:
            act = A[f"act_{k}"].reshape(125, 64)
            im = hm(a, act, SEQ_VIOLET, -128, vmax, "channel", "position p")
            a.set_xticks([0, 63]); a.set_yticks([0, n("pos_last")])
        if idx < len(names) - 1 and c < 5:
            arrow(ax, (x + cw + 0.01, y + hh / 2), (x + cw + gap - 0.01, y + hh / 2), lw=1.1, color=INK)
    path(ax, [(x0 + 5 * (cw + gap) + cw / 2 + 0.14, rows_y[0] - 0.38), (x0 + 5 * (cw + gap) + cw / 2 + 0.14, rows_y[0] - 0.55),
              (x0 + cw / 2, rows_y[0] - 0.55), (x0 + cw / 2, rows_y[1] + hh + 0.12 + 0.74)], color=INK, lw=1.1)
    cb = fig.colorbar(im, cax=axin(fig, W, H, 12.62, rows_y[0] + 0.2, 0.08, hh - 0.4))
    cb.ax.tick_params(labelsize=5.5, length=2)
    ax.text(12.66, rows_y[0] + hh - 0.12, "int8", fontsize=6, ha="center", va="bottom")
    ax.text(12.66, rows_y[0] + 0.12, "−128 = 0\n(ReLU)", fontsize=5.4, ha="center", va="top", color=INK2)
    ax.text(0.55, 0.62, f"Every layer's input carries its zero point (x = v − zp, 9 bits: {v('conv1_xmin_doc')}..{v('conv1_xmax_doc')} for conv1, 0..{v('pw_xmax')} "
            f"for the others), so a pass gives Σ W·(v − zp) exactly and SAME-padding taps are simply 0. Each result is "
            f"requantised per channel\n(bias, multiplier, shift; TFLite's double rounding) to int8 with zero point "
            f"{v('zp_act')} (the ReLU floor). In total: {v('n_weights')} int8 weights ({v('weights_kib_net')} KiB), "
            f"{v('n_bias')} biases, {v('macs')} MACs, {v('p_net')} passes on {v('net_tiles')} tiles; {v('cyc_net_s')} cycles "
            f"(S, RTL), {v('cyc_net_board')} go to interrupt on the board.", fontsize=6.5, va="top", color=INK2,
            linespacing=1.3)
    save(fig, "06_dataflow_network", structural=[])



def tile_kind(t):
    tl = E["tiles"]["tile_layer"].get(str(t))
    if tl is None:
        return "free", ""
    if t < 6:
        return "fe", tl
    if t < 8:
        return "wp", tl
    L = int(tl[1:])
    if L == 0:
        j = t - n("t_conv1")
        return "conv", f"L0\nc{16 * j}–{16 * j + 15}"
    if L == 9:
        return "fc", "L9\nFC"
    if L % 2 == 1:
        g = (t - n("t_dw0")) % 14
        return "dw", f"L{L}\ng{g}"
    j = (t - n("t_pw0")) % 14
    return "pw", f"L{L}\nc{16 * j}–{16 * j + 15}"


TK = {"fe": (C["fe"], 0.35), "wp": (C["wp"], 0.35), "conv": (C["seq"], 0.75), "dw": (C["seq"], 0.22),
      "pw": (C["seq"], 0.48), "fc": ("#231a63", 0.85), "free": (C["free"], 0.18)}


# ================================================================== 07 the 128 tiles
def fig07():
    W, H = 13.0, 6.3
    fig, ax = canvas(W, H)
    title(ax, W, H, "Mapping onto the CIM: what each of the 128 tiles holds",
          f"From the mapping models (model/cim_map.py, model/cim_net_map.py), as the firmware loads them once at start-up. "
          f"Each tile is {v('rows')} rows × {v('cols')} int8 columns = {v('tile_kib')} KiB")
    s_, x0, ytop = 0.56, 0.45, 5.4
    for t in range(n("tiles")):
        r, c = divmod(t, 16)
        x, y = x0 + c * s_, ytop - (r + 1) * s_
        k, lab = tile_kind(t)
        col, a = TK[k]
        ax.add_patch(Rectangle((x + 0.02, y + 0.02), s_ - 0.04, s_ - 0.04, fc=tint(col, a), ec=col if k != "free" else
                               tint(C["free"], 0.5), lw=0.7))
        ax.text(x + 0.05, y + s_ - 0.05, str(t), fontsize=4.9, va="top", ha="left", color=INK2 if k != "fc" else "white")
        if lab:
            ax.text(x + s_ / 2, y + s_ / 2 - 0.06, lab, fontsize=5.0, ha="center", va="center", linespacing=1.05,
                    color="white" if k in ("fc", "conv") else INK, weight="bold" if k in ("fe", "wp") else "normal")
    for r in range(8):
        ax.text(x0 - 0.06, ytop - (r + 0.5) * s_, f"{16 * r}", ha="right", va="center", fontsize=5.6, color=MUTED)
    ax.text(x0, 0.75, f"Tile t is written through the WEIGHTS window ({v('off_weights')} + t × {v('tile_kib')} KiB). "
            f"Front-end: tiles 0–7 (cim_fe uses 0–5, the window path's DCT 6–7). Network: tiles {v('t_conv1')}–{v('t_fc')}, "
            f"relative to the sequencer's tile base {v('t_conv1')}:\nL0 at +0 … +3, depthwise layer l at +4 + 14l + g "
            f"(g = 0..9), pointwise layer l at +14 + 14l + j (j = 0..3), FC at +60. Tiles {v('t_free0')}–{v('t_last')} "
            f"({v('tiles_free')}) are free.", fontsize=6.6, va="top", color=INK2, linespacing=1.3)
    # legend and utilisation
    lx = 9.75
    ax.text(lx, 5.42, "Tiles per use, and how full they are", fontsize=8.5, weight="bold", va="top")
    items = [
        ("fe", "front-end, cim_fe", f"6 tiles: F1, F3, MEL00/01/11/12", None),
        ("wp", "window path: DCT", "2 tiles: D1, D2", None),
        ("conv", "L0 conv 10×4", f"4 tiles ({v('t_conv1')}–{v('t_c1e')}): {v('w_conv1')} weights", v("util_conv1")),
        ("dw", "depthwise L1, L3, L5, L7", f"4 × 10 tiles: {v('w_dw')} weights each", v("util_dw")),
        ("pw", "pointwise L2, L4, L6, L8", f"4 × 4 tiles: {v('w_pw')} weights each", v("util_pw")),
        ("fc", "L9 fully connected", f"1 tile ({v('t_fc')}): {v('w_fc')} weights", v("util_fc")),
        ("free", "free", f"{v('tiles_free')} tiles", None),
    ]
    for i, (k, nm, det, u) in enumerate(items):
        y = 5.0 - i * 0.5
        col, a = TK[k]
        ax.add_patch(Rectangle((lx, y - 0.13), 0.26, 0.26, fc=tint(col, a), ec=col, lw=0.7))
        ax.text(lx + 0.36, y + 0.05, nm, fontsize=7, weight="bold", va="center")
        ax.text(lx + 0.36, y - 0.13, det, fontsize=6.3, va="center", color=INK2)
        if u is not None:
            bx = lx + 2.35
            ax.add_patch(Rectangle((bx, y - 0.2), 0.62, 0.11, fc="#f2f1ee", ec=MUTED, lw=0.4))
            ax.add_patch(Rectangle((bx, y - 0.2), 0.62 * float(u) / 100, 0.11, fc=col, ec="none"))
            ax.text(bx + 0.31, y + 0.0, f"{u} %", fontsize=6.2, ha="center", va="center")
    ax.text(lx, 1.45, f"Bars: model weights ÷ tile capacity. A depthwise\ntile is block-diagonal (7 channels × 9 taps = "
            f"{v('dw_rows')}\nweights of {v('rows')} × {v('cols')}), so the {v('dw_kib')} KiB of\ndepthwise weights occupy "
            f"{v('dw_tile_kib')} KiB of tiles; it is the price\nof running every layer on the same CIM.",
            fontsize=6.4, va="top", color=INK2, linespacing=1.25)
    save(fig, "07_tile_map", structural=[str(t) for t in range(128)])     # tile indices


# ================================================================== 08 inside the tiles
def fig08():
    W, H = 13.0, 9.0
    fig, ax = canvas(W, H)
    title(ax, W, H, "Mapping inside the tiles: the real int8 weights of each kind of tile",
          "Each panel is one 64-row × 16-column tile as stored in the CIM: rows = the pass's 64 inputs, columns = its 16 "
          "outputs. White = 0. Colour = int8 weight (blue < 0 < orange), scaled per tile")
    T = A["tiles"]
    pw_, ph_ = 0.56, 2.24
    fe = [
        (0, "F1 · tile 0", f"rows n1 0..15\ncols 0–8: Re k1 0..8\ncols 9–15: Im k1 1..7\n{v('p_f1')} passes / frame"),
        (1, "F3 · tile 1", f"rows 0–31: Re B[n2]\nrows 32–63: Im B[n2]\ncols 0–7: Re, 8–15: Im\nk2 0..7; {v('p_f3')} passes"),
        (2, "MEL00 · tile 2", "bins 0..63\n× filters 0..15"),
        (3, "MEL01 · tile 3", "bins 0..63\n× filters 16..31"),
        (4, "MEL11 · tile 4", "bins 64..127\n× filters 16..31\n(accumulated onto\nMEL01's result)"),
        (5, "MEL12 · tile 5", "bins 64..127\n× filters 32..39"),
        (6, "D1 · tile 6", "rows n 0..39\ncols 0–9: hi, k 0..9\ncols 10–15: lo, k 0..5\n(c = 256·hi + lo)"),
        (7, "D2 · tile 7", "rows n 0..39\ncols 0–3: lo, k 6..9"),
    ]
    net = [
        (n("t_conv1"), f"L0 conv · tile {v('t_conv1')}", f"row 4·fy + fx ({v('conv1_rows')})\ncol n: channel 16·j + n\n"
         "(tile 8 + j; j = 0)"),
        (n("t_dw0"), f"L1 dw · tile {v('t_dw0')}", f"row 7·(3·fy + fx) + c′\ncol c′, channel 7g + c′\n(g = 0): block-diagonal"),
        (n("t_dw0e"), f"L1 dw · tile {v('t_dw0e')}", f"g = 9: channel {v('dw_last_ch')}\nonly, 9 weights"),
        (n("t_pw0"), f"L2 pw · tile {v('t_pw0')}", "row: input channel\ncol: output channel\n0..15 (j = 0)"),
        (n("t_fc"), f"L9 FC · tile {v('t_fc')}", "row: pooled input\ncols 0–11: the\n12 classes"),
    ]
    xs = [0.75 + i * 1.55 for i in range(8)]
    for row, (items, y) in enumerate([(fe, 5.25), (net, 1.45)]):
        for i, (t, nm, desc) in enumerate(items):
            a = axin(fig, W, H, xs[i], y, pw_, ph_)
            w = T[t].astype(float)
            m = np.abs(w).max()
            a.set_facecolor("white")
            a.imshow(np.ma.masked_equal(w, 0), cmap=DIV, vmin=-m, vmax=m, aspect="auto", interpolation="nearest")
            for rr in range(0, 64, 8):
                a.axhline(rr - 0.5, color=RULE, lw=0.3)
            a.set_xticks([0, 15])
            a.set_yticks([0, 15, 31, 39, 63] if t in (0, 1, 6, 7, n("t_conv1")) else [0, 31, 63])
            a.tick_params(length=2, pad=1, labelsize=5.6)
            for sp in a.spines.values():
                sp.set_edgecolor(C["fe"] if t < 6 else (C["wp"] if t < 8 else C["seq"]))
                sp.set_linewidth(1.2)
            ax.text(xs[i] - 0.18, y + ph_ + 0.1, nm, fontsize=7, weight="bold", va="bottom")
            ax.text(xs[i] - 0.18, y - 0.13, desc, fontsize=6.0, va="top", linespacing=1.2)
    ax.text(0.3, 7.95, "Front-end tiles (loaded from model/mfcc_tables.npz)", fontsize=8.5, weight="bold", color=C["fe"])
    ax.text(0.3, 4.15, "Network tiles (built from the unchanged .tflite weights)", fontsize=8.5, weight="bold",
            color=C["seq"])
    box(ax, 8.65, 1.25, 4.15, 2.5, kind="cpu", alpha=0.05, lw=0.8)
    ax.text(8.8, 3.62, "How a pass uses a tile", fontsize=8, weight="bold", va="top")
    ax.text(8.8, 3.36, f"y[n] = Σ_r W[r][n] · x[r],  r = 0..{v('row_last')},  n = 0..15\n"
            f"x is the {v('rows')}-entry input vector, sent bit-serially\n(b bits; {v('xb_net')} for every network pass).\n\n"
            "conv1: one tile per 16 output channels; 40 rows\nused (10 × 4 taps), so 4 passes give 64 channels.\n"
            f"depthwise: 7 channels share one tile; channel c′'s\n9 taps sit in rows c′, c′ + 7, …, c′ + 56, all in\n"
            f"column c′. 10 tiles per layer cover 64 channels.\npointwise and FC: dense, rows = input channels.\n"
            "front-end: the DFT, mel and DCT matrices, laid out\nso that one pass computes 16 useful outputs.",
            fontsize=6.4, va="top", linespacing=1.27)
    save(fig, "08_tile_layouts", structural=["31", "39", "56"])


# ================================================================== 09 building the input vector of a pass
def cells(ax, x, y, nr, nc, cw, ch, fc="white", ec=RULE, lw=0.3):
    for r in range(nr):
        for c in range(nc):
            ax.add_patch(Rectangle((x + c * cw, y - (r + 1) * ch), cw, ch, fc=fc, ec=ec, lw=lw))


def xvec(ax, x, ytop, ch, colors, label, w=0.16):
    for r in range(64):
        ax.add_patch(Rectangle((x, ytop - (r + 1) * ch), w, ch, fc=colors[r], ec="white", lw=0.15))
    ax.add_patch(Rectangle((x, ytop - 64 * ch), w, 64 * ch, fill=False, ec=INK2, lw=0.6))
    ax.text(x + w / 2, ytop + 0.05, label, ha="center", va="bottom", fontsize=6.2, weight="bold")
    for r in (0, 63):
        ax.text(x - 0.04, ytop - (r + 0.5) * ch, str(r), ha="right", va="center", fontsize=5.2, color=MUTED)


def tile_icon(ax, x, y, w, h, lab, kind="cim"):
    ax.add_patch(Rectangle((x, y), w, h, fc=tint(C[kind], 0.25), ec=C[kind], lw=0.9))
    ax.text(x + w / 2, y + h / 2, lab, ha="center", va="center", fontsize=5.8, linespacing=1.1)


def fig09():
    W, H = 13.0, 8.9
    fig, ax = canvas(W, H)
    title(ax, W, H, "Mapping the activations: how the sequencer builds each pass's 64-entry input vector",
          "The gather writes one chunk of up to 8 rows per cycle into the idle input bank of the engine (cim_seq.sv, "
          "model/cim_net_map.py). Example output position: (oy, ox) = (12, 2)")
    oy, ox = 12, 2
    taps = [tint(C["seq"], 0.25 + 0.06 * k) for k in range(10)]
    # ---------------- (a) conv1
    ax.text(0.3, 7.95, "a  L0 conv 10×4, stride 2", fontsize=8.5, weight="bold", va="top")
    fx0, fy0, cw, ch = 0.75, 7.45, 0.075, 0.052
    cells(ax, fx0, fy0, n("nfr"), n("nmfcc"), cw, ch, fc=tint(C["wp"], 0.08))
    iy0, ix0 = 2 * oy - n("pad_top"), 2 * ox - n("pad_left")
    for fy in range(10):
        for fx in range(4):
            ax.add_patch(Rectangle((fx0 + (ix0 + fx) * cw, fy0 - (iy0 + fy + 1) * ch), cw, ch, fc=taps[fy], ec="none"))
    ax.add_patch(Rectangle((fx0 + ix0 * cw, fy0 - (iy0 + 10) * ch), 4 * cw, 10 * ch, fill=False, ec=C["seq"], lw=1.2))
    ax.add_patch(Rectangle((fx0 - cw, fy0 + 4 * ch - 10 * ch), 4 * cw, 10 * ch, fill=False, ec=C["seq"], lw=0.8,
                           ls=(0, (2, 1.5))))
    ax.text(fx0 + 5 * cw, fy0 - 49 * ch - 0.06, f"FEAT {v('nfr')} × {v('nmfcc')}\n(rows: frames)", ha="center",
            fontsize=6.3, weight="bold", va="top")
    ax.text(fx0 + 10 * cw + 0.08, fy0 - (iy0 + 5) * ch, f"iy = 2·oy − {v('pad_top')} + fy = 20..29\n"
            f"ix = 2·ox − {v('pad_left')} + fx = 3..6", fontsize=6.0, va="center")
    ax.text(fx0 + 10 * cw + 0.08, fy0 + 0.0, "dashed: (0, 0); taps\noutside are 0 (SAME)", fontsize=5.8, va="top",
            color=INK2)
    cols = ["white"] * 64
    for fy in range(10):
        for fx in range(4):
            cols[4 * fy + fx] = taps[fy]
    xvec(ax, 3.0, 7.45, 0.042, cols, "X[64]")
    ax.text(3.22, 7.45 - 20 * 0.042, f"row r = 4·fy + fx\nx = F − {v('in_zp')}\nrows 40–63: 0", fontsize=6.0, va="center")
    arrow(ax, (fx0 + 4 * cw * 2 + 0.95, 6.6), (2.95, 6.6), lw=1.0)
    for j in range(4):
        tile_icon(ax, 4.35, 7.05 - j * 0.6, 0.62, 0.45, f"tile {n('t_conv1') + j}")
        arrow(ax, (3.2, 6.1), (4.33, 7.28 - j * 0.6), lw=0.6, color=MUTED)
        ax.text(5.05, 7.28 - j * 0.6, f"→ channels\n{16 * j}–{16 * j + 15}", fontsize=5.8, va="center")
    ax.text(4.35, 4.75, f"4 passes per position × {v('positions')}\n= {v('p_conv1')} passes; then requantise\n"
            "→ ACT map, position p = 5·oy + ox", fontsize=6.2, va="top")
    # ---------------- (b) depthwise
    ax.text(6.75, 7.95, "b  depthwise 3×3 (L1, L3, L5, L7)", fontsize=8.5, weight="bold", va="top")
    gx, gy, gc = 7.1, 7.45, 0.12
    cells(ax, gx, gy, n("map_h"), n("map_w"), gc, 0.1, fc=tint(C["seq"], 0.06))
    for fy in range(3):
        for fx in range(3):
            ax.add_patch(Rectangle((gx + (ox - 1 + fx) * gc, gy - (oy - 1 + fy + 1) * 0.1), gc, 0.1,
                                   fc=taps[3 * fy + fx], ec=C["seq"], lw=0.4))
    ax.text(gx + 2.5 * gc, gy + 0.08, f"ACT map {v('map_h')} × {v('map_w')}\n(one word = 7 channels)", ha="center",
            fontsize=6.0, weight="bold", va="bottom")
    ax.text(gx + 5 * gc + 0.08, gy - (oy + 0.5) * 0.1, "3 × 3 taps around\n(oy, ox): 9 ACT\nwords of group g,\n"
            "one per cycle", fontsize=6.0, va="center")
    cols = ["white"] * 64
    for k in range(9):
        for c in range(7):
            cols[7 * k + c] = taps[k]
    xvec(ax, 9.25, 7.45, 0.042, cols, "X[64]")
    ax.text(9.47, 7.45 - 30 * 0.042, "row 7·tap + c′\ntap = 3·fy + fx\nc′ = 0..6\nx = a + 128\nrow 63: 0",
            fontsize=6.0, va="center")
    arrow(ax, (gx + 5 * gc + 1.1, 6.6), (9.2, 6.6), lw=1.0)
    tile_icon(ax, 10.6, 6.25, 0.72, 0.7, f"tile\n{v('t_dw0')} + 14l\n+ g")
    arrow(ax, (9.45, 6.6), (10.58, 6.6), lw=0.8)
    ax.text(11.42, 6.6, "→ 7 outputs:\nchannels\n7g … 7g + 6", fontsize=6.0, va="center")
    ax.text(10.6, 5.95, f"{v('dw_groups')} groups per position (g = 9 holds\nonly channel {v('dw_last_ch')}): 10 passes × "
            f"{v('positions')}\n= {v('p_dw')} passes per layer, one every\n9 cycles: the gather keeps up with the\nengine "
            "(7 values per cycle)", fontsize=6.0, va="top")
    # ---------------- (c) pointwise
    ax.text(0.3, 3.95, "c  pointwise 1×1 (L2, L4, L6, L8)", fontsize=8.5, weight="bold", va="top")
    wx, wy = 0.75, 3.35
    for wd in range(10):
        for ln in range(7):
            c = 7 * wd + ln
            if c >= 64:
                continue
            ax.add_patch(Rectangle((wx + ln * 0.13, wy - (wd + 1) * 0.2), 0.13, 0.2, fc=tint(C["seq"], 0.15 + 0.06 * (wd % 2)),
                                   ec="white", lw=0.4))
            ax.text(wx + ln * 0.13 + 0.065, wy - (wd + 0.5) * 0.2, str(c), fontsize=4.4, ha="center", va="center")
    ax.text(wx + 0.455, wy + 0.06, "ACT at position p:\n10 words × 7 lanes", fontsize=6.0, ha="center", va="bottom",
            weight="bold")
    cols = [tint(C["seq"], 0.15 + 0.06 * ((r // 7) % 2)) for r in range(64)]
    xvec(ax, 2.55, 3.35, 0.031, cols, "X[64]")
    ax.text(2.77, 3.35 - 32 * 0.031, "row = input\nchannel c\nx = a + 128", fontsize=6.0, va="center")
    arrow(ax, (wx + 0.95, 2.35), (2.5, 2.35), lw=1.0)
    for j in range(4):
        tile_icon(ax, 3.95, 3.15 - j * 0.5, 0.75, 0.38, f"tile {v('t_pw0')}\n+ 14l + {j}")
        arrow(ax, (2.75, 2.0), (3.93, 3.34 - j * 0.5), lw=0.6, color=MUTED)
        ax.text(4.78, 3.34 - j * 0.5, f"→ out {16 * j}–{16 * j + 15}", fontsize=5.8, va="center")
    ax.text(3.95, 1.05, f"the same X feeds 4 passes:\n4 × {v('positions')} = {v('p_pw')} passes per layer", fontsize=6.2,
            va="top")
    # ---------------- (d) pool + FC
    ax.text(6.75, 3.95, "d  average pool and L9 fully connected", fontsize=8.5, weight="bold", va="top")
    px = 7.1
    cells(ax, px, 3.35, 1, 16, 0.1, 0.25, fc=tint(C["seq"], 0.15))
    ax.text(px + 0.8, 3.42, "POOL: 64 channel sums (16-bit), accumulated as L8 is written", fontsize=6.0, va="bottom")
    ax.text(px + 1.7, 3.0, "…", fontsize=8, va="center")
    arrow(ax, (px + 0.8, 3.08), (px + 0.8, 2.62), lw=1.0)
    ax.text(px + 0.9, 2.85, f"÷{v('positions')} as (a·{v('pool_m')}) >> {v('pool_s')}, rounded as TFLite; x = pooled + 128",
            fontsize=6.0, va="center")
    xs_ = [tint(C["seq"], 0.3)] * 64
    for r in range(64):
        ax.add_patch(Rectangle((px + r * 0.05, 2.35), 0.05, 0.22, fc=xs_[r], ec="white", lw=0.15))
    ax.add_patch(Rectangle((px, 2.35), 3.2, 0.22, fill=False, ec=INK2, lw=0.6))
    ax.text(px - 0.05, 2.46, "X[64]", fontsize=6.2, ha="right", va="center", weight="bold")
    arrow(ax, (px + 1.6, 2.35), (px + 1.6, 1.95), lw=1.0)
    tile_icon(ax, px + 1.1, 1.45, 1.0, 0.48, f"tile {v('t_fc')}: 1 pass")
    arrow(ax, (px + 2.1, 1.69), (px + 2.7, 1.69), lw=1.0)
    ax.text(px + 2.78, 1.69, "12 logits → requantise\n(zero point 14) → argmax\n→ class, IRQ", fontsize=6.0,
            va="center")
    ax.text(px, 1.0, f"Every network pass has b = {v('xb_net')} bits (x = v − zp: {v('conv1_xmin_doc')}..{v('conv1_xmax_doc')} for conv1, 0..{v('pw_xmax')} "
            "for the\nothers) and no accumulation: the sequencer requantises each pass's results directly.",
            fontsize=6.0, va="top", color=INK2)
    save(fig, "09_pass_gather", structural=[str(c) for c in range(64)])   # channel and row indices



# ================================================================== 10 memories and address map
def fig10():
    W, H = 13.0, 8.85
    fig, ax = canvas(W, H)
    title(ax, W, H, "Mapping the data into memory: the address window and every buffer",
          "How each data structure is laid out in the endpoint's memories (rtl/cim_endpoint.sv, cim_engine.sv, cim_seq.sv; "
          "docs/INTEGRATION.md §1, ENGINE_SPEC.md, SEQUENCER.md)")
    # (a) address map
    ax.text(0.3, 7.95, f"a  CPU view: {v('cim_window_kib')} KiB window at {v('cim_base')}", fontsize=8.5, weight="bold",
            va="top")
    regs = [
        (v("off_regs"), "registers", "CTRL, STATUS, IRQ_EN, FE_*, CYCLES,\nSEQ_*, AUD_* ; RES_LO/HI[16]", "cpu"),
        (v("off_x"), "X[64]", "inputs of a CPU pass (24-bit)", "cim"),
        (v("off_samples"), f"SAMPLES[{v('ring')}]", "audio ring, int16", "audio"),
        (v("off_lraw"), f"LRAW[{v('nmel')}]", "lraw of the last frame (Q16)", "fe"),
        (v("off_feat"), "FEAT", f"int8 features, a ring of {v('nfr')} rows", "wp"),
        (v("off_logits"), "LOGITS[12]", "int8 logits of the last run", "seq"),
        (v("off_params"), "PARAMS", f"{v('params')} entries: bias, multiplier, shift", "seq"),
        (v("off_act"), "ACT", "activations (debug read-back)", "seq"),
        (v("off_weights"), "WEIGHTS", f"{v('weights_kib')} KiB: tile off[16:10],\nrow off[9:4], word off[3:2]", "cim"),
    ]
    y = 7.55
    for off, nm, d, k in regs:
        hh = 0.62 if k == "cim" and nm == "WEIGHTS" else 0.5
        box(ax, 1.3, y - hh, 2.55, hh - 0.05, None, None, kind=k, alpha=0.14, lw=0.8, r=0.03)
        ax.text(1.38, y - 0.08, nm, fontsize=6.8, weight="bold", va="top")
        ax.text(1.38, y - 0.25, d, fontsize=5.9, va="top", color=INK2, linespacing=1.15)
        ax.text(1.22, y - 0.03, off, fontsize=6.2, ha="right", va="top", family="DejaVu Sans Mono")
        y -= hh
    ax.text(0.3, y - 0.12, "offsets in the window; sizes not to scale", fontsize=6.0, color=MUTED, va="top")
    # (b) weight storage
    bx0 = 4.45
    ax.text(bx0, 7.95, "b  weights in the engine", fontsize=8.5, weight="bold", va="top")
    tx, ty, cw_, ch_ = bx0 + 0.15, 7.45, 0.07, 0.034
    lane_c = [tint(C["cim"], 0.12 + 0.07 * l) for l in range(8)]
    for r in range(64):
        for c in range(16):
            ax.add_patch(Rectangle((tx + c * cw_ + (c // 4) * 0.03, ty - (r + 1) * ch_), cw_, ch_, fc=lane_c[r % 8],
                                   ec="white", lw=0.15))
    ax.text(tx + 0.6, ty + 0.05, "one tile: 64 rows × 16 columns", fontsize=6.0, ha="center", va="bottom")
    ax.text(tx + 1.32, ty - 0.2, f"row r → lane r mod {v('bank_lanes')}\n(shade); columns\n4q … 4q + 3 → bank q\n"
            f"(gaps), q = 0..3", fontsize=6.0, va="top")
    ax.text(tx + 1.32, ty - 1.15, f"{v('bram_banks')} banks = {v('bank_lanes')} lanes\n× {v('bank_cols')} column banks, each\n"
            f"{v('bram_words')} words × 32 bits\n(4 weights per word)", fontsize=6.0, va="top")
    ax.text(tx + 1.32, ty - 1.95, "address = {tile t,\nrow group r div 8}", fontsize=6.0, va="top",
            family="DejaVu Sans Mono")
    ax.text(bx0 + 0.15, 4.95, f"One read of all {v('bram_banks')} banks gives 8 rows × 16 columns = {v('dsp')}\n"
            f"weights for the {v('dsp')} DSPs; 8 reads (row groups) make a 64-row pass.", fontsize=6.0, va="top",
            color=INK2)
    # (c) X banks
    cx0 = 8.75
    ax.text(cx0, 7.95, "c  pass inputs: two X banks", fontsize=8.5, weight="bold", va="top")
    for k in range(2):
        xx = cx0 + 0.2 + k * 0.95
        for r in range(64):
            ax.add_patch(Rectangle((xx, 7.4 - (r + 1) * 0.034), 0.28, 0.034, fc=lane_c[r % 8] if k == 0 else
                                   tint(C["seq"], 0.12 + 0.05 * (r % 8)), ec="white", lw=0.15))
        ax.text(xx + 0.14, 7.45, f"bank {k}", fontsize=6.2, ha="center", va="bottom", weight="bold")
    ax.text(cx0 + 0.2 + 0.14, 5.12, "a pass\nreads it", fontsize=5.8, ha="center", va="top", color=C["cim"])
    ax.text(cx0 + 1.15 + 0.14, 5.12, "the gather\nwrites it", fontsize=5.8, ha="center", va="top", color=C["seq"])
    ax.text(cx0 + 1.95, 7.4, f"row r of bank k = entry\n{{k, r[5:3]}} of lane r[2:0]:\none 16-entry LUT-RAM per lane\n\n"
            f"A pass reads row group g\nat edge {v('rg_read')}; the\nsequencer's wide port writes\nup to 8 rows per cycle into\n"
            f"the other bank. A bank is\nreleased {v('bank_release')} cycles after its\nlast pass starts.",
            fontsize=6.0, va="top")
    # (d) ACT
    ax.text(bx0, 4.45, f"d  ACT: two {v('map_h')}×{v('map_w')}×{v('map_c')} int8 maps (ping-pong)", fontsize=8.5,
            weight="bold", va="top")
    ax0, ay0 = bx0 + 0.55, 3.95
    for p_ in range(13):
        for wd in range(10):
            for ln in range(7):
                c = 7 * wd + ln
                fc = tint(C["seq"], 0.16 + 0.14 * (wd % 2)) if c < 64 else "white"
                ax.add_patch(Rectangle((ax0 + wd * 0.27 + ln * 0.037, ay0 - (p_ + 1) * 0.12), 0.037, 0.12, fc=fc,
                                       ec="white", lw=0.2))
        lab = str(p_) if p_ < 12 else "…"
        ax.text(ax0 - 0.05, ay0 - (p_ + 0.5) * 0.12, lab if p_ < 12 else "⋮", fontsize=5.2, ha="right", va="center",
                color=MUTED)
    for wd in range(10):
        ax.text(ax0 + wd * 0.27 + 0.13, ay0 + 0.04, f"w{wd}", fontsize=5.4, ha="center", va="bottom", color=INK2)
    ax.text(ax0 - 0.3, ay0 - 0.8, "position\np = 5y + x", fontsize=5.8, ha="right", va="center", rotation=0)
    ax.text(bx0 + 0.15, 2.25, f"word address {{buffer, p, c div 7}}: 1 + 7 + 4 bits; lane = c mod 7\n"
            f"(7 byte lanes, so one word = 7 channels of one position;\nw9 holds only channel {v('dw_last_ch')}). "
            f"2 × {v('act_bytes')} B in BRAM. Layer L reads\none map and writes the other.", fontsize=6.0, va="top")
    ax.text(bx0 + 0.15, 1.3, "A depthwise chunk is one word (7 channels of one tap);\na pointwise vector is the 10 "
            "words of one position.", fontsize=6.0, va="top", color=INK2)
    # (e) the other buffers
    ax.text(cx0, 4.45, "e  the other buffers", fontsize=8.5, weight="bold", va="top")
    other = [
        ("audio", f"audio ring: {v('ring')} × int16", f"frame h−1 starts at ring index 320·(h−1) mod {v('ring')};\n"
         f"{v('win')} samples, a new hop every {v('hop')}"),
        ("fe", f"lraw ring: {v('nfr')} × {v('nmel')} × 32 bit", f"frame m in row m mod {v('nfr')}; {v('lraw_ring_bram')} "
         "BRAM tiles"),
        ("wp", f"hop-max ring: {v('block_ring')} × 16 bit", "the maximum sample of each hop;\nthe window maximum is a "
         f"{v('block_ring')}-cycle scan"),
        ("wp", f"FEAT ring: {v('nfr')} rows × {v('feat_ring_bytes')} B", "4 byte lanes, 3 words per row (10 bytes used);\n"
         "frame 0 at row frow, so a hop rewrites one row"),
        ("seq", f"PARAMS: {v('params')} entries", f"entry 64·L + c: bias ({v('prm_bias')} b), multiplier\n"
         f"({v('prm_qm')} b), e = −shift (4 b); even/odd banks in S"),
        ("seq", "POOL 64 × 16 bit, LOGITS 12 × int8", "channel sums during L8; logits and the\nrunning argmax during L9"),
    ]
    for i, (k, nm, d) in enumerate(other):
        yy = 3.95 - i * 0.6
        ax.add_patch(Rectangle((cx0, yy - 0.42), 0.12, 0.42, fc=tint(C[k], 0.5), ec=C[k], lw=0.7))
        ax.text(cx0 + 0.2, yy, nm, fontsize=6.6, weight="bold", va="top")
        ax.text(cx0 + 0.2, yy - 0.16, d, fontsize=5.9, va="top", color=INK2, linespacing=1.15)
    save(fig, "10_memory_layouts", structural=[str(i) for i in range(13)])


# ================================================================== 11 inside the engine and the sequencer
def fig11():
    W, H = 13.0, 8.45
    fig, ax = canvas(W, H)
    title(ax, W, H, "How a pass is computed, and how the sequencer keeps the CIM busy",
          "The digital bit-serial macro that HopCIM models, its cycle-exact FPGA emulation, and the layer sequencer's "
          "four concurrent stages")
    # (a) the modelled macro
    ax.text(0.3, 7.78, "a  the modelled bit-serial macro (one tile)", fontsize=8.5, weight="bold", va="top")
    gx, gy, cw_, ch_ = 1.55, 7.2, 0.14, 0.048
    for r in range(64):
        for c in range(16):
            ax.add_patch(Rectangle((gx + c * cw_, gy - (r + 1) * ch_), cw_, ch_, fc=tint(C["cim"], 0.18 + 0.1 * ((r + c) % 2)),
                                   ec="white", lw=0.15))
    ax.text(gx + 8 * cw_, gy + 0.05, f"{v('rows')} × {v('cols')} int8 weights W[r][n] (SRAM)", fontsize=6.2, ha="center",
            va="bottom")
    for j in range(5):
        xx = 0.45 + j * 0.2
        for r in range(64):
            bit = ((r * 7 + j * 3) % 5) < 2
            ax.add_patch(Rectangle((xx, gy - (r + 1) * ch_), 0.13, ch_, fc=INK if bit else "white", ec=RULE, lw=0.1))
    ax.text(0.85, gy + 0.05, "x[r], bit j", fontsize=6.0, ha="center", va="bottom")
    arrow(ax, (1.42, gy - 1.6), (1.53, gy - 1.6), lw=0.9)
    ax.text(0.9, gy - 3.32, "cycle j applies bit-plane j\nof all 64 inputs (b cycles)", fontsize=5.8, ha="center", va="top")
    for c in range(16):
        ax.add_patch(Rectangle((gx + c * cw_, gy - 64 * ch_ - 0.28), cw_ * 0.9, 0.22, fc=tint(C["cim"], 0.5), ec=C["cim"],
                               lw=0.4))
    ax.text(gx + 16 * cw_ + 0.08, gy - 64 * ch_ - 0.17, "16 column adders, shift-and-add\nacross bits → y[n] (48-bit)",
            fontsize=5.8, va="center")
    ax.text(gx + 16 * cw_ + 0.12, gy - 0.25, f"y[n] = Σ_r W[r][n] · x[r]\n\nx: b-bit two's complement,\n1 ≤ b ≤ {v('xb_max')}\n\n"
            f"issue interval\nD = max({v('d_min')}, b) cycles\nresult at t0 + D + {v('d_lat')}\n\naccumulate: add onto\n"
            "the last result\n(MEL01 + MEL11)", fontsize=6.0, va="top")
    # (b) FPGA emulation
    bx = 6.2
    ax.text(bx, 7.78, "b  the FPGA emulation (cim_engine.sv), cycle-exact at the SoC", fontsize=8.5, weight="bold",
            va="top")
    box(ax, bx + 0.1, 6.4, 1.35, 0.95, "weights", f"{v('bram_banks')} BRAM banks\n{v('bank_lanes')} lanes × "
        f"{v('bank_cols')} banks", kind="cim", tfs=7, fs=6.0, title_top=False)
    box(ax, bx + 0.1, 5.3, 1.35, 0.95, "X bank", f"8 rows per cycle\n(row group g)", kind="seq", tfs=7, fs=6.0,
        title_top=False)
    box(ax, bx + 1.85, 5.3, 1.7, 2.05, f"{v('dsp')} DSPs", "8 rows × 16 columns\nW · x products\nper cycle", kind="cim",
        tfs=7.5, fs=6.0, title_top=False, alpha=0.22)
    box(ax, bx + 3.95, 5.3, 1.35, 2.05, "16 adder trees", "8 products → 1\nper column,\nthen accumulate\nover 8 row groups",
        kind="cim", tfs=7, fs=6.0, title_top=False)
    box(ax, bx + 5.7, 5.75, 0.85, 1.15, "res[16]", f"{v('accw')}-bit\nresults", kind="cim", tfs=7, fs=6.0, title_top=False)
    arrow(ax, (bx + 1.45, 6.87), (bx + 1.85, 6.87), lw=1.0)
    arrow(ax, (bx + 1.45, 5.77), (bx + 1.85, 5.77), lw=1.0)
    arrow(ax, (bx + 3.55, 6.32), (bx + 3.95, 6.32), lw=1.0)
    arrow(ax, (bx + 5.3, 6.32), (bx + 5.7, 6.32), lw=1.0)
    # timing
    tg = axin(fig, W, H, bx + 0.2, 4.05, 6.4, 0.95)
    clean(tg, ("bottom",))
    D, b = 9, 9
    for k_, t0 in enumerate([0, D, 2 * D]):
        for g in range(8):
            tg.add_patch(Rectangle((t0 + 2 + g, 1.15 - 0.35 * k_), 1, 0.28, fc=tint(C["cim"], 0.4), ec="white", lw=0.4))
        tg.add_patch(Rectangle((t0 + D + 5, 1.15 - 0.35 * k_), 1, 0.28, fc=C["cim"], ec="white", lw=0.4))
        tg.plot([t0, t0], [1.15 - 0.35 * k_, 1.43 - 0.35 * k_], color=INK, lw=1.2)
        tg.text(-0.6, 1.29 - 0.35 * k_, f"pass {k_ + 1}", ha="right", va="center", fontsize=5.8)
    tg.set_xlim(-0.2, 36)
    tg.set_ylim(0.3, 1.5)
    tg.set_yticks([])
    tg.set_xticks([0, 9, 18, 27])
    tg.set_xticklabels(["t0", "t0 + D", "t0 + 2D", "t0 + 3D"], fontsize=5.8)
    tg.tick_params(length=2, pad=1)
    ax.text(bx + 0.2, 3.82, f"b = {v('xb_net')} (every network pass): a new pass every D = 9 cycles; row group g is read "
            f"at {v('rg_read')} (light), the\nresult is ready at t0 + D + {v('d_lat')} (dark). The FPGA computes a pass in 8 "
            "cycles and holds the result to the macro's timing.", fontsize=5.9, va="top", color=INK2)
    # (c) sequencer pipeline
    ax.text(0.3, 3.15, "c  the layer sequencer (cim_seq.sv): four stages that run concurrently", fontsize=8.5,
            weight="bold", va="top")
    st = [
        ("Gather", "seq", "one chunk per cycle: up to 8\nrows into the idle X bank;\nx = v − zp, padding taps 0"),
        ("Issue", "cim", f"a pass when its vector is\ncomplete; S paces passes by\n{v('pace_s')}"),
        ("Requantise", "seq", f"tag FIFO ({v('tag_fifo')} entries); 2 lanes\n(even, odd channel), {v('rq_stages')}-stage\n"
         f"pipeline, {v('rq_mul')} multiply;\nS: sign gate (acc + bias ≤ 0 → −128)"),
        ("Write back", "seq", "ACT (the other map), POOL\nsums during L8, LOGITS and\nthe argmax during L9"),
    ]
    xs = [0.45, 3.6, 6.75, 9.9]
    for i, (nm, k, d) in enumerate(st):
        box(ax, xs[i], 1.15, 2.75, 1.25, nm, d, kind=k, tfs=8, fs=6.3, alpha=0.14, title_top=False)
        if i:
            arrow(ax, (xs[i - 1] + 2.75, 1.775), (xs[i], 1.775), lw=1.2)
    ax.text(xs[0] + 2.85, 2.45, "two X banks: the gather fills\none while passes read the other", fontsize=5.9,
            color=INK2, va="bottom", ha="center")
    ax.text(0.45, 0.95, f"Inputs: FEAT (conv1) or ACT, PARAMS (bias, multiplier, shift), zero points. Layers are separated by "
            f"a barrier (a layer starts when the last result of the previous one is written). With b = {v('xb_net')} the "
            f"engine is busy\n{v('eng_busy_net')} of the {v('cyc_net_s')} cycles of an inference in S ({v('eng_busy_pct')} %): "
            "the sequencer keeps the CIM busy almost all of the time.", fontsize=6.3, va="top", color=INK2,
            linespacing=1.3)
    save(fig, "11_engine_and_sequencer", structural=[])


# ================================================================== 12 what a hop is
def panel_head(ax, x, y, k, text):
    ax.add_patch(plt.Circle((x + 0.11, y - 0.085), 0.105, fc=INK, ec="none", zorder=6))
    ax.text(x + 0.11, y - 0.085, str(k), ha="center", va="center", fontsize=7.0, color="white", weight="bold", zorder=7)
    ax.text(x + 0.3, y, text, fontsize=9.5, weight="bold", va="top", color=INK)


def fig12():
    W, H = 13.0, 11.3
    fig, ax = canvas(W, H)
    S = E["stream"]
    HOP = n("hop")
    title(ax, W, H, "What a hop is: the 20 ms step that all of HopCIM runs on",
          f"A hop is {v('hop')} new audio samples: {v('hop_ms')} ms at {v('fs_khz')} kHz. When a hop's last sample arrives, the "
          f"hardware does one round of work: one new {v('win_ms')} ms frame,\nthe 1 s window moved on by one hop, and, from hop "
          f"{v('first_dec')} on, one keyword decision. That work must finish before the next hop ends.\nReal data: the "
          f"{v('st_s')} s speech stream of the RTL testbench tb_cim_stream, run through HopCIM's golden models.")

    # ---- 1. hops and frames, on real audio
    panel_head(ax, 0.25, 10.12, 1, "Hops and frames")
    ax.text(0.55, 9.88, f"hop h = samples {v('hop_def')};   frame h−1 = samples {v('frame_def')}   (cim_audio.sv)",
            fontsize=6.6, va="top", color=INK2, family="DejaVu Sans Mono")
    h = n("st_h")
    seg = A["st_x"][HOP * (h - 3): HOP * (h + 1)]
    U0, U1, X0, XW = -0.08, 4.85, 1.85, 6.35

    def X(u):
        return X0 + (u - U0) / (U1 - U0) * XW
    wa = axin(fig, W, H, X0, 8.45, XW, 1.0)
    wa.axis("off")
    wa.set_xlim(U0, U1)
    ym = float(np.abs(seg).max()) * 1.05
    wa.set_ylim(-ym, ym * 1.5)
    for i in range(4):
        wa.add_patch(Rectangle((i, -ym), 1, 2.5 * ym, fc=tint(C["audio"], 0.17 if i % 2 == 0 else 0.08), ec="none",
                               zorder=0))
        wa.text(i + 0.5, ym * 1.44, "hop h" if i == 3 else f"hop h−{3 - i}", ha="center", va="top", fontsize=7.2,
                weight="bold", color=INK)
    wa.text(0.5, ym * 1.12, f"{v('hop')} samples = {v('hop_ms')} ms", ha="center", va="top", fontsize=6.2, color=INK2)
    wa.add_patch(Rectangle((4, -ym), U1 - 4, 2.5 * ym, fc="white", ec=MUTED, lw=0.6, ls=(0, (3, 2)), zorder=0))
    wa.text(4 + (U1 - 4) / 2, ym * 1.44, "hop h+1", ha="center", va="top", fontsize=7.2, color=MUTED, weight="bold")
    wa.text(4 + (U1 - 4) / 2, 0, "still\narriving", ha="center", va="center", fontsize=6.4, color=MUTED)
    for i in range(5):
        wa.axvline(i, color=C["audio"], lw=0.6, alpha=0.7, zorder=1)
    wa.plot(np.arange(len(seg)) / HOP, seg, color=C["audio"], lw=0.45, zorder=2)
    fa = axin(fig, W, H, X0, 7.3, XW, 1.1)
    fa.axis("off")
    fa.set_xlim(U0, U1)
    fa.set_ylim(-0.5, 4.5)
    for j, mo in enumerate(range(-4, 1)):
        y, st = 4 - j, mo + 3
        name = "frame h" if mo == 0 else f"frame h−{-mo}"
        if mo == -1:
            fc, ec, ls, lw = tint(C["fe"], 0.45), C["fe"], "-", 1.2
        elif mo == 0:
            fc, ec, ls, lw = "white", MUTED, (0, (3, 2)), 0.8
        else:
            fc, ec, ls, lw = "#eeede9", MUTED, "-", 0.6
        fa.add_patch(Rectangle((st, y - 0.36), 1.5, 0.72, fc=fc, ec=ec, ls=ls, lw=lw))
        lo, hi = max(st, U0), min(st + 1.5, U1)
        lab = {-1: "frame h−1 → cim_fe", 0: "frame h: ends in hop h+1"}.get(mo, name)
        fa.text((lo + hi) / 2, y, lab, ha="center", va="center", fontsize=6.4, color=INK,
                weight="bold" if mo == -1 else None)
    fa.add_patch(Rectangle((2, 2 - 0.36), 0.5, 0.72, fc="none", ec=C["fe"], lw=0.6, hatch="////"))
    fa.text(2.56, 2, f"← its last {v('overlap')} samples ({v('overlap_ms')} ms)\n   are also frame h−1's first",
            va="center", fontsize=6.2, color=INK2, linespacing=1.15)
    ax.plot([X(4), X(4)], [7.3, 9.5], color=INK, lw=0.9, ls=(0, (3, 2)), zorder=8)
    ax.text(X(4) + 0.06, 9.62, f"end of hop h: sample {v('hop_def').split('.. ')[1]} is written; the hardware starts this "
            "hop's work on frame h−1, the newest complete frame", ha="right", va="center", fontsize=6.6, color=INK,
            weight="bold")
    xr = X(4 - n("ring_hops"))
    ax.plot([xr, X(4)], [7.2, 7.2], color=C["audio"], lw=1.2, solid_capstyle="butt")
    for xx in (xr, X(4)):
        ax.plot([xx, xx], [7.14, 7.26], color=C["audio"], lw=1.2)
    ax.text((xr + X(4)) / 2, 7.08, f"audio ring: the last {v('ring_disp')} samples ({v('ring_hops')} hops); frame h−1 starts "
            f"{v('fe_back')} samples before the hop's end", ha="center", va="top", fontsize=6.3, color=INK2)
    ax.text(0.25, 8.95, f"audio\n{v('fs_khz')} kHz, int16", fontsize=7.0, va="center", color=INK, linespacing=1.3)
    ax.text(0.25, 7.85, f"frames\n{v('win')} samples\n({v('win_ms')} ms), one\nstarts every hop", fontsize=7.0, va="center",
            color=INK, linespacing=1.3)

    # ---- 2. what one hop computes
    bx0, bw = 8.75, 3.15
    panel_head(ax, 8.6, 10.12, 2, "What one hop computes")
    ax.text(8.9, 9.88, "bar: the share of the 1 s window that is new or recomputed", fontsize=6.6, va="top", color=INK2)
    rows2 = [
        ("audio", f"audio path: {v('hop')} new samples", f"of the {v('ns_disp')} samples in the window", n("hop") / n("ns"), None,
         f"{v('new_pct')} %"),
        ("fe", f"cim_fe: 1 new frame, {v('p_fe_frame')} CIM passes", f"of the {v('nfr')} frames in the window",
         1 / n("nfr"), None, f"1 of {v('nfr')}"),
        ("wp", f"window path: 1 new feature row, {v('p_dct')} CIM passes",
         f"all {v('nfr')} rows ({v('p_wp_all')} passes) if the window maximum changed", 1 / n("nfr"), 1.0,
         f"1 or {v('nfr')} of {v('nfr')}"),
        ("seq", f"network: every layer, {v('p_net')} CIM passes", "for each decision: every hop, or every k hops", 1.0,
         None, "all"),
    ]
    for i, (k, t1, t2, frac, ghost, val) in enumerate(rows2):
        y = 9.55 - i * 0.56
        ax.text(bx0, y, t1, fontsize=7.0, weight="bold", va="top", color=INK)
        ax.text(bx0, y - 0.16, t2, fontsize=6.4, va="top", color=INK2)
        yb = y - 0.43
        ax.add_patch(Rectangle((bx0, yb), bw, 0.11, fc="#f2f1ee", ec=RULE, lw=0.4))
        if ghost:
            ax.add_patch(Rectangle((bx0, yb), bw * ghost, 0.11, fc="none", ec=C[k], lw=0.6, hatch="////"))
        ax.add_patch(Rectangle((bx0, yb), max(bw * frac, 0.035), 0.11, fc=C[k], ec=C[k], lw=0.6))
        ax.text(bx0 + bw + 0.08, yb + 0.055, val, fontsize=6.6, va="center", color=INK)
    ax.text(bx0, 7.32, f"Per hop the CIM runs {v('p_fe_frame')} + {v('p_dct')} + {v('p_net')} = {v('p_hop_typ')} passes "
            f"({v('p_hop_all')} when all rows\nare redone). Deadline: the next hop ends {v('hop_cycles')} cycles later at "
            f"{v('clk_mhz')} MHz;\nthe worst hop takes {v('worst_hop')}. The CPU sleeps, and wakes once per decision\nfor "
            f"{v('cpu_active')} cycles. Figure 02 shows one hop in detail.", fontsize=6.3, va="top", color=INK2,
            linespacing=1.3)

    # ---- 3. the window slides by one hop
    panel_head(ax, 0.25, 6.72, 3, "Each hop moves the 1 s window on by one hop")
    cw, x0 = 0.2, 2.3
    ax.plot([x0, x0 + 50 * cw], [6.4, 6.4], color=INK, lw=0.8)
    for xx in (x0, x0 + 50 * cw):
        ax.plot([xx, xx], [6.34, 6.4], color=INK, lw=0.8)
    ax.text(x0 + 25 * cw, 6.44, f"the window of the decision at hop h: the last {v('ns_disp')} samples = {v('win_blocks')} "
            f"hops (h−49 … h), whose {v('nfr')} frames are h−49 … h−1", ha="center", va="bottom", fontsize=6.7, color=INK)
    for i, lab in [(0, "h−49"), (48, "h−1"), (49, "h"), (50, "h+1")]:
        ax.text(x0 + (i + 0.5) * cw, 6.2, lab, ha="center", va="bottom", fontsize=5.6, color=INK2)
    ax.text(x0 + 25 * cw, 6.2, "…", ha="center", va="bottom", fontsize=7, color=INK2)
    ax.text(x0 - 0.08, 6.2, "hop", ha="right", va="bottom", fontsize=6.2, color=INK2)

    def slide_row(yb, s):
        for i in range(51):
            xx = x0 + i * cw
            if s <= i <= s + 49:
                new = s == 1 and i == 50
                ax.add_patch(Rectangle((xx, yb), cw, 0.2, fc=tint(C["audio"], 0.75 if new else 0.22), ec=C["audio"],
                                       lw=1.1 if new else 0.4, zorder=3 if new else 2))
            elif i < s:
                ax.add_patch(Rectangle((xx, yb), cw, 0.2, fc="white", ec=MUTED, lw=0.5, hatch="////", zorder=2))
            else:
                ax.add_patch(Rectangle((xx, yb), cw, 0.2, fc="white", ec=MUTED, lw=0.5, ls=(0, (2, 1.5)), zorder=2))
        ax.add_patch(Rectangle((x0 + (s + 49.5) * cw, yb), cw / 2, 0.2, fc="none", ec=C["audio"], lw=0.5, hatch="xxxx",
                               zorder=3))
        for i in range(s - 1 if s else 0, 50):
            fy = yb - 0.12 - (0.12 if i % 2 else 0)
            fx = x0 + i * cw
            if i < s:
                ax.add_patch(Rectangle((fx, fy), 1.5 * cw, 0.08, fc="white", ec=MUTED, lw=0.5, ls=(0, (2, 1.5)), zorder=2))
            elif i == s + 48:
                ax.add_patch(Rectangle((fx, fy), 1.5 * cw, 0.08, fc=C["fe"], ec=C["fe"], lw=0.8, zorder=3))
            elif i <= s + 48:
                ax.add_patch(Rectangle((fx, fy), 1.5 * cw, 0.08, fc=tint(C["fe"], 0.35), ec=C["fe"], lw=0.4, zorder=2))
    slide_row(5.95, 0)
    slide_row(5.25, 1)
    for yb, a, b, c in [(5.95, "decision at hop h", "hops h−49 … h", "frames h−49 … h−1"),
                        (5.25, "decision at hop h+1", "hops h−48 … h+1", "frames h−48 … h")]:
        ax.text(0.25, yb + 0.2, a, fontsize=7.2, weight="bold", va="top", color=INK)
        ax.text(0.25, yb + 0.02, f"{b}\n{c}", fontsize=6.3, va="top", color=INK2, linespacing=1.25)
    ax.text(x0 + 50 * cw, 5.58, f"hatched: the last {v('win_tail')} samples of the newest hop count for the window maximum "
            "but are in no frame yet", ha="right", va="center", fontsize=6.2, color=INK2)
    ax.text(x0, 4.86, "← hop h−49 and frame h−49 leave the window", ha="left", va="center", fontsize=6.5, color=INK)
    ax.text(x0 + 51 * cw, 4.86, "hop h+1 and frame h (dark) enter it →", ha="right", va="center", fontsize=6.5, color=INK)
    ax.text(x0 + 25 * cw, 4.86, f"the other {v('reused_frames')} frames' lraw is reused as it is; only their "
            "normalisation by the window maximum can change", ha="center", va="center", fontsize=6.5, color=INK2)

    # ---- 4. hops in a real stream
    panel_head(ax, 0.25, 4.5, 4, f"Hops in a real stream: {v('st_s')} s of audio, {v('st_hops')} hops, {v('st_dec')} decisions")
    ax.text(0.55, 4.26, "GSC test clips “go”, silence and “on”, back to back: the stream of tb_cim_stream. The RTL matched "
            "every hop and every decision of it bit for bit.", fontsize=6.6, va="top", color=INK2)
    NH = n("st_hops")
    SX0, SW = 2.0, 10.55

    def strip(y, hh, sep=True):
        a = axin(fig, W, H, SX0, y, SW, hh)
        a.set_xlim(0, NH)
        a.set_yticks([])
        a.set_xticks([])
        for sp in a.spines.values():
            sp.set_color(RULE)
        for b in ((50, 100) if sep else ()):
            a.axvline(b, color=INK2, lw=0.6, ls=(0, (2, 2)), zorder=5)
        return a
    xs = A["st_x"]
    a1 = strip(3.4, 0.5)
    a1.plot(np.arange(len(xs)) / HOP, xs, color=C["audio"], lw=0.3)
    m = float(np.abs(xs).max())
    a1.set_ylim(-m * 1.05, m * 1.05)
    for i, lab in enumerate(S["clip_labels"]):
        t = lab.strip("_") if lab.startswith("_") else f"“{lab}”"
        a1.text(50 * i + 1.0, m * 0.95, t, ha="left", va="top", fontsize=6.8, weight="bold", color=INK)
    a2 = strip(2.5, 0.82)
    L = A["st_lraw"].T / 65536.0
    lo, hi = np.percentile(L, [1, 99])
    a2.imshow(L, cmap=SEQ_AQUA, vmin=lo, vmax=hi, aspect="auto", interpolation="nearest", origin="lower",
              extent=(1, NH, 0, n("nmel")))
    a2.set_xlim(0, NH)
    a2.set_ylim(0, n("nmel"))
    a3 = strip(2.2, 0.2)
    for hh_, f in enumerate(A["st_all"]):
        a3.add_patch(Rectangle((hh_, 0), 1, 1, fc=C["wp"] if f else tint(C["wp"], 0.25), ec="white", lw=0.3))
    a3.set_ylim(0, 1)
    a4 = strip(1.74, 0.34, sep=False)
    a4.set_ylim(0, 1)
    a4.add_patch(Rectangle((0, 0), n("first_dec"), 1, fc="white", ec=MUTED, lw=0.5, hatch="////"))
    a4.text(n("first_dec") - 1, 0.5, f"window still filling: no decision before hop {v('first_dec')} →", ha="right",
            va="center", fontsize=6.4, color=INK, bbox=dict(fc="white", ec="none", pad=1.2))
    for i, (r0, r1, lab) in enumerate(S["class_runs"]):
        a4.add_patch(Rectangle((r0, 0), r1 - r0 + 1, 1, fc=tint(C["seq"], 0.4 if i % 2 else 0.18), ec=C["seq"], lw=0.6))
        name = lab.strip("_")
        if r1 - r0 + 1 >= 6:
            a4.text((r0 + r1 + 1) / 2, 0.5, name, ha="center", va="center", fontsize=6.6, color=INK)
        else:
            a4.text(r1 + 1.6, 0.5, name, ha="left", va="center", fontsize=6.6, color=INK, clip_on=False)
    for hk in S["window_equals_clip"]:
        a4.plot([int(hk) + 0.5], [1.18], marker="v", ms=4, color=INK, clip_on=False)
    a4.set_xticks([0.5, n("first_dec") + 0.5, 99.5, 149.5])
    a4.set_xticklabels(["0", v("first_dec"), "99", "149"])
    a4.tick_params(length=2, pad=1.5)
    ax.text(SX0 - 0.25, 1.63, "hop", ha="right", va="center", fontsize=6.4, color=INK2)
    for t in range(4):
        ax.text(SX0 + 50 * t / NH * SW, 1.4, f"{t} s", ha="center", va="center", fontsize=6.4, color=INK2)
    ax.text(SX0 - 0.25, 1.4, "time", ha="right", va="center", fontsize=6.4, color=INK2)
    for y, t in [(3.65, f"audio, {v('fs_khz')} kHz"), (2.91, "lraw of the frame\nfinished at each hop\n(cim_fe, 1 per hop)"),
                 (2.3, "window path"), (1.91, "decision\n(network)")]:
        ax.text(0.25, y, t, fontsize=6.8, va="center", color=INK, linespacing=1.25)
    yl = 1.08
    ax.add_patch(Rectangle((SX0, yl - 0.05), 0.2, 0.1, fc=C["wp"], ec="white"))
    ax.text(SX0 + 0.28, yl, f"all {v('nfr')} rows recomputed (the window maximum changed): {v('st_all')} of {v('st_hops')} "
            f"hops, {v('st_chg')} of the {v('st_dec')} decisions", va="center", fontsize=6.5)
    ax.add_patch(Rectangle((SX0 + 7.05, yl - 0.05), 0.2, 0.1, fc=tint(C["wp"], 0.25), ec="white"))
    ax.text(SX0 + 7.33, yl, "only the new row", va="center", fontsize=6.5)
    ax.text(SX0 + 8.55, yl, "▼ window = exactly one clip", va="center", fontsize=6.5)
    ax.text(SX0, 0.86, f"Each decision is the network's top class for the last 1 s. In between the clips a window holds "
            f"parts of two of them and can get another class (here “off” while “on” comes in). A decision is not\nyet a "
            f"detection: the live firmware reports a keyword only when it is the top class for {v('det_run')} decisions in "
            f"a row ({v('det_ms')} ms). One decision per hop is {v('dec_per_s')} per second; the network can also run only "
            f"every k hops (k ≤ {v('k_max')}).", fontsize=6.5, va="top", color=INK2, linespacing=1.3)
    save(fig, "12_what_is_a_hop", structural=[99, 149])


# ================================================================== 13 module layout and the system paths
import structure  # noqa: E402

# the paths of figure 13: colour, line style, width (identity is also carried by the circled number and the text)
PATHS = {
    "instr": ("#0b0b0b", "-", 1.5), "data": ("#2d5d9f", "-", 1.5), "debug": ("#7a4fb3", (0, (1.2, 1.6)), 1.4),
    "irq": ("#c2410c", (0, (4, 2.2)), 1.3), "audio": (C["audio"], "-", 1.4), "out": ("#8a8984", "-", 1.1),
}
PATH_NO = {"instr": 1, "data": 2, "debug": 3, "irq": 4, "audio": 5, "out": 6}


def chip(ax, x, y, w, h, name, sub=None, kind="cpu", fs=6.2, alpha=0.16, lw=0.7, z=4, mono=True):
    """A module instance: its RTL instance name (monospace) and an optional second line."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.03", fc=tint(C[kind], alpha),
                                ec=C[kind], lw=lw, zorder=z))
    fam = "DejaVu Sans Mono" if mono else "DejaVu Sans"
    if sub:
        ax.text(x + w / 2, y + h / 2 + 0.07, name, ha="center", va="center", fontsize=fs, family=fam, zorder=z + 1)
        ax.text(x + w / 2, y + h / 2 - 0.1, sub, ha="center", va="center", fontsize=fs - 0.6, color=INK2, zorder=z + 1)
    else:
        ax.text(x + w / 2, y + h / 2, name, ha="center", va="center", fontsize=fs, family=fam, zorder=z + 1)


def frame(ax, x, y, w, h, label, sub=None, kind="cpu", alpha=0.05, lw=1.0, fs=7.4, ls="-", fill=None, mono=True):
    """A hierarchy level: an outlined box with its instance name at the top left."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.06", fc=fill or tint(C[kind], alpha),
                                ec=C[kind], lw=lw, ls=ls, zorder=1))
    ax.text(x + 0.1, y + h - 0.07, label, ha="left", va="top", fontsize=fs, weight="bold",
            family="DejaVu Sans Mono" if mono else "DejaVu Sans", color=INK, zorder=3)
    if sub:
        ax.text(x + 0.1, y + h - 0.07 - fs / 72 * 1.5, sub, ha="left", va="top", fontsize=6.2, color=INK2, zorder=3)


def ppath(ax, pts, kind, z=6, head=True, both=False):
    col, ls, lw = PATHS[kind]
    xs, ys = zip(*pts)
    ax.plot(xs if not head else xs[:-1], ys if not head else ys[:-1], color=col, lw=lw, ls=ls, zorder=z,
            solid_capstyle="butt", dash_capstyle="butt")
    if head:
        ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="<|-|>" if both else "-|>", mutation_scale=8, lw=lw,
                                     color=col, linestyle=ls, shrinkA=0, shrinkB=0, zorder=z))


def pno(ax, x, y, kind, r=0.095, z=8):
    """The circled number of a path."""
    col = PATHS[kind][0]
    ax.add_patch(matplotlib.patches.Circle((x, y), r, fc=col, ec="white", lw=0.8, zorder=z))
    ax.text(x, y - 0.004, str(PATH_NO[kind]), ha="center", va="center", fontsize=6.4, weight="bold", color="white",
            zorder=z + 1)


def plabel(ax, x, y, s, kind=None, ha="left", va="center", fs=6.2, z=9, rot=0):
    ax.text(x, y, s, ha=ha, va=va, fontsize=fs, color=PATHS[kind][0] if kind else INK2, zorder=z, rotation=rot,
            linespacing=1.2, bbox=dict(boxstyle="square,pad=0.05", fc="white", ec="none", alpha=0.9))


def fig13():
    W, H = 13.0, 12.9
    fig, ax = canvas(W, H)
    title(ax, W, H, "Module layout: every module of the system and the paths between them",
          f"The S bitstream ({v('bit_s')}) as instantiated in the RTL. Boxes are module instances (instance names); "
          "nesting is the RTL hierarchy; the endpoint's inside is figure 14.")
    D = set()

    def node(*keys):
        for k in keys:
            assert k in structure.NODES and structure.NODES[k][0] == 13, k
            D.add(k)

    def edge(k, pts, both=False):
        fig_, a, b, kind, _ = structure.EDGES[k]
        assert fig_ == 13, k
        ppath(ax, pts, kind, both=both)
        D.add(k)

    def seg(kind, pts):                                  # a continuation drawn inside a module (no arrow head)
        col, ls, lw = PATHS[kind]
        xs, ys = zip(*pts)
        ax.plot(xs, ys, color=col, ls=ls, lw=lw, zorder=6, solid_capstyle="butt")

    # ---------------- board, FPGA, clock
    frame(ax, 0.2, 3.05, 12.6, 9.0, f"{v('board')} board", kind="cpu", alpha=0.0, fill="#fbfbfa", lw=0.8, fs=8, mono=False)
    node("board")
    frame(ax, 0.4, 4.45, 12.2, 6.95, "xilinx_core_v_mini_mcu_wrapper",
          f"FPGA {v('fpga')}, the top module (hw/fpga). HopCIM's patch 0003 adds the endpoint, its interrupt, the "
          f"microphone pins and the {v('clk_mhz')} MHz clock clk_gen, which clocks every module here.",
          kind="cpu", alpha=0.0, fill="#f5f5f3", lw=1.0, fs=7.6)
    node("fpga")
    chip(ax, 10.55, 11.5, 2.05, 0.4, f"{v('osc_mhz')} MHz oscillator", None, kind="cpu", fs=6.4, mono=False)
    chip(ax, 8.95, 10.62, 3.5, 0.5, "xilinx_clk_wizard_wrapper_i",
         f"MMCM: {v('osc_mhz')} MHz → clk_gen {v('clk_mhz')} MHz ({v('min_clk_mhz')} MHz in the s4 build)", fs=6.3)
    node("mmcm")
    arrow(ax, (11.58, 11.5), (11.58, 11.12), lw=0.8, color=MUTED)

    # ---------------- x_heep_system / core_v_mini_mcu
    frame(ax, 0.55, 4.6, 8.05, 6.05, "x_heep_system_i",
          f"X-HEEP {v('xheep_commit')} + hopcim/xheep/patches, generated from configs/kws_nexys.py", kind="cpu", alpha=0.04)
    frame(ax, 0.7, 5.62, 7.75, 4.5, "core_v_mini_mcu_i", kind="cpu", alpha=0.05, fs=7.0)
    node("xhs", "mcu")
    frame(ax, 0.85, 8.45, 2.35, 1.4, "debug_subsystem_i", kind="cpu", alpha=0.08, fs=6.3)
    chip(ax, 0.95, 9.08, 2.15, 0.42, "dmi_jtag_i", f"BSCANE2 {v('bscan_dtmcs')} (dtmcs), {v('bscan_dmi')} (dmi)")
    chip(ax, 0.95, 8.55, 2.15, 0.42, "dm_obi_top_i", f"debug module, ROM at {v('a_halt')}")
    node("dbg", "dmi", "dm")
    frame(ax, 3.4, 8.45, 2.95, 1.4, "cpu_subsystem_i", kind="cpu", alpha=0.08, fs=6.3)
    ax.add_patch(FancyBboxPatch((3.5, 8.55), 2.75, 0.97, boxstyle="round,pad=0,rounding_size=0.03",
                                fc=tint(C["cpu"], 0.26), ec=C["cpu"], lw=0.7, zorder=4))
    ax.text(4.875, 9.44, "cv32e20_i", ha="center", va="top", fontsize=7.0, family="DejaVu Sans Mono", zorder=6)
    ax.text(4.875, 9.2, "CVE2 core (RV32); boots from the boot ROM;\nlive demo: sleeps (WFI) between decisions",
            ha="center", va="top", fontsize=5.7, color=INK2, zorder=6, linespacing=1.2)
    ax.text(4.0, 8.6, "instr", ha="center", va="bottom", fontsize=5.6, color=INK2, zorder=6)
    ax.text(5.6, 8.6, "data", ha="center", va="bottom", fontsize=5.6, color=INK2, zorder=6)
    node("cpu_ss", "cpu")
    frame(ax, 0.85, 7.05, 6.55, 1.28, "system_bus_i", kind="cpu", alpha=0.08, fs=6.3)
    chip(ax, 3.5, 7.72, 2.75, 0.42, "demux_xbar_i", f"one per master ({v('xbar_m')}): {v('a_ext')} and up → external port",
         fs=6.0)
    chip(ax, 0.95, 7.13, 6.35, 0.38, "system_xbar_i", f"crossbar, {v('xbar_m')} masters × {v('xbar_s')} slaves", fs=6.0)
    node("bus", "demux", "xbar")
    # slaves
    st = 6.95
    frame(ax, 0.85, 5.75, 1.95, st - 5.75, "memory_subsystem_i", kind="cpu", alpha=0.08, fs=5.8)
    for i, k in enumerate(("ram0", "ram1", "ram2", "ram3")):
        chip(ax, 0.95 + (i % 2) * 0.9, 6.42 - (i // 2) * 0.31, 0.85, 0.26, structure.NODES[k][1], fs=5.6)
    ax.text(1.825, 5.8, f"{v('ram_banks')} × {v('ram_kib')} KiB ({v('ram_words')} × 32 bit)", ha="center",
            va="bottom", fontsize=5.3, color=INK2, zorder=5)
    node("mem", "ram0", "ram1", "ram2", "ram3")
    frame(ax, 2.95, 5.75, 2.45, st - 5.75, "ao_peripheral_subsystem_i", kind="cpu", alpha=0.08, fs=5.6)
    ao = ["soc_ctrl", "boot_rom", "spi_ss", "power", "timer01", "dma", "fic", "gpio_ao"]
    XAO = {}
    for i, k in enumerate(ao):
        x, y = 3.0 + (i % 2) * 1.19, 6.5 - (i // 2) * 0.24
        XAO[k] = (x, y)
        chip(ax, x, y, 1.15, 0.21, structure.NODES[k][1], fs=5.0, alpha=0.3 if k in ("boot_rom", "gpio_ao") else 0.1)
    node("ao", *ao)
    frame(ax, 5.55, 5.75, 2.7, st - 5.75, "peripheral_subsystem_i", kind="cpu", alpha=0.08, fs=5.6)
    pe = ["spi_host", "i2c", "plic", "timer23", "spi2", "i2s", "pdm2pcm", "uart", "gpio"]
    XPE = {}
    for i, k in enumerate(pe):
        x, y = 5.6 + (i % 3) * 0.88, 6.5 - (i // 3) * 0.24
        XPE[k] = (x, y)
        chip(ax, x, y, 0.85, 0.21, structure.NODES[k][1], fs=4.9, alpha=0.3 if k in ("uart", "plic", "gpio") else 0.1)
    node("per", *pe)
    # pad ring: the pads used here, each with its pin and what it carries
    frame(ax, 0.7, 4.72, 7.75, 0.7, "pad_ring_i", kind="cpu", alpha=0.08, fs=6.0)
    node("pad")
    PADS = {"uart": (1.5, f"{v('uart_tx_pin')}, {v('uart_rx_pin')}: UART"), "led": (4.4, "GPIO 5–10: LEDs"),
            "pdm_d": (6.95, f"{v('mic_pin_d')}: PDM data"), "pdm_c": (7.85, f"{v('mic_pins')}: PDM clock")}
    for x, s_ in PADS.values():
        ax.add_patch(Rectangle((x - 0.42, 4.8), 0.84, 0.26, fc="white", ec=MUTED, lw=0.6, zorder=4))
        ax.text(x, 4.93, s_, ha="center", va="center", fontsize=5.4, weight="bold", zorder=5)

    # ---------------- cim_endpoint
    ex0, ex1 = 8.9, 12.45
    frame(ax, ex0, 4.6, ex1 - ex0, 5.85, "cim_endpoint_i", "hw/ip/hopcim = hopcim/rtl/cim_endpoint.sv",
          kind="cim", alpha=0.04, lw=1.3)
    node("ep")
    chip(ax, 9.02, 9.5, 3.31, 0.5, "OBI slave, registers",
         f"decodes addr[{v('off_msb')}:0] of a {v('cim_window_kib')} KiB window at {v('a_ep')}", fs=6.3, mono=False,
         alpha=0.12)
    frame(ax, 9.02, 8.05, 3.31, 1.3, "i_engine: cim_engine", kind="cim", alpha=0.1, fs=6.3)
    ax.text(10.675, 8.6, f"the CIM: {v('tiles')} tiles of {v('rows')} × {v('cols')} int8 weights;\n"
            "its master select gives i_seq, then i_fe,\nthen the CPU", ha="center", va="center", fontsize=5.8,
            color=INK2, zorder=5, linespacing=1.25)
    node("ep_eng")
    frame(ax, 9.02, 6.6, 1.58, 1.3, "i_fe: cim_fe", kind="fe", alpha=0.12, fs=6.0)
    ax.text(9.81, 7.05, f"frame ({v('win')} samples)\n→ lraw[{v('nmel')}]", ha="center", va="center", fontsize=5.6,
            color=INK2, zorder=5, linespacing=1.25)
    frame(ax, 10.75, 6.6, 1.58, 1.3, "i_seq: cim_seq", kind="seq", alpha=0.12, fs=6.0)
    ax.text(11.54, 7.28, "window path,\nlayer sequencer", ha="center", va="center", fontsize=5.6, color=INK2, zorder=5,
            linespacing=1.25)
    chip(ax, 10.82, 6.68, 1.44, 0.3, "i_log2: cim_log2fix16", None, kind="wp", fs=4.9, alpha=0.2)
    node("ep_fe", "ep_seq", "ep_log2")
    frame(ax, 9.02, 4.72, 1.58, 1.73, "i_audio: cim_audio", kind="audio", alpha=0.12, fs=6.0)
    ax.text(9.81, 5.75, f"hop controller:\nevery {v('hop')} samples", ha="center", va="center", fontsize=5.6,
            color=INK2, zorder=5, linespacing=1.25)
    chip(ax, 9.1, 4.82, 1.42, 0.46, "i_dec: pdm_dec", None, kind="audio", fs=5.6, alpha=0.25)
    chip(ax, 10.75, 4.72, 1.58, 1.73, "ring", f"audio ring, BRAM\n{v('ring_disp')} × 16 bit", kind="audio", fs=6.2,
         alpha=0.08)
    node("ep_aud", "ep_dec", "ep_ring")

    # ---------------- board parts, host
    chip(ax, 0.4, 3.2, 2.6, 0.95, "FT2232H USB bridge", "channel A → the FPGA's JTAG (debug)\n"
         "channel B ↔ UART (host: /dev/ttyUSB1)", fs=6.5, mono=False, alpha=0.1)
    chip(ax, 3.3, 3.2, 2.6, 0.95, "LEDs", "LD10–LD13: last keyword\nLD14: not silence · LD0: 1 Hz blink", fs=6.5,
         mono=False, alpha=0.1)
    chip(ax, 6.3, 3.2, 2.3, 0.95, f"{v('mic')} microphone", f"PDM MEMS, 1-bit output\nclocked at {v('pdm_mhz')} MHz",
         kind="audio", fs=6.5, mono=False, alpha=0.1)
    node("usb", "leds", "mic")
    chip(ax, 0.4, 2.35, 2.6, 0.5, "host PC", "OpenOCD + GDB (load, run); UART log", fs=6.5, mono=False, alpha=0.1)
    node("host")

    # ---------------- 1 instruction fetch
    edge("i_cpu_bus", [(4.0, 8.55), (4.0, 8.14)])
    seg("instr", [(4.0, 7.72), (4.0, 7.51)])
    edge("i_bus_ram", [(2.05, 7.13), (2.05, 6.95)])
    edge("i_bus_rom", [(4.62, 7.13), (4.62, 6.71)])
    edge("i_bus_dm", [(2.3, 7.51), (2.3, 8.55)])
    pno(ax, 3.78, 8.33, "instr")
    # ---------------- 2 loads and stores
    edge("d_cpu_bus", [(5.6, 8.55), (5.6, 8.14)])
    seg("data", [(5.6, 7.72), (5.6, 7.51)])
    edge("d_bus_ram", [(2.5, 7.13), (2.5, 6.95)])
    edge("d_bus_ao", [(5.1, 7.13), (5.1, 6.95)])
    edge("d_bus_per", [(6.9, 7.13), (6.9, 6.95)])
    edge("d_ext_ep", [(6.25, 7.93), (8.72, 7.93), (8.72, 9.85), (9.02, 9.85)])
    plabel(ax, 6.38, 7.98, "external port, no crossbar", "data", va="bottom", fs=5.6)
    pno(ax, 5.82, 8.33, "data")
    # ---------------- 3 program load
    edge("g_host_usb", [(1.7, 2.85), (1.7, 3.2)], both=True)
    edge("g_usb_dmi", [(0.55, 4.15), (0.55, 9.29), (0.95, 9.29)])
    edge("g_dmi_dm", [(2.0, 9.08), (2.0, 8.97)])
    edge("g_dm_cpu", [(3.1, 8.76), (3.5, 8.76)])
    plabel(ax, 0.62, 7.9, "JTAG", "debug", fs=5.6, rot=90, ha="left")
    pno(ax, 0.55, 6.6, "debug")
    plabel(ax, 3.13, 8.86, "halt", "debug", fs=5.2, va="bottom")
    # ---------------- 4 the decision interrupt
    px, py = XPE["plic"]
    edge("q_ep_plic", [(9.02, 9.66), (8.82, 9.66), (8.82, py + 0.105), (px + 0.85, py + 0.105)])
    edge("q_plic_cpu", [(px + 0.425, py + 0.21), (px + 0.425, 9.25), (6.25, 9.25)])
    plabel(ax, 8.62, 6.66, f"irq_o, line {v('irq_line')}", "irq", ha="center", va="bottom", fs=5.3)
    plabel(ax, 6.42, 9.32, f"irq_external\n(mie bit {v('mie_bit')})", "irq", ha="left", va="bottom", fs=5.4)
    pno(ax, 8.82, 8.75, "irq")
    # ---------------- 5 the microphone
    xd, xc = PADS["pdm_d"][0], PADS["pdm_c"][0]
    edge("a_mic_pad", [(xd, 4.15), (xd, 4.8)])
    edge("a_pad_ep", [(xd, 5.06), (xd, 5.2), (9.1, 5.2)])
    edge("a_ep_pad", [(9.1, 4.93), (xc + 0.42, 4.93)])
    edge("a_pad_mic", [(xc, 4.8), (xc, 4.15)])
    plabel(ax, xd + 0.05, 4.4, "data", "audio", fs=5.2, ha="left")
    plabel(ax, xc + 0.05, 4.4, "clock", "audio", fs=5.2, ha="left")
    pno(ax, 8.72, 4.4, "audio")
    # ---------------- 6 console and LEDs
    ux, uy = XPE["uart"]
    gx, gy = XPE["gpio"]
    ax_, ay_ = XAO["gpio_ao"]
    edge("o_uart_pad", [(ux + 0.425, uy), (ux + 0.425, 5.55), (1.5, 5.55), (1.5, 5.06)])
    edge("o_pad_usb", [(1.5, 4.8), (1.5, 4.15)], both=True)
    edge("o_gpio_pad", [(gx + 0.425, gy), (gx + 0.425, 5.47), (4.4, 5.47), (4.4, 5.06)])
    seg("out", [(ax_ + 0.575, ay_), (ax_ + 0.575, 5.47)])
    edge("o_pad_leds", [(4.4, 4.8), (4.4, 4.15)])
    pno(ax, 1.25, 4.45, "out")

    ax.text(8.95, 4.12, "Not drawn: the clock and reset nets, and the bus masters that the live\n"
            "system does not use: X-HEEP's external masters (tied off in the wrapper),\n"
            "the DMA's (hopcim_live never starts it) and the debug module's own\n"
            "(OpenOCD uses the program buffer instead).", fontsize=5.8, color=INK2, va="top", linespacing=1.3)

    # ---------------- the paths, explained
    ax.text(0.25, 2.05, "The paths", fontsize=8.5, weight="bold", va="top")
    txt = [
        ("instr", "Instruction fetch: through the CPU's demux and the crossbar. After reset from the boot ROM "
                  f"({v('a_bootrom')}), then the program in RAM (code: the first {v('code_kib')} KiB from {v('a_ram')}); "
                  f"while halted by the debugger, from the debug ROM ({v('a_halt')})."),
        ("data", f"Loads and stores: RAM (data after the code), the peripherals (UART {v('a_uart')}, GPIO {v('a_gpio')}, "
                 f"PLIC {v('a_plic')}); {v('a_ext')}–{v('a_ext_end')} goes straight to the endpoint. At start the "
                 f"firmware copies the weights (tiles 0–{v('t_fc')}), {v('params')} parameters and the zero points into "
                 "it and writes AUD_CTRL; then it only reads AUD_STATUS, once per decision."),
        ("debug", "Program load: GDB and OpenOCD → USB channel A → the FPGA's JTAG → BSCANE2 → dmi_jtag_i → "
                  "dm_obi_top_i, which halts the CPU. OpenOCD's memory writes are CPU stores from the debug "
                  "module's program buffer (set_prefer_sba off), so the program reaches RAM over path 2."),
        ("irq", f"Decision interrupt: the endpoint's irq_o is external line {v('irq_line')} of rv_plic_i, whose "
                f"irq_external (mie bit {v('mie_bit')}) wakes the CPU from WFI; it reads the class in "
                f"{v('cpu_active')} cycles and sleeps again."),
        ("audio", f"Microphone: pdm_dec drives the PDM clock ({v('pdm_mhz')} MHz) through pad {v('mic_pins')}; the "
                  f"1-bit data returns through {v('mic_pin_d')}. X-HEEP's pdm2pcm_i still sees the data but no longer "
                  "drives the clock (patch 0003)."),
        ("out", f"Console and LEDs: uart_i → pad {v('uart_tx_pin')} → USB channel B → the host's log; gpio_ao_i "
                "(GPIO 5–7) and gpio_i (GPIO 8–10) → the LEDs."),
    ]
    import textwrap
    for i, (k, s_) in enumerate(txt):
        col, row = i % 2, i // 2
        x, y = 0.3 + col * 6.4, 1.75 - row * 0.58
        pno(ax, x + 0.1, y - 0.07, k)
        col_, ls_, lw_ = PATHS[k]
        ax.plot([x + 0.26, x + 0.62], [y - 0.07, y - 0.07], color=col_, ls=ls_, lw=lw_, solid_capstyle="butt")
        ax.text(x + 0.72, y, "\n".join(textwrap.wrap(s_, 112)), fontsize=5.9, va="top", color=INK, linespacing=1.25)
    save(fig, "13_module_layout", drawn=D, hex_audit=True)


# ================================================================== 14 the endpoint's datapath
import matplotlib.patheffects as pe  # noqa: E402


def fig14():
    W, H = 13.0, 11.9
    fig, ax = canvas(W, H)
    title(ax, W, H, "Inside the HopCIM endpoint: which block writes which memory, and what each wire carries",
          "cim_endpoint.sv and its modules in the S build. Solid: data (coloured by the block that drives it); dashed: "
          "start, go and done; grey tags: the CPU's access through the OBI slave (offsets as in figure 10).")
    D = set()
    HALO = [pe.withStroke(linewidth=4.2, foreground="white")]

    def node(*keys):
        for k in keys:
            assert k in structure.NODES and structure.NODES[k][0] == 14, k
            D.add(k)

    def wire(k, pts, kind, ls="-", lw=1.25, head=True, halo=False, z=6):
        assert k is None or structure.EDGES[k][0] == 14, k
        col = C[kind]
        xs, ys = zip(*pts)
        ln = ax.plot(xs if not head else xs[:-1], ys if not head else ys[:-1], color=col, lw=lw, ls=ls, zorder=z,
                     solid_capstyle="butt", dash_capstyle="butt")[0]
        if halo:
            ln.set_path_effects(HALO + [pe.Normal()])
        if head:
            ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=7.5, lw=lw, color=col,
                                         linestyle=ls, shrinkA=0, shrinkB=0, zorder=z))
        if k:
            D.add(k)

    def lab(x, y, s, kind="cpu", ha="left", va="bottom", fs=5.5, rot=0):
        ax.text(x, y, s, ha=ha, va=va, fontsize=fs, color=C[kind] if kind != "cpu" else INK2, rotation=rot, zorder=9,
                linespacing=1.2, bbox=dict(boxstyle="square,pad=0.04", fc="white", ec="none", alpha=0.85))

    def tag(k, x, y, s, ha="left"):
        """The CPU reaches this memory through the OBI slave (edge k of the registry)."""
        assert structure.EDGES[k][0] == 14 and structure.EDGES[k][3] == "cpu", k
        ax.text(x, y, s, ha=ha, va="center", fontsize=5.3, color=INK2, zorder=9,
                bbox=dict(boxstyle="round,pad=0.18,rounding_size=0.08", fc="#f2f1ee", ec=MUTED, lw=0.5))
        D.add(k)

    def mem(key, x, y, w, h, name, sub, kind, alpha=0.18, fs=6.2):
        chip(ax, x, y, w, h, name, None, kind=kind, fs=fs, alpha=alpha, mono=True)
        for t in ax.texts[-1:]:
            t.set_position((x + w / 2, y + h - 0.06))
            t.set_va("top")
        ax.text(x + w / 2, y + h - 0.06 - fs / 72 * 1.55, sub, ha="center", va="top", fontsize=5.5, color=INK2,
                zorder=6, linespacing=1.22)
        node(key)

    # ---------------- OBI slave (the CPU's port), interrupt
    chip(ax, 0.3, 10.32, 12.4, 0.55, "OBI slave and registers (cim_endpoint.sv), from the CPU's data port at "
         f"{v('a_ep')} (figure 13, path 2)", f"decodes addr[{v('off_msb')}:0]; a request is held (no grant) while its "
         f"target is busy, e.g. X and WEIGHTS for {v('x_lock')} cycles after a pass starts; registers CTRL, STATUS, "
         "IRQ_EN, FE_*, SEQ_*, AUD_*, CYCLES; 32-bit read data", kind="cpu", fs=6.5, mono=False, alpha=0.12)
    node("obi")
    wire("x_irq", [(0.45, 10.87), (0.45, 11.08)], "cpu", ls=(0, (3, 2)))
    lab(0.55, 10.92, f"irq_o: a done or decision flag enabled in IRQ_EN → rv_plic_i, external line {v('irq_line')}",
        "cpu", fs=5.6)

    # ---------------- cim_audio
    frame(ax, 0.55, 6.55, 2.42, 3.3, "i_audio: cim_audio", kind="audio", alpha=0.07, fs=6.4)
    node("aud")
    mem("hc", 0.65, 8.2, 2.22, 1.38, "hop controller",
        f"counts {v('hop')} samples; at a hop's end:\nhop maximum → window path;\nstart i_fe (frame h−1), then i_seq;\n"
        "latch the class, set pend", "audio")
    mem("dec", 0.65, 6.65, 2.22, 1.28, "i_dec: pdm_dec",
        f"CIC order {v('cic_order')}, ÷{v('cic_r')} → FIR {v('fir_taps')}\ntaps → DC blocker: one 16-bit\n"
        f"sample every {v('cyc_per_sample')} cycles", "audio")
    tag("c_aud", 1.76, 8.29, "CPU ↕ AUD_CTRL, AUD_STATUS", ha="center")
    wire("x_pins_dec", [(0.08, 7.42), (0.65, 7.42)], "audio")
    wire("x_dec_pins", [(0.65, 7.08), (0.08, 7.08)], "audio", ls=(0, (3, 2)))
    lab(0.08, 7.47, f"{v('mic_pin_d')} data", "audio", fs=5.0)
    lab(0.08, 6.98, f"{v('mic_pins')} clock", "audio", fs=5.0, va="top")
    wire("x_dec_hc", [(1.2, 7.93), (1.2, 8.2)], "audio", ls=(0, (3, 2)))
    lab(1.27, 8.0, "sample valid", "audio", fs=5.0, va="bottom")

    # ---------------- audio ring
    mem("ring", 3.15, 6.65, 1.45, 1.3, "ring", f"BRAM {v('ring_disp')} × 16 bit;\none write port\n(i_dec or the CPU),\n"
        "one read port", "audio", alpha=0.1)
    tag("c_ring", 3.875, 6.8, f"CPU ↕ SAMPLES\n{v('off_samples')}", ha="center")
    wire("x_dec_ring", [(2.87, 7.25), (3.15, 7.25)], "audio")
    lab(2.9, 7.3, "16 bit", "audio", fs=5.0)

    # ---------------- cim_fe
    frame(ax, 4.85, 6.55, 3.2, 3.3, "i_fe: cim_fe", kind="fe", alpha=0.07, fs=6.4)
    node("fe")
    ax.text(4.95, 9.56, f"per frame ({v('win')} samples): × Hann, peak → block exponent;\nx to the CIM through port 1: "
            f"FFT step 1 ({v('p_f1')}\npasses), step 3 ({v('p_f3')}), mel ({v('p_mel')}); twiddles, isqrt and log2 here.\n"
            "Each pass's results land in the next buffer:", fontsize=5.6, color=INK2, va="top", zorder=5,
            linespacing=1.25)
    mem("fe_bbuf", 4.95, 7.92, 1.5, 0.62, "bbuf", f"{v('bbuf_words')} × {v('bbuf_bits')} bit: step 1,\nafter the twiddles",
        "fe")
    mem("fe_ribuf", 6.5, 7.92, 1.47, 0.62, "ribuf", f"{v('fe_bins')} × {v('ribuf_bits')} bit:\nstep 3 bins (re, im)", "fe")
    mem("fe_mag", 4.95, 7.24, 1.5, 0.62, "magbuf", f"{v('fe_bins')} × {v('mag_bits')} bit: |X|", "fe")
    mem("fe_mel", 6.5, 7.24, 1.47, 0.62, "mel_ram", f"{v('nmel')} sums (LUT-RAM)", "fe")
    mem("fe_lraw", 6.5, 6.62, 1.47, 0.56, "lraw_q", f"{v('nmel')} × 32 bit lraw", "fe")
    tag("c_lraw", 5.67, 6.84, f"CPU ← LRAW {v('off_lraw')}", ha="center")
    wire("x_ring_fe", [(4.6, 7.25), (4.85, 7.25)], "audio")
    lab(4.62, 7.3, "16 bit", "audio", fs=5.0)
    wire("x_hc_fe", [(2.87, 9.28), (4.85, 9.28)], "audio", ls=(0, (3, 2)))
    lab(3.0, 9.33, "start, base (10 bit)", "audio", fs=5.2)
    wire("x_fe_hc", [(4.85, 8.95), (2.87, 8.95)], "fe", ls=(0, (3, 2)))
    lab(3.0, 8.9, "done", "fe", fs=5.2, va="top")

    # ---------------- cim_seq: window path
    frame(ax, 8.3, 0.35, 4.4, 9.5, "i_seq: cim_seq", kind="seq", alpha=0.05, fs=6.4)
    node("seq")
    frame(ax, 8.42, 6.45, 4.16, 3.15, "window path", kind="wp", alpha=0.07, fs=6.0, mono=False)
    node("wp")
    ax.text(8.55, 9.3, f"per row (1, or all {v('nfr')} when lmx16\nchanged): lraw − lmx16, × ln 2,\nfloor → x (port 2); "
            f"{v('p_dct')} DCT passes;\nrequantise → one FEAT row", fontsize=5.6, color=INK2, va="top", zorder=5,
            linespacing=1.25)
    mem("wp_lr", 8.55, 6.58, 2.1, 0.8, "lraw ring", f"BRAM {v('lr_words')} × 32 bit\n({v('nfr')} × {v('nmel')} = "
        f"{v('lr_used')} used)", "wp")
    mem("wp_bm", 10.85, 8.72, 1.6, 0.6, "hop-max ring", f"{v('block_ring')} × 16 bit", "wp")
    mem("wp_log2", 10.85, 7.78, 1.6, 0.7, "i_log2", f"cim_log2fix16:\nmax → lmx16 ({v('lmx_bits')} bit)", "wp", fs=6.0)
    wire("x_log2", [(11.65, 8.72), (11.65, 8.48)], "wp")
    wire("x_fe_lraw", [(7.97, 6.98), (8.55, 6.98)], "fe")
    lab(8.0, 7.03, f"lraw[{v('nmel')}]", "fe", fs=5.0)

    # ---------------- cim_seq: the network
    mem("gather", 8.45, 3.0, 1.3, 1.75, "gather", "up to 8 rows\nof x per cycle\ninto the idle\nX bank", "seq")
    mem("rq", 8.45, 1.25, 1.3, 1.6, "requantise", "2 lanes (S);\nTFLite integer\nmath; sign gate", "seq")
    mem("prm", 8.45, 0.45, 1.3, 0.62, "PARAMS", f"{v('prm_words_s')} × 2 banks", "seq", fs=5.8)
    tag("c_prm", 10.05, 0.76, f"CPU → PARAMS {v('off_params')}: bias {v('prm_bias')}, qm {v('prm_qm')}, e 4 bit")
    mem("feat", 10.0, 4.95, 2.6, 0.92, "FEAT ring", f"4 lanes × {v('feat_words')} × 8 bit (LUT-RAM):\n{v('nfr')} rows × "
        f"{v('feat_ring_bytes')} B, {v('nmfcc')} used", "wp")
    tag("c_feat", 11.3, 5.1, f"CPU ↕ FEAT {v('off_feat')}", ha="center")
    mem("pool", 10.0, 3.85, 2.6, 0.75, "POOL", f"2 × {v('pool_half')} × 16 bit: channel sums (L8)", "seq")
    mem("act", 10.0, 2.3, 2.6, 1.3, "ACT", f"7 lanes × {v('act_words')} × 8 bit BRAM:\ntwo {v('map_h')}×{v('map_w')}×"
        f"{v('map_c')} maps (ping-pong)", "seq")
    tag("c_act", 11.3, 2.47, f"CPU ← ACT {v('off_act')} (debug)", ha="center")
    mem("logit", 10.0, 1.25, 2.6, 0.82, "LOGITS, argmax", "12 × 8 bit → the class (4 bit)", "seq")
    tag("c_logit", 11.3, 1.4, f"CPU ← LOGITS {v('off_logits')}", ha="center")
    wire("x_wp_feat", [(11.3, 6.45), (11.3, 5.87)], "wp")
    wire("x_feat_gather", [(10.0, 5.3), (9.88, 5.3), (9.88, 4.6), (9.75, 4.6)], "wp")
    wire("x_pool_gather", [(10.0, 4.22), (9.75, 4.22)], "seq")
    wire("x_act_gather", [(10.0, 3.3), (9.75, 3.3)], "seq", halo=True, z=7)
    wire("x_rq_act", [(9.75, 2.6), (10.0, 2.6)], "seq")
    wire("x_rq_pool", [(9.75, 2.78), (9.83, 2.78), (9.83, 3.98), (10.0, 3.98)], "seq")
    wire("x_rq_logit", [(9.75, 1.65), (10.0, 1.65)], "seq")
    wire("x_prm_rq", [(9.1, 1.07), (9.1, 1.25)], "seq")

    # ---------------- cim_engine
    frame(ax, 3.2, 0.35, 4.9, 5.25, "i_engine: cim_engine", kind="cim", alpha=0.06, fs=6.4)
    node("eng")
    mem("emux", 5.75, 4.62, 2.25, 0.72, "master select", "start, tile, xbits: i_seq, else\ni_fe, else the CPU; port 1: i_fe or CPU",
        "cim", alpha=0.12, fs=6.0)
    mem("xrf", 5.75, 3.25, 2.25, 1.15, "X register file", f"8 lanes × 16 × {v('xb_max')} bit (LUT-RAM)\n= 2 banks × "
        f"{v('rows')} rows; port 1: one\nrow; port 2: up to 8 rows/cycle", "cim")
    tag("c_x", 6.875, 3.13, f"CPU → X {v('off_x')} (port 1)", ha="center")
    mem("wmem", 3.3, 2.75, 2.15, 2.55, "weight banks", f"{v('bram_banks')} BRAM: 8 lanes ×\n4 word banks of\n"
        f"{v('bram_words')} × 32 bit\n= {v('tiles')} tiles × {v('tile_kib')} KiB", "cim")
    tag("c_w", 4.375, 2.92, f"CPU → WEIGHTS {v('off_weights')}", ha="center")
    mem("mac", 3.3, 0.5, 4.7, 1.95, f"{v('dsp')} DSPs → 16 adder trees → accumulators",
        f"8 rows × 16 columns per cycle; a pass every max({v('d_min')}, b) cycles;\nres[16], {v('accw')} bit each, at "
        f"t0 + D + {v('d_lat')} → i_fe, i_seq and the CPU", "cim", fs=6.2)
    tag("c_res", 5.65, 0.72, "CPU ← RES_LO, RES_HI (the last CPU pass)", ha="center")
    wire("x_xrf_mac", [(6.875, 3.25), (6.875, 2.45)], "cim")
    wire("x_wmem_mac", [(4.375, 2.75), (4.375, 2.45)], "cim")
    wire("x_emux_eng", [(5.75, 4.98), (5.6, 4.98), (5.6, 2.45)], "cim", ls=(0, (3, 2)))
    # i_fe → the engine: x through port 1 (via the master select), and its go
    wire("x_fe_x1", [(6.35, 6.55), (6.35, 5.34)], "fe")
    wire(None, [(6.35, 4.62), (6.35, 4.4)], "fe")
    lab(6.42, 5.95, f"x, {v('xb_max')} bit", "fe", fs=5.2)
    wire("x_fe_go", [(7.4, 6.55), (7.4, 5.34)], "fe", ls=(0, (3, 2)))
    lab(7.47, 5.95, "go", "fe", fs=5.2)
    # i_seq → the engine: port 2 (gather or window path) and its go
    wire("x_seq_go", [(8.3, 5.0), (8.0, 5.0)], "seq", ls=(0, (3, 2)), halo=True, z=7)
    wire("x_gather_x2", [(8.45, 3.85), (8.0, 3.85)], "seq", halo=True, z=7)
    wire("x_wp_x2", [(8.5, 6.45), (8.5, 6.3), (8.37, 6.3), (8.37, 3.85)], "wp", head=False)
    ax.add_patch(matplotlib.patches.Circle((8.37, 3.85), 0.035, fc=C["seq"], ec="none", zorder=8))
    # results: to i_seq (requantise, window path) and to i_fe
    wire("x_res_seq", [(8.0, 1.9), (8.45, 1.9)], "cim")
    wire("x_res_wp", [(8.18, 1.9), (8.18, 6.6), (8.42, 6.6)], "cim")
    ax.add_patch(matplotlib.patches.Circle((8.18, 1.9), 0.035, fc=C["cim"], ec="none", zorder=8))
    wire("x_res_fe", [(3.3, 1.5), (3.25, 1.5), (3.25, 6.2), (5.2, 6.2), (5.2, 6.55)], "cim")
    lab(3.35, 6.25, f"res[16] × {v('accw')} bit", "cim", fs=5.2)

    # ---------------- hop controller → i_seq (over the top)
    wire("x_hc_bm", [(2.65, 9.58), (2.65, 9.97), (11.65, 9.97), (11.65, 9.32)], "audio")
    wire("x_hc_seq", [(2.35, 9.58), (2.35, 10.07), (12.25, 10.07), (12.25, 9.85)], "audio", ls=(0, (3, 2)))
    wire("x_seq_hc", [(12.45, 9.85), (12.45, 10.17), (2.05, 10.17), (2.05, 9.58)], "seq", ls=(0, (3, 2)))
    for x, y, s_, k in [(9.3, 9.97, "hop maximum (16 bit)", "audio"),
                        (6.6, 10.07, f"start: the SEQ_CTRL word ({v('seq_word_bits')} bit)", "audio"),
                        (3.9, 10.17, "done, the class (4 bit)", "seq")]:
        ax.text(x, y, s_, ha="left", va="center", fontsize=5.2, color=C[k], zorder=9,
                bbox=dict(boxstyle="square,pad=0.02", fc="white", ec="none"))

    # ---------------- key
    ax.text(0.35, 6.25, "How to read it", fontsize=8, weight="bold", va="top")
    key = [
        ("audio", "-", "data, coloured by the block that drives it"),
        ("audio", (0, (3, 2)), "control: start, go, done, sample valid"),
        ("cim", "-", "the engine's results, res[16]"),
    ]
    for i, (k, ls, s_) in enumerate(key):
        y = 5.85 - i * 0.28
        ax.plot([0.38, 0.78], [y, y], color=C[k], ls=ls, lw=1.25, solid_capstyle="butt")
        ax.text(0.88, y, s_, fontsize=5.8, va="center", color=INK)
    ax.text(0.58, 5.01, "CPU ↕", ha="center", va="center", fontsize=5.3, color=INK2,
            bbox=dict(boxstyle="round,pad=0.18,rounding_size=0.08", fc="#f2f1ee", ec=MUTED, lw=0.5))
    ax.text(0.88, 5.01, "the CPU reads (←), writes (→) or\nboth (↕) this memory or register", fontsize=5.8, va="center")
    ax.plot([0.42, 0.74], [4.55, 4.55], color=C["seq"], lw=1.25)
    ax.plot([0.58, 0.58], [4.4, 4.7], color=C["cim"], lw=1.25, path_effects=None, zorder=1)
    ax.plot([0.42, 0.74], [4.55, 4.55], color=C["seq"], lw=1.25, path_effects=HALO + [pe.Normal()], zorder=2)
    ax.text(0.88, 4.55, "a crossing (white gap): not connected", fontsize=5.8, va="center")
    ax.add_patch(matplotlib.patches.Circle((0.58, 4.25), 0.035, fc=C["seq"], ec="none"))
    ax.text(0.88, 4.25, "a dot: wires join (a mux in the RTL)", fontsize=5.8, va="center")
    import textwrap
    notes = (f"Who drives the engine: while i_seq runs it owns the engine and both X banks; while i_fe runs, i_fe "
             "does; otherwise the CPU (CTRL go). The window path and the gather share port 2. Every pass's "
             f"results go to all three; each takes its own. Everything here runs on clk_gen ({v('clk_mhz')} MHz).")
    ax.text(0.35, 3.95, "\n".join(textwrap.wrap(notes, 52)), fontsize=5.8, va="top", color=INK2, linespacing=1.3)
    save(fig, "14_endpoint_datapath", drawn=D, hex_audit=True)


FIGS = {"01_system_architecture": fig01, "02_hop_operation": fig02, "03_pipeline": fig03, "04_dataflow_frontend": fig04,
        "05_dataflow_windowpath": fig05, "06_dataflow_network": fig06,
        "07_tile_map": fig07, "08_tile_layouts": fig08, "09_pass_gather": fig09,
        "10_memory_layouts": fig10, "11_engine_and_sequencer": fig11, "12_what_is_a_hop": fig12,
        "13_module_layout": fig13, "14_endpoint_datapath": fig14}


def main(names):
    todo = names or list(FIGS)
    print("drawing:")
    for k in todo:
        FIGS[k]()
    man_path = os.path.join(ROOT, "data", "figures_manifest.json")
    old = {}
    if os.path.exists(man_path):
        old = {f["name"]: f for f in json.load(open(man_path))["figures"]}
    old.update(MANIFEST)
    with open(man_path, "w") as f:
        json.dump({"figures": [old[k] for k in sorted(old)]}, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
