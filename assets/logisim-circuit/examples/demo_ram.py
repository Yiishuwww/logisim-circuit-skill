# -*- coding: utf-8 -*-
"""RAM 读写示例：2 位地址 × 8 位数据（4 字），演示写使能 str、时钟沿写、同步读。

注意（5.0.0 实测）：
  * volatile RAM 上电内容是 U（未知），不是 0；第一步输出用 <DC>；
  * RAM 默认是同步读：换地址后 Dout 要到下一个上升沿才更新。
    顺序向量里“切回 addr0”的那一步仍然看到旧值，再给一个上升沿才变。

运行：
    python examples/demo_ram.py
生成 demo_ram.circ；如果本机找得到 Logisim Evolution，会自动跑
examples/tv_ram.txt 的 6 条顺序向量。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import lc

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path("demo_ram.circ")
TV = HERE / "tv_ram.txt"


def build_ram():
    c = lc.Circuit("RamDemo", main=True)
    c.texts.append((80, 60, "图 1  4 字 × 8 位 RAM（2 位地址）：str=1 且 clk 上升沿写入；同步读，换地址后下一个上升沿更新"))

    def add(name, key, loc, **kw):
        comp = c.add(name, key, **kw)
        comp.loc = loc
        return comp

    add("Pin", "A", (100, 310), width=2, label="A")
    add("Pin", "Din", (100, 390), width=8, label="Din", radix=16)
    add("Pin", "str", (100, 350), label="str")
    add("Pin", "clk", (100, 370), label="clk")
    add("Pin", "Dout", (800, 390), width=8, type="output", facing="west",
        label="Dout", radix=16)
    add("RAM", "M", (400, 300), addrWidth=2, dataWidth=8, label="M")

    c.h(100, 400, 310)
    c.h(100, 400, 350)
    c.h(100, 400, 370)
    c.h(100, 400, 390)
    c.h(640, 800, 390)

    c.net("A", ("A", "p"), ("M", "A"))
    c.net("str", ("str", "p"), ("M", "str"))
    c.net("clk", ("clk", "p"), ("M", "clk"))
    c.net("Din", ("Din", "p"), ("M", "Din"))
    c.net("Dout", ("M", "Dout"), ("Dout", "p"))
    return c


if __name__ == "__main__":
    c = build_ram()
    problems = lc.validate(c)
    OUT.write_text(lc.emit_project([c], main="RamDemo"), encoding="utf-8")
    print("wrote", OUT, "| problems:", len(problems))
    if TV.is_file():
        try:
            result = lc.run_test_vectors("RamDemo", TV, OUT)
            print(result)
            if not result.ok:
                print(result.output[-1500:])
        except FileNotFoundError as e:
            print("（未找到 Logisim，跳过实跑验证）", e)
