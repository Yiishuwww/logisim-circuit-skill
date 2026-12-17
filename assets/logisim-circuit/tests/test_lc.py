# -*- coding: utf-8 -*-
"""lc 的纯 Python 回归测试（不需要 Logisim）。

运行：
    cd assets/logisim-circuit
    python -m unittest discover -s tests -v
"""
import pathlib
import shutil
import sys
import unittest
import uuid
import xml.etree.ElementTree as ET
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import lc  # noqa: E402


class PortGeometryTest(unittest.TestCase):
    """端口坐标是对着 Logisim 5.0.0 的 DumpPorts 输出核验过的。"""

    def check(self, name, loc, attrs, expected):
        got = {(x - loc[0], y - loc[1], w)
               for (x, y, w, _f) in lc.ports(name, loc, attrs).values()}
        self.assertEqual(got, set(expected), name)

    def test_register(self):
        self.check("Register", (100, 100), {"width": 8}, [
            (60, 30, 8), (0, 30, 8), (0, 70, 1), (30, 90, 1), (0, 50, 1)])

    def test_dff(self):
        self.check("D Flip-Flop", (300, 100), {}, [
            (-10, 10, 1), (-10, 50, 1), (50, 10, 1), (50, 50, 1),
            (20, 60, 1), (20, 0, 1)])

    def test_counter(self):
        self.check("Counter", (500, 100), {"width": 8}, [
            (190, 110, 8), (0, 110, 8), (0, 80, 1), (0, 20, 1),
            (0, 30, 1), (0, 50, 1), (0, 70, 1), (190, 50, 1)])
        self.check("Counter", (800, 100), {"width": 16}, [
            (200, 110, 16), (0, 110, 16), (0, 80, 1), (0, 20, 1),
            (0, 30, 1), (0, 50, 1), (0, 70, 1), (200, 50, 1)])

    def test_comparator_shifter(self):
        self.check("Comparator", (1100, 100), {"width": 8}, [
            (-40, -10, 8), (-40, 10, 8), (0, -10, 1), (0, 0, 1), (0, 10, 1)])
        self.check("Shifter", (1300, 100), {"width": 8}, [
            (-40, -10, 8), (-40, 10, 3), (0, 0, 8)])

    def test_rom(self):
        self.check("ROM", (1500, 100), {"addrWidth": 6, "dataWidth": 8}, [
            (0, 10, 6), (240, 60, 8)])
        self.check("ROM", (1500, 100), {"addrWidth": 6, "dataWidth": 1}, [
            (0, 10, 6), (240, 70, 1)])

    def test_decoder(self):
        self.check("Decoder", (400, 200), {"select": 2, "enable": True,
                                           "facing": "east", "selloc": "bl"}, [
            (20, -40, 1), (20, -30, 1), (20, -20, 1), (20, -10, 1),
            (0, 0, 2), (-10, 0, 1)])
        self.check("Decoder", (600, 200), {"select": 2, "enable": True,
                                           "facing": "west", "selloc": "tr"}, [
            (-20, 0, 1), (-20, 10, 1), (-20, 20, 1), (-20, 30, 1),
            (0, 0, 2), (10, 0, 1)])

    def test_arithmetic_extras(self):
        self.check("Subtractor", (200, 200), {"width": 8}, [
            (-40, -10, 8), (-40, 10, 8), (0, 0, 8), (-20, -20, 1), (-20, 20, 1)])
        self.check("Negator", (400, 200), {"width": 8}, [
            (-40, 0, 8), (0, 0, 8)])
        self.check("Multiplier", (600, 200), {"width": 8}, [
            (-40, -10, 8), (-40, 10, 8), (0, 0, 8), (-20, -20, 8), (-20, 20, 8)])
        self.check("Bit Extender", (1000, 200),
                   {"in_width": 8, "out_width": 16, "type": "input"}, [
            (0, 0, 16), (-40, 0, 8), (-20, -20, 1)])

    def test_bitselector_west(self):
        self.check("BitSelector", (600, 300),
                   {"width": 8, "group": 2, "facing": "west", "selloc": "bl"}, [
            (0, 0, 2), (30, 0, 8), (10, -10, 2)])
        self.check("BitSelector", (900, 300),
                   {"width": 8, "group": 2, "facing": "east", "selloc": "tr"}, [
            (0, 0, 2), (-30, 0, 8), (-10, -10, 2)])

    def test_multiplexer_wide_select5(self):
        # 32:1 MUX 的输入从 -160 开始，不是从 -20 开始
        ps = lc.ports("Multiplexer", (1800, 700),
                      {"select": 5, "width": 32})
        self.assertEqual(ps["in0"][:3], (1760, 540, 32))
        self.assertEqual(ps["in31"][:3], (1760, 850, 32))
        self.assertEqual(ps["sel"][:3], (1780, 860, 5))
        self.assertEqual(ps["out"][:3], (1800, 700, 32))
        self.assertEqual(lc.bounds("Multiplexer", (1800, 700),
                                   {"select": 5, "width": 32}),
                         (1760, 530, 1800, 870))

    def test_multiplexer_select3(self):
        ps = lc.ports("Multiplexer", (1100, 300), {"select": 3, "width": 32})
        self.assertEqual(ps["in0"][:3], (1060, 260, 32))
        self.assertEqual(ps["in7"][:3], (1060, 330, 32))
        self.assertEqual(ps["sel"][:3], (1080, 340, 3))
        self.assertEqual(lc.bounds("Multiplexer", (1100, 300),
                                   {"select": 3, "width": 32}),
                         (1060, 250, 1100, 350))

    def test_ram_has_oe(self):
        ps = lc.ports("RAM", (600, 100), {"addrWidth": 5, "dataWidth": 8})
        self.assertIn("OE", ps)
        self.assertEqual(ps["OE"][:3], (600, 160, 1))


class SplitterTest(unittest.TestCase):
    def test_default_distribution_matches_logisim(self):
        # fanout=2, incoming=8 时 Logisim 默认是 4/4，而不是 1/7
        self.assertEqual(lc.splitter_bits({"fanout": 2, "incoming": 8}),
                         [0, 0, 0, 0, 1, 1, 1, 1])
        widths = [b[2] for b in lc.splitter_branches({"fanout": 2, "incoming": 8})]
        self.assertEqual(widths, [4, 4])

    def test_spacing_and_west(self):
        br = lc.splitter_branches({"fanout": 2, "incoming": 8, "facing": "west",
                                   "spacing": 2})
        self.assertEqual(br, [(-20, 10, 4), (-20, 30, 4)])

    def test_none_drops_bits(self):
        bits = lc.splitter_bits({"fanout": 1, "incoming": 4,
                                 "bit0": 0, "bit1": 0, "bit2": "none", "bit3": "none"})
        self.assertEqual(bits, [0, 0, -1, -1])


def _valid_circuit():
    c = lc.Circuit("T")
    c.add("Pin", "A", width=8)
    c.add("Pin", "B", width=8)
    c.find("A").loc = (100, 100)
    c.find("B").loc = (400, 100)
    c.h(100, 400, 100)
    c.net("n", ("A", "p"), ("B", "p"))
    return c


class ValidateTest(unittest.TestCase):
    def test_valid(self):
        rep = lc.validate_report(_valid_circuit())
        self.assertEqual(rep.problems, [])

    def test_disconnected(self):
        c = _valid_circuit()
        c.wires = []
        c.h(100, 250, 100)
        c.h(300, 400, 100)
        rep = lc.validate_report(c)
        self.assertTrue(any("未连通" in p for p in rep.problems), rep.problems)

    def test_short(self):
        c = _valid_circuit()
        c.add("Pin", "C", width=8)
        c.find("C").loc = (250, 200)
        c.v(100, 200, 250)
        c.net("n2", ("C", "p"), ("A", "p"))
        rep = lc.validate_report(c)
        self.assertTrue(any("短接" in p for p in rep.problems), rep.problems)

    def test_wire_through_port(self):
        c = _valid_circuit()
        c.h(50, 450, 100)  # 穿过 B.p 的内部
        c.net("n2", ("B", "p"), ("A", "p"))
        rep = lc.validate_report(c)
        self.assertTrue(any("线穿过端口" in p for p in rep.problems), rep.problems)

    def test_collinear_overlap(self):
        c = _valid_circuit()
        c.h(200, 300, 100)   # 与已有线段正长度重叠
        rep = lc.validate_report(c)
        self.assertTrue(any("线段重叠" in p for p in rep.problems), rep.problems)

    def test_tunnel_connects_and_width_mismatch(self):
        c = lc.Circuit("Tun")
        for key, loc in [("A", (100, 100)), ("B", (500, 100))]:
            c.add("Pin", key, width=8)
            c.find(key).loc = loc
        c.add("Tunnel", "T1", label="T", width=8)
        c.find("T1").loc = (200, 100)
        c.add("Tunnel", "T2", label="T", width=8)
        c.find("T2").loc = (400, 100)
        c.h(100, 200, 100)
        c.h(400, 500, 100)
        c.net("n", ("A", "p"), ("T1", "p"), ("T2", "p"), ("B", "p"))
        self.assertEqual(lc.validate_report(c).problems, [])
        c.find("T2").attrs["width"] = 4
        rep = lc.validate_report(c)
        self.assertTrue(any("位宽不一致" in p for p in rep.problems), rep.problems)


class EmitTest(unittest.TestCase):
    def test_emit_is_well_formed_xml(self):
        c = _valid_circuit()
        text = lc.emit_project([c], main="T")
        root = ET.fromstring(text)
        self.assertEqual(root.tag, "project")
        self.assertEqual([e.tag for e in root].count("circuit"), 1)

    def test_rom_contents_helper(self):
        s = lc.rom_contents([0x11, 0x22], 2, 8)
        self.assertEqual(s, "addr/data: 2 8\n11 22")
        s = lc.rom_contents([0xDEADBEEF], 1, 32)
        self.assertEqual(s, "addr/data: 1 32\ndeadbeef")

    def test_rom_contents_keeps_newline(self):
        c = lc.Circuit("Rom", main=True)
        c.add("ROM", "R", addrWidth=2, dataWidth=8,
              contents="addr/data: 2 8\n11 22 33 44")
        c.find("R").loc = (100, 100)
        root = ET.fromstring(lc.emit_project([c], main="Rom"))
        attrs = {a.get("name"): a.get("val")
                 for a in root.find("circuit").find("comp").findall("a")}
        self.assertIn("\n", attrs["contents"])
        self.assertIn("11 22", attrs["contents"])

    def test_place_columns_no_overlap(self):
        c = lc.Circuit("P")
        for key, name, attrs in [
                ("A", "Pin", {"width": 8}),
                ("B", "Comparator", {"width": 8}),
                ("C", "Shifter", {"width": 8}),
                ("D", "Register", {"width": 8}),
                ("E", "D Flip-Flop", {}),
                ("F", "Counter", {"width": 8})]:
            c.add(name, key, **attrs)
        lc.place_columns(c, [["A"], ["B"], ["C"], ["D"], ["E"], ["F"]],
                         x0=100, y0=100, col_gap=120)
        rep = lc.validate_report(c, connectivity=False)
        self.assertFalse(any("重叠" in p for p in rep.problems), rep.problems)
        for comp in c.comps:
            self.assertEqual(comp.loc[0] % lc.GRID, 0, comp.key)
            self.assertEqual(comp.loc[1] % lc.GRID, 0, comp.key)


def _adder_block():
    child = lc.Circuit("AdderBlock")
    child.add("Pin", "A", width=8, label="A")
    child.find("A").loc = (100, 100)
    child.add("Pin", "B", width=8, label="B")
    child.find("B").loc = (100, 140)
    child.add("Pin", "S", width=8, type="output", facing="west", label="S")
    child.find("S").loc = (500, 120)
    app = child.set_appearance(anchor=(0, 0))
    app.rect(0, 0, 180, 80, fill="#ffe599", stroke="#000000", stroke_width=2)
    app.text(90, 40, "Adder8", size=18, bold=True)
    app.port("A", 0, 20)
    app.port("B", 0, 40)
    app.port("S", 180, 30)
    return child


def _top_with(child):
    top = lc.Circuit("Top", main=True)
    top.add("Pin", "A", width=8, label="A")
    top.find("A").loc = (100, 220)
    top.add("Pin", "B", width=8, label="B")
    top.find("B").loc = (100, 240)
    top.add("Pin", "S", width=8, type="output", facing="west", label="S")
    top.find("S").loc = (750, 230)
    top.add_subcircuit("U1", child)
    top.find("U1").loc = (400, 200)
    top.h(100, 400, 220)
    top.h(100, 400, 240)
    top.h(580, 750, 230)
    top.net("A", ("A", "p"), ("U1", "A"))
    top.net("B", ("B", "p"), ("U1", "B"))
    top.net("S", ("U1", "S"), ("S", "p"))
    return top


class CustomAppearanceTest(unittest.TestCase):
    def test_subcircuit_ports_and_bounds(self):
        child = _adder_block()
        top = _top_with(child)
        u1 = top.find("U1")
        ps = u1.ports()
        self.assertEqual(ps["A"][:3], (400, 220, 8))
        self.assertEqual(ps["B"][:3], (400, 240, 8))
        self.assertEqual(ps["S"][:3], (580, 230, 8))
        self.assertEqual(u1.bbox(), (400, 200, 580, 280))
        self.assertEqual(lc.validate_report(top).problems, [])

    def test_emit_custom_appearance_xml(self):
        child = _adder_block()
        top = _top_with(child)
        root = ET.fromstring(lc.emit_project([top, child], main="Top"))
        circuits = {c.get("name"): c for c in root.findall("circuit")}
        self.assertEqual(set(circuits), {"Top", "AdderBlock"})
        # 父电路里的实例：无 lib 属性，name 是子电路名
        comp = [c for c in circuits["Top"].findall("comp") if c.get("name") == "AdderBlock"][0]
        self.assertIsNone(comp.get("lib"))
        self.assertEqual(comp.get("loc"), "(400,200)")
        # 子电路 appearance 必须为 custom，并带 <appear>
        child_el = circuits["AdderBlock"]
        attrs = {a.get("name"): a.get("val") for a in child_el.findall("a")}
        self.assertEqual(attrs.get("appearance"), "custom")
        appear = child_el.find("appear")
        self.assertIsNotNone(appear)
        self.assertEqual(len(appear.findall("rect")), 1)
        self.assertEqual(len(appear.findall("text")), 1)
        self.assertEqual(len(appear.findall("circ-port")), 3)
        self.assertIsNotNone(appear.find("circ-anchor"))
        port_s = [p for p in appear.findall("circ-port") if p.get("dir") == "out"][0]
        self.assertEqual(port_s.get("pin"), "500,120")
        self.assertEqual(port_s.get("x"), "180")

    def test_missing_exposed_pin_is_reported(self):
        child = _adder_block()
        child.appearance.ports = [p for p in child.appearance.ports if p.pin != "B"]
        top = _top_with(child)
        rep = lc.validate_report(top)
        self.assertTrue(any("未在外观中暴露" in p for p in rep.problems), rep.problems)

    def test_wrong_port_direction_is_reported(self):
        child = _adder_block()
        for p in child.appearance.ports:
            if p.pin == "S":
                p.dir = "in"
        top = _top_with(child)
        rep = lc.validate_report(top)
        self.assertTrue(any("dir=in" in p for p in rep.problems), rep.problems)

    def test_box_appearance_helper(self):
        child = _adder_block()
        child.appearance = None
        app = lc.box_appearance(child, title="Adder8", fill="yellow", width=180)
        self.assertEqual(child.appearance, app)
        self.assertEqual(len(app.ports), 3)
        top = _top_with(child)
        u1 = top.find("U1")
        # 输入在左、输出在右；端口是 10 的倍数
        for p in app.ports:
            self.assertEqual(p.x % 10, 0)
            self.assertEqual(p.y % 10, 0)
        self.assertNotEqual(u1.ports()["S"][0], u1.ports()["A"][0])
        self.assertEqual(lc.validate_report(top).problems, [])

    def test_extra_shapes_serialize(self):
        child = _adder_block()
        app = child.appearance
        app.line(0, 0, 180, 0, stroke="blue", stroke_width=2)
        app.ellipse(20, 60, 8, 8, fill="red", stroke="black")
        app.polygon([(140, 50), (160, 60), (140, 70)], fill="green")
        app.polyline([(10, 70), (30, 70)], stroke="#123456")
        root = ET.fromstring(lc.emit_project([_top_with(child), child], main="Top"))
        appear = root.findall("circuit")[1].find("appear")
        for tag in ("ellipse", "polygon", "polyline", "rect", "text"):
            self.assertIsNotNone(appear.find(tag), tag)
        # Logisim 5.0.0 的 <line> 在自定义外观绘制时会 NPE，本库用 <polyline> 代替
        self.assertIsNone(appear.find("line"))
        lines = [p for p in appear.findall("polyline") if p.get("stroke") == "#0000ff"]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].get("stroke-width"), "2")

    def test_missing_child_in_project(self):
        child = _adder_block()
        top = _top_with(child)
        with self.assertRaises(ValueError):
            lc.emit_project([top], main="Top")


class RenderPathTest(unittest.TestCase):
    def test_unusable_stdout_path_falls_back_to_written_png(self):
        """stdout 路径乱码（如 Windows Java 本地编码）时仍返回实际写出的 PNG。"""
        import lc.render as render_mod

        # 临时目录放在源码树内，避开部分 Windows 沙箱对 TEMP 的写入限制。
        root = (pathlib.Path(__file__).resolve().parent /
                f".render_test_{uuid.uuid4().hex}")
        root.mkdir()
        self.addCleanup(shutil.rmtree, root, True)
        circ = root / "test.circ"
        circ.write_text("<project/>", encoding="utf-8")
        out = root / "shots"
        png = out / "Top.png"

        def fake_run(cmd, **kwargs):
            out.mkdir(parents=True, exist_ok=True)
            png.write_bytes(b"\x89PNG\r\n\x1a\n")
            return mock.Mock(returncode=0, stdout="rendered Top -> C:\\乱码\\Top.png\n")

        with mock.patch.object(render_mod, "find_logisim_jar", return_value=root / "x.jar"), \
                mock.patch.object(render_mod, "find_java", return_value="java"), \
                mock.patch.object(render_mod.subprocess, "run", side_effect=fake_run):
            paths = lc.render_project(circ, out, java="java", jar="x.jar")
        self.assertEqual(paths, [png])


if __name__ == "__main__":
    unittest.main()
