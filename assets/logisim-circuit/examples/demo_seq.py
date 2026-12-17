# -*- coding: utf-8 -*-
"""时序示例：D 触发器 + 4 位计数器，时钟通过同名 Tunnel 分发。

覆盖的新元件：D Flip-Flop, Counter, Tunnel, Constant。
演示：
  * DFF 的 D/Q/R 端口和 Counter 的 clk/clr/ld/ud/en/D/Q 端口；
  * 用两个同名 Tunnel（label="CLK"）把时钟送到不同位置，不必拉长线；
  * test-vector 的 <set>/<seq> 顺序测试（8 步，含异步清零）。

Counter 的 UD=1 表示加计数，EN=1 使能，LD=0 不加载，D=0 只是占位。

运行：
    python examples/demo_seq.py
生成 demo_seq.circ；如果本机找得到 Logisim Evolution，会自动跑
examples/tv_seq.txt 的 8 条顺序向量。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import lc

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path("demo_seq.circ")
TV = HERE / "tv_seq.txt"


def build_seq():
    c = lc.Circuit("SeqDemo", main=True)
    c.texts.append((80, 30, "图 1  D 触发器 + 4 位计数器：clk 经同名 Tunnel 分发，clr 异步清零"))

    def add(name, key, loc, **kw):
        comp = c.add(name, key, **kw)
        comp.loc = loc
        return comp

    # ---- 引脚 ----
    add("Pin", "D", (100, 100), label="D")
    add("Pin", "clr", (100, 140), label="clr")
    add("Pin", "clk", (100, 180), label="clk")
    add("Pin", "FQ", (450, 110), type="output", facing="west", label="FQ")
    add("Pin", "CQ", (800, 410), width=4, type="output", facing="west",
        label="CQ", radix=16)

    # ---- 时序元件 ----
    add("D Flip-Flop", "F", (300, 100), label="F")
    add("Counter", "C", (500, 300), width=4, label="C")

    # 时钟分发：T1 接输入，T2 接 DFF / Counter；同名 label 在 Logisim 里自动相连
    add("Tunnel", "T1", (240, 180), label="CLK", width=1)
    add("Tunnel", "T2", (260, 150), label="CLK", width=1, facing="east")

    # Counter 的固定控制输入
    add("Constant", "KLD", (400, 330), width=1, value=0)   # 不加载
    add("Constant", "KUD", (400, 350), width=1, value=1)   # 加计数
    add("Constant", "KEN", (400, 370), width=1, value=1)   # 使能
    add("Constant", "KD", (400, 410), width=4, value=0)    # 加载数据占位

    # ---- 连线 ----
    c.h(100, 240, 180)                    # clk -> T1
    c.h(260, 290, 150)                    # T2 -> DFF clk
    c.v(150, 380, 260)                    # T2 -> Counter clk
    c.h(260, 500, 380)
    c.h(100, 270, 100)                    # D -> DFF D
    c.v(100, 110, 270)
    c.h(270, 290, 110)
    c.h(100, 270, 140)                    # clr -> DFF R
    c.v(140, 160, 270)
    c.h(270, 320, 160)
    c.v(160, 320, 270)                    # clr -> Counter clr
    c.h(270, 500, 320)
    c.h(400, 500, 330)                    # 常量 -> Counter ld/ud/en/D
    c.h(400, 500, 350)
    c.h(400, 500, 370)
    c.h(400, 500, 410)
    c.h(350, 450, 110)                    # DFF Q -> FQ
    c.h(690, 800, 410)                    # Counter Q -> CQ

    # ---- 网络声明 ----
    c.net("D", ("D", "p"), ("F", "D"))
    c.net("clr", ("clr", "p"), ("F", "R"), ("C", "clr"))
    # 一条 net 可以横跨两个 Tunnel：连通性检查会按 label 把它们并起来
    c.net("clk", ("clk", "p"), ("T1", "p"), ("T2", "p"), ("F", "clk"), ("C", "clk"))
    c.net("ld0", ("KLD", "out"), ("C", "ld"))
    c.net("ud1", ("KUD", "out"), ("C", "ud"))
    c.net("en1", ("KEN", "out"), ("C", "en"))
    c.net("D0", ("KD", "out"), ("C", "D"))
    c.net("FQ", ("F", "Q"), ("FQ", "p"))
    c.net("CQ", ("C", "Q"), ("CQ", "p"))
    return c


if __name__ == "__main__":
    c = build_seq()
    problems = lc.validate(c)
    OUT.write_text(lc.emit_project([c], main="SeqDemo"), encoding="utf-8")
    print("wrote", OUT, "| problems:", len(problems))
    if TV.is_file():
        try:
            result = lc.run_test_vectors("SeqDemo", TV, OUT)
            print(result)
            if not result.ok:
                print(result.output[-1500:])
        except FileNotFoundError as e:
            print("（未找到 Logisim，跳过实跑验证）", e)
