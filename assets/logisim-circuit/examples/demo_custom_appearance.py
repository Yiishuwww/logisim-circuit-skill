# -*- coding: utf-8 -*-
"""自定义外观 + 子电路黑盒示例。

子电路 `AdderBlock` 内部是普通的 8 位 Adder；在父电路 `Top` 里它显示为
一个黄色方块（自定义 <appear> 外观），只露出 A/B/S 三个端口。

这正是 Logisim 里手画 "Edit Circuit Appearance" 的效果：
  <circuit name="AdderBlock">
    <a name="appearance" val="custom"/>
    <appear>
      <rect x="0" y="0" width="180" height="80" fill="#ffe599" stroke="#000000" stroke-width="2"/>
      <text ...>Adder8</text>
      <circ-anchor facing="east" x="0" y="0"/>
      <circ-port dir="in" pin="100,100" x="0" y="20"/>
      ...
    </appear>
    ...

父电路实例化时是无 lib 属性的 `<comp loc="..." name="AdderBlock">`。

运行：
    python examples/demo_custom_appearance.py
生成 demo_custom_appearance.circ；如果本机找得到 Logisim Evolution，
会自动跑 examples/tv_custom.txt 的 4 条测试向量，并尝试导出 PNG。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import lc

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path("demo_custom_appearance.circ")
TV = HERE / "tv_custom.txt"
PNG_DIR = pathlib.Path("demo_custom_appearance_png")


def build_adder_block():
    """内部电路：普通的 8 位加法器（Pin + Adder）。"""
    child = lc.Circuit("AdderBlock")
    for key, loc, attrs in [
            ("A", (100, 100), dict(width=8, label="A")),
            ("B", (100, 140), dict(width=8, label="B"))]:
        child.add("Pin", key, **attrs)
        child.find(key).loc = loc
    child.add("Pin", "S", width=8, type="output", facing="west", label="S")
    child.find("S").loc = (500, 120)
    child.add("Adder", "ADD", width=8)
    child.find("ADD").loc = (300, 120)

    child.h(100, 230, 100)
    child.v(100, 110, 230)
    child.h(230, 260, 110)
    child.h(100, 230, 140)
    child.v(130, 140, 230)
    child.h(230, 260, 130)
    child.h(300, 500, 120)

    child.net("A", ("A", "p"), ("ADD", "A"))
    child.net("B", ("B", "p"), ("ADD", "B"))
    child.net("S", ("ADD", "S"), ("S", "p"))

    # 自定义外观：坐标是外观画布坐标；子电路实例的端口偏移 = 端口坐标 - anchor
    app = child.set_appearance(anchor=(0, 0))
    app.rect(0, 0, 180, 80, fill="#ffe599", stroke="#000000", stroke_width=2)
    app.text(90, 32, "Adder8", size=18, bold=True)
    app.text(90, 56, "8 位加法器", size=12, fill="#333333")
    app.port("A", 0, 20)
    app.port("B", 0, 40)
    app.port("S", 180, 30)
    return child


def build_top(child):
    """父电路：只看到 AdderBlock 黑盒，看不到里面的 Adder。"""
    c = lc.Circuit("Top", main=True)
    c.texts.append((100, 160, "图 1  带自定义外观的 8 位加法器子电路（黑盒）"))

    c.add("Pin", "A", width=8, label="A", radix=16)
    c.find("A").loc = (100, 220)
    c.add("Pin", "B", width=8, label="B", radix=16)
    c.find("B").loc = (100, 240)
    c.add("Pin", "S", width=8, type="output", facing="west", label="S", radix=16)
    c.find("S").loc = (750, 230)

    c.add_subcircuit("U1", child)
    c.find("U1").loc = (400, 200)

    c.h(100, 400, 220)
    c.h(100, 400, 240)
    c.h(580, 750, 230)
    c.net("A", ("A", "p"), ("U1", "A"))
    c.net("B", ("B", "p"), ("U1", "B"))
    c.net("S", ("U1", "S"), ("S", "p"))
    return c


if __name__ == "__main__":
    child = build_adder_block()
    top = build_top(child)
    p1 = lc.validate(child)
    p2 = lc.validate(top)
    OUT.write_text(lc.emit_project([top, child], main="Top"), encoding="utf-8")
    print("wrote", OUT, "| problems:", len(p1) + len(p2))
    if TV.is_file():
        try:
            result = lc.run_test_vectors("Top", TV, OUT)
            print(result)
            if not result.ok:
                print(result.output[-1500:])
            try:
                pngs = lc.render_project(OUT, PNG_DIR, scale=2.0)
                print("PNG:", ", ".join(str(p) for p in pngs))
            except Exception as e:  # 渲染失败不影响验证结果
                print("（PNG 导出跳过）", e)
        except FileNotFoundError as e:
            print("（未找到 Logisim，跳过实跑验证）", e)
