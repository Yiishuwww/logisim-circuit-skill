# -*- coding: utf-8 -*-
"""lc 引擎 demo：布局 + 显式连线 + 校验 + Logisim 验证（模式 A）。

模式 A（推荐、已跑通）：引擎负责“元件不重叠、坐标对齐、合法性校验”，
连线由调用方按网格显式给出（可读、可控）；模式 B（自动布线）仍在打磨。
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import lc

OUT = pathlib.Path("demo_decode.circ")


def build_decode():
    c = lc.Circuit("Decode", main=True)
    c.texts.append((120, 60, "图 1  指令译码：op[31:26] rs[25:21] rt[20:16] rd[15:11] shamt[10:6] funct[5:0] / imm[15:0]"))
    c.add("Pin", "I", width=32, radix=16, label="I")
    bits = [0 if i < 6 else 1 if i < 11 else 2 if i < 16 else 3 if i < 21 else 4 if i < 26 else 5
            for i in range(32)]
    c.add("Splitter", "S1", fanout=6, incoming=32, **{f"bit{i}": bits[i] for i in range(32)})
    imm_bits = [0 if i < 16 else 1 for i in range(32)]
    c.add("Splitter", "S2", fanout=2, incoming=32, **{f"bit{i}": imm_bits[i] for i in range(32)})
    for key, w, lbl in [("funct", 6, "funct"), ("shamt", 5, "shamt"), ("rd", 5, "rd"),
                        ("rt", 5, "rt"), ("rs", 5, "rs"), ("op", 6, "op")]:
        c.add("Pin", key, width=w, type="output", facing="west", label=lbl)
    c.add("Pin", "imm", width=16, type="output", facing="west", label="imm")

    # 布局：三列，末列错开以免竖线重叠
    lc.place_columns(c, [["I"], ["S1", "S2"],
                         ["funct", "shamt", "rd", "rt", "rs", "op", "imm"]],
                     x0=120, y0=140, col_gap=180, row_gap=70, stagger={2: 40})

    # 显式连线（网格对齐）：源 → 干线 → 支线
    I = c.find("I").ports()["p"]
    s1 = c.find("S1").ports()
    s2 = c.find("S2").ports()

    wires = []
    # I → 两个拆分器的输入：绕到左侧再水平进入，避免竖线压到分支口
    tap = s1["in"][0] - 40          # 300，位于 Splitter 包围盒左侧
    wires.append(("h", I[0], tap, I[1]))
    wires.append(("v", min(I[1], s2["in"][1]), max(I[1], s2["in"][1]), tap))
    wires.append(("h", tap, s1["in"][0], s1["in"][1]))
    wires.append(("h", tap, s2["in"][0], s2["in"][1]))

    # 六路字段：从分支口向右引到各自输出引脚（每个网络一条水平线 + 一段竖线）
    for i, key in enumerate(["funct", "shamt", "rd", "rt", "rs", "op"]):
        bp = s1[f"b{i}"]
        pp = c.find(key).ports()["p"]
        wires.append(("h", bp[0], pp[0], bp[1]))
        if pp[1] != bp[1]:
            wires.append(("v", min(pp[1], bp[1]), max(pp[1], bp[1]), pp[0]))
    # imm
    bp = s2["b0"]
    pp = c.find("imm").ports()["p"]
    wires.append(("h", bp[0], pp[0], bp[1]))
    if pp[1] != bp[1]:
        wires.append(("v", min(pp[1], bp[1]), max(pp[1], bp[1]), pp[0]))

    c.wires = wires

    c.net("I", ("I", "p"), ("S1", "in"), ("S2", "in"))
    for i, key in enumerate(["funct", "shamt", "rd", "rt", "rs", "op"]):
        c.net(key, ("S1", f"b{i}"), (key, "p"))
    c.net("imm", ("S2", "b0"), ("imm", "p"))
    return c


if __name__ == "__main__":
    c = build_decode()
    problems = lc.validate(c)
    OUT.write_text(lc.emit_project([c], main="Decode"), encoding="utf-8")
    print("wrote", OUT, "| problems:", len(problems))
    tv = pathlib.Path(__file__).resolve().parent / "tv_decode.txt"
    if tv.is_file():
        try:
            result = lc.run_test_vectors("Decode", tv, OUT)
            print(result)
            if not result.ok:
                print(result.output[-1500:])
        except FileNotFoundError as e:
            print("（未找到 Logisim，跳过实跑验证）", e)
