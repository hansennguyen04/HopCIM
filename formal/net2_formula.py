#!/usr/bin/env python3
"""R5 of docs/FORMAL_NET2_PLAN.md: the compiler's passes, words and cycles for every legal operation of ResNet8's kinds, and ResNet8's 14 measured counts.
  python3 formal/net2_formula.py <file>     writes the 105 records (words 0, 6, 7 as hex) with the compiler's numbers for formal/tb_formula_all.sv
The compiler is model/hopcim_flow.py with rule "proved": each shape is given to it as a one-operation network."""
import itertools, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "model"))
import hopcim_flow as hf

T = lambda i, *shape: dict(index=i, shape=[1, *shape] if len(shape) == 3 else list(shape))
HC = {8: 0, 16: 1, 32: 2}; CC = {3: 0, 16: 1, 32: 2, 64: 3}


def compiler(*ops):
    """Cycles and passes of the last operation, as a later operation of a run (the first one takes 9 more)."""
    L = hf.map_gseq(dict(input=dict(index=0), ops=list(ops)), "proved"); x = L[-1]; first = 9 if len(L) == 1 else 0; w = x.get("words")
    return x.get("passes", 0), w[0] if isinstance(w, list) else 0, x["cycles"] - first            # additions and pooling have no passes


def records():
    out = []; kinds = dict(conv=0, add=0, pool=0, final=0)
    for (K, cin), H, s, co in itertools.product([(3, 3), (3, 16), (3, 32), (3, 64), (1, 16), (1, 32), (1, 64)], HC, (1, 2), (16, 32, 64)):
        o = -(-H // s)
        if (cin != 3 and H * H * cin > 16384) or o * o * co > 16384: continue              # a memory bank holds 16,384 bytes; the image has its own memory
        op = dict(op="CONV_2D", inputs=[T(0, H, H, cin), dict(index=9, shape=[co, K, K, cin])], outputs=[T(1, o, o, co)], opt=dict(strideH=s, strideW=s, padding="SAME"))
        assert hf.gseq_conv_first_mode(op); R = -(-K * K * cin // 64); C = co // 16; kinds["conv"] += 1
        out.append((0 | (K == 3) << 2 | (s == 2) << 3 | CC[cin] << 4 | HC[H] << 6 | (co - 1) << 13 | R << 19 | C << 23, 0, 0, *compiler(op)))
    for H, c in itertools.product(HC, (16, 32, 64)):
        if H * H * c > 16384: continue
        op = dict(op="ADD", inputs=[T(0, H, H, c), T(8, H, H, c)], outputs=[T(1, H, H, c)], opt={}); kinds["add"] += 1
        out.append((1 | HC[H] << 6 | (c - 1) << 13, 0, 0, *compiler(op)))
    pool = dict(op="AVERAGE_POOL_2D", inputs=[T(0, 8, 8, 64)], outputs=[T(1, 1, 1, 64)], opt={})
    fc = dict(op="FULLY_CONNECTED", inputs=[T(1, 1, 1, 64), dict(index=9, shape=[10, 64])], outputs=[dict(index=2, shape=[1, 10])], opt={})
    out.append((2, 0, 0, *compiler(pool))); out.append((3 | 3 << 4 | 9 << 13 | 1 << 19 | 1 << 23, 0, 0, *compiler(pool, fc))); kinds["pool"] += 1; kinds["final"] += 1
    return out, kinds


if __name__ == "__main__":
    out, kinds = records()
    with open(sys.argv[1], "w") as f: f.writelines("%08x %08x %08x %05x %02x %010x\n" % tuple(int(x) for x in r) for r in out)
    L = [x["cycles"] for x in hf.map_gseq(hf.parse(hf.SELF_CHECK_MODELS["resnet8"]), "proved")]
    print(f"{len(out)} legal operations: {kinds}"); print(f"ResNet8 from its model file: {sum(L)} cycles; operations that differ from the RTL's 14 measured counts: {sum(a != b for a, b in zip(L, hf.RTL_RESNET8)) + abs(len(L) - 14)}")
    sys.exit(not (len(out) == 105 and L == hf.RTL_RESNET8))
