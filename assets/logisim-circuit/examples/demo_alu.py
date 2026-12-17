# -*- coding: utf-8 -*-
"""4 位 ALU 示例：Adder / Subtractor / Multiplier / Shifter 并行计算，
由 2 位 op 经 4:1 MUX 选择；同时输出 Comparator 比较结果、Decoder 一热码、
以及 Bit Extender 的 8 位零扩展结果。

覆盖的新元件：
  Comparator, Shifter, Subtractor, Multiplier, Bit Extender,
  Decoder, Multiplexer, Splitter（低位提取）、Tunnel（总线分发）。

运行：
    python examples/demo_alu.py
生成 demo_alu.circ；如果本机找得到 Logisim Evolution，会自动跑
examples/tv_alu.txt 的 8 条测试向量。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import lc

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path("demo_alu.circ")
TV = HERE / "tv_alu.txt"


def build_alu():
    c = lc.Circuit("AluDemo", main=True)
    c.texts.append((80, 20, "图 1  4 位 ALU：op=00 和 / 01 差 / 10 积 / 11 左移 B[1:0]；另附比较、一热码、零扩展"))

    def add(name, key, loc, **kw):
        comp = c.add(name, key, **kw)
        comp.loc = loc
        return comp

    def tun(key, loc, label, width, facing=None):
        kw = dict(label=label, width=width)
        if facing is not None:
            kw["facing"] = facing
        return add("Tunnel", key, loc, **kw)

    # ---- 输入与总线分发（Tunnel 让同一信号可以接到多个运算部件） ----
    add("Pin", "A", (80, 200), width=4, label="A", radix=16)
    add("Pin", "B", (80, 240), width=4, label="B", radix=16)
    add("Pin", "op", (80, 280), width=2, label="op")
    tun("TA", (160, 200), "A", 4)
    tun("TB", (160, 240), "B", 4)
    tun("TOP", (160, 280), "op", 2)
    c.h(80, 160, 200)
    c.h(80, 160, 240)
    c.h(80, 160, 280)

    # ---- 运算列 ----
    add("Adder", "ADD", (500, 100), width=4)
    add("Subtractor", "SUB", (500, 240), width=4)
    add("Multiplier", "MUL", (500, 380), width=4, mode="unsigned")
    add("Shifter", "SH", (500, 520), width=4, shift="ll")
    add("Comparator", "CMP", (500, 660), width=4)
    add("Decoder", "DEC", (500, 800), select=2, enable=True,
        facing="east", selloc="bl")
    add("Bit Extender", "EXT", (500, 920), in_width=4, out_width=8, type="zero")

    # A / B 接到各运算部件
    for key, y, label in [("TA1", 90, "A"), ("TB1", 110, "B")]:
        tun(key, (360, y), label, 4, facing="east")
    c.h(360, 460, 90)
    c.h(360, 460, 110)

    tun("TA2", (360, 230), "A", 4, facing="east")
    tun("TB2", (360, 250), "B", 4, facing="east")
    c.h(360, 460, 230)
    c.h(360, 460, 250)

    tun("TA3", (360, 370), "A", 4, facing="east")
    tun("TB3", (360, 390), "B", 4, facing="east")
    c.h(360, 460, 370)
    c.h(360, 460, 390)

    tun("TA4", (360, 510), "A", 4, facing="east")
    c.h(360, 460, 510)

    tun("TA5", (360, 650), "A", 4, facing="east")
    tun("TB5", (360, 670), "B", 4, facing="east")
    c.h(360, 460, 650)
    c.h(360, 460, 670)

    tun("TA6", (360, 920), "A", 4, facing="east")
    c.h(360, 460, 920)

    # B[1:0] 作为移位距离：fanout=1 的 Splitter 把低 2 位抽出来，其余位丢弃
    tun("TB4", (220, 560), "B", 4, facing="east")
    add("Splitter", "SB", (280, 560), fanout=1, incoming=4,
        bit0=0, bit1=0, bit2="none", bit3="none")
    c.h(220, 280, 560)
    c.h(300, 360, 550)
    c.v(530, 550, 360)
    c.h(360, 460, 530)

    # ---- 常量 ----
    add("Constant", "KZ", (200, 60), width=1, value=0)
    tun("TZ", (240, 60), "Z0", 1)
    c.h(200, 240, 60)
    tun("TZ1", (320, 80), "Z0", 1, facing="east")
    c.h(320, 480, 80)
    tun("TZ2", (320, 220), "Z0", 1, facing="east")
    c.h(320, 480, 220)
    # Multiplier 的 Cin 是数据位宽，需要 4 位 0
    add("Constant", "KZ4", (320, 320), width=4, value=0)
    c.h(320, 480, 320)
    c.v(320, 360, 480)

    add("Constant", "K1", (300, 860), width=1, value=1)
    c.h(300, 490, 860)
    c.v(800, 860, 490)

    # ---- Decoder 输出 ----
    tun("TOP2", (500, 740), "op", 2)
    c.v(740, 800, 500)
    for i in range(4):
        add("Pin", f"D{i}", (700, 760 + 10 * i), type="output",
            facing="west", label=f"dec{i}")
        c.h(520, 700, 760 + 10 * i)

    # ---- Comparator 输出 ----
    for name, y in [("gt", 650), ("eq", 660), ("lt", 670)]:
        add("Pin", name, (700, y), type="output", facing="west", label=name)
        c.h(500, 700, y)

    # ---- 四个结果各打一个 Tunnel ----
    tun("TSUM", (560, 100), "sum", 4)
    c.h(500, 560, 100)
    tun("TDIF", (560, 240), "dif", 4)
    c.h(500, 560, 240)
    tun("TMUL", (560, 380), "mul", 4)
    c.h(500, 560, 380)
    tun("TSH", (560, 520), "sh", 4)
    c.h(500, 560, 520)

    # ---- 4:1 MUX 选择 ----
    add("Multiplexer", "MUX", (800, 300), select=2, width=4)
    tun("TSUM2", (640, 270), "sum", 4, facing="east")
    c.h(640, 720, 270)
    c.v(270, 280, 720)
    c.h(720, 760, 280)
    tun("TDIF2", (640, 290), "dif", 4, facing="east")
    c.h(640, 760, 290)
    tun("TMUL2", (640, 310), "mul", 4, facing="east")
    c.h(640, 740, 310)
    c.v(300, 310, 740)
    c.h(740, 760, 300)
    tun("TSH2", (640, 330), "sh", 4, facing="east")
    c.h(640, 750, 330)
    c.v(310, 330, 750)
    c.h(750, 760, 310)
    tun("TOP3", (700, 350), "op", 2, facing="east")
    c.h(700, 780, 350)
    c.v(320, 350, 780)
    add("Pin", "ALU", (950, 300), width=4, type="output", facing="west",
        label="ALU", radix=16)
    c.h(800, 950, 300)

    # ---- 零扩展输出 ----
    add("Pin", "E", (700, 920), width=8, type="output", facing="west",
        label="E", radix=16)
    c.h(500, 700, 920)

    # ---- 网络声明 ----
    c.net("Ain", ("A", "p"), ("TA", "p"))
    c.net("Bin", ("B", "p"), ("TB", "p"))
    c.net("opin", ("op", "p"), ("TOP", "p"))
    c.net("z0", ("KZ", "out"), ("TZ", "p"))
    for nm, tk, comp, port in [
            ("A_add", "TA1", "ADD", "A"), ("B_add", "TB1", "ADD", "B"),
            ("A_sub", "TA2", "SUB", "A"), ("B_sub", "TB2", "SUB", "B"),
            ("A_mul", "TA3", "MUL", "A"), ("B_mul", "TB3", "MUL", "B"),
            ("A_sh", "TA4", "SH", "data"),
            ("A_cmp", "TA5", "CMP", "A"), ("B_cmp", "TB5", "CMP", "B"),
            ("A_ext", "TA6", "EXT", "in")]:
        c.net(nm, (tk, "p"), (comp, port))
    c.net("B_shift", ("TB4", "p"), ("SB", "in"))
    c.net("shamt", ("SB", "b0"), ("SH", "shift"))
    c.net("cin_add", ("TZ1", "p"), ("ADD", "Cin"))
    c.net("bin_sub", ("TZ2", "p"), ("SUB", "BorrowIn"))
    c.net("cin_mul", ("KZ4", "out"), ("MUL", "Cin"))
    c.net("sum", ("ADD", "S"), ("TSUM", "p"))
    c.net("dif", ("SUB", "S"), ("TDIF", "p"))
    c.net("mul", ("MUL", "S"), ("TMUL", "p"))
    c.net("sh", ("SH", "out"), ("TSH", "p"))
    for nm, tk, port in [("m0", "TSUM2", "in0"), ("m1", "TDIF2", "in1"),
                         ("m2", "TMUL2", "in2"), ("m3", "TSH2", "in3")]:
        c.net(nm, (tk, "p"), ("MUX", port))
    c.net("msel", ("TOP3", "p"), ("MUX", "sel"))
    c.net("dsel", ("TOP2", "p"), ("DEC", "sel"))
    c.net("den", ("K1", "out"), ("DEC", "en"))
    c.net("ALU", ("MUX", "out"), ("ALU", "p"))
    for nm, y in [("gt", 650), ("eq", 660), ("lt", 670)]:
        c.net(nm, ("CMP", nm), (nm, "p"))
    for i in range(4):
        c.net(f"d{i}", ("DEC", f"out{i}"), (f"D{i}", "p"))
    c.net("E", ("EXT", "out"), ("E", "p"))
    return c


if __name__ == "__main__":
    c = build_alu()
    problems = lc.validate(c)
    OUT.write_text(lc.emit_project([c], main="AluDemo"), encoding="utf-8")
    print("wrote", OUT, "| problems:", len(problems))
    if TV.is_file():
        try:
            result = lc.run_test_vectors("AluDemo", TV, OUT)
            print(result)
            if not result.ok:
                print(result.output[-1500:])
        except FileNotFoundError as e:
            print("（未找到 Logisim，跳过实跑验证）", e)
