# -*- coding: utf-8 -*-
"""把 Circuit 输出为 .circ，并做连接性校验。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .core import (Circuit, Comp, splitter_bits, normalize_selloc,
                   subcircuit_port_defs, GRID)

LIB = {
    "Wiring": 0,
    "Gates": 1,
    "Plexers": 2,
    "Arithmetic": 3,
    "Memory": 5,
    "Base": 9,
}

TOOL_LIB = {
    "Pin": "Wiring", "Splitter": "Wiring", "Clock": "Wiring", "Constant": "Wiring",
    "Tunnel": "Wiring", "Bit Extender": "Wiring",
    "AND Gate": "Gates", "OR Gate": "Gates", "XOR Gate": "Gates",
    "NAND Gate": "Gates", "NOR Gate": "Gates", "NOT Gate": "Gates",
    "Multiplexer": "Plexers", "Decoder": "Plexers", "Priority Encoder": "Plexers",
    "BitSelector": "Plexers",
    "Adder": "Arithmetic", "Subtractor": "Arithmetic", "Negator": "Arithmetic",
    "Multiplier": "Arithmetic", "Comparator": "Arithmetic", "Shifter": "Arithmetic",
    "RAM": "Memory", "ROM": "Memory", "Register": "Memory",
    "D Flip-Flop": "Memory", "Counter": "Memory",
    "Text": "Base",
}

# 这些元件的端口位置取决于 appearance=logisim_evolution
EVOLUTION_APPEARANCE = {
    "Register", "D Flip-Flop", "Counter", "RAM", "ROM",
}

HEADER = '''<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<project source="5.0.0" version="1.0">
  This file is intended to be loaded by Logisim-evolution v5.0.0(https://github.com/logisim-evolution/).

  <lib desc="#Wiring" name="0">
    <tool name="Pin">
      <a name="appearance" val="classic"/>
    </tool>
  </lib>
  <lib desc="#Gates" name="1"/>
  <lib desc="#Plexers" name="2"/>
  <lib desc="#Arithmetic" name="3"/>
  <lib desc="#Memory" name="5"/>
  <lib desc="#Base" name="9"/>
  <main name="{main}"/>
  <options>
    <a name="gateUndefined" val="ignore"/>
    <a name="simlimit" val="1000"/>
    <a name="simrand" val="0"/>
  </options>
</project>
'''


def xesc(v):
    s = (str(v).replace("&", "&amp;").replace("<", "&lt;")
         .replace(">", "&gt;").replace('"', "&quot;"))
    # XML 属性里的换行会被规范成空格；用字符引用保留（ROM contents 需要）
    return s.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "&#10;")


def _attr_val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return xesc(v)


def _coord(v):
    try:
        iv = int(v)
    except (TypeError, ValueError):
        raise ValueError(f"坐标必须是整数：{v!r}")
    if iv != v:
        raise ValueError(f"坐标必须是整数：{v!r}")
    return iv


def _emit_comp(c: Comp) -> str:
    if c.name == "Subcircuit":
        if c.circuit is None:
            raise ValueError(f"Subcircuit {c.key} 没有引用子电路")
        if c.loc is None:
            raise ValueError(f"元件 {c.key} 尚未布局（loc 为空）")
        lx, ly = _coord(c.loc[0]), _coord(c.loc[1])
        attrs = dict(c.attrs)
        out = [f'    <comp loc="({lx},{ly})" name="{xesc(c.circuit.name)}">']
        for k, v in attrs.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(k)):
                raise ValueError(f"元件 {c.key} 的属性名不合法：{k!r}")
            out.append(f'      <a name="{k}" val="{_attr_val(v)}"/>')
        out.append('    </comp>')
        return "\n".join(out)
    if c.name not in TOOL_LIB:
        raise ValueError(f"未支持的元件 {c.name}")
    if c.loc is None:
        raise ValueError(f"元件 {c.key} 尚未布局（loc 为空）")
    lx, ly = _coord(c.loc[0]), _coord(c.loc[1])
    lib = LIB[TOOL_LIB[c.name]]
    attrs = dict(c.attrs)
    if c.name in EVOLUTION_APPEARANCE:
        attrs.setdefault("appearance", "logisim_evolution")
    if c.name == "Pin":
        attrs.setdefault("appearance", "NewPins")
    if c.name == "RAM":
        attrs.setdefault("databus", "bibus")
    if c.name == "Splitter":
        # 显式写出所有位分配，避免依赖 Logisim 的默认分布
        try:
            bits = splitter_bits(attrs)
            for i, b in enumerate(bits):
                attrs.setdefault(f"bit{i}", "none" if b < 0 else b)
        except ValueError:
            pass  # 交给 validate() 报错
    if c.name == "Decoder":
        attrs.setdefault("enable", True)
    if c.name in ("Decoder", "BitSelector"):
        if "selectLoc" in attrs:
            attrs["selloc"] = attrs.pop("selectLoc")
        if "selloc" in attrs:
            attrs["selloc"] = normalize_selloc(attrs)
    if c.name == "BitSelector":
        # select 由 Logisim 根据 width/group 自动推导，不作为用户属性写出
        attrs.pop("select", None)

    out = [f'    <comp lib="{lib}" loc="({lx},{ly})" name="{c.name}">']
    for k, v in attrs.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(k)):
            raise ValueError(f"元件 {c.key} 的属性名不合法：{k!r}")
        out.append(f'      <a name="{k}" val="{_attr_val(v)}"/>')
    out.append('    </comp>')
    return "\n".join(out)


def _paint(fill, stroke, stroke_width=1):
    parts = [f'fill="{fill if fill else "none"}"',
             f'stroke="{stroke if stroke else "none"}"']
    if stroke and stroke_width and int(stroke_width) != 1:
        parts.append(f'stroke-width="{int(stroke_width)}"')
    return parts


def _shape_xml(shape) -> str:
    a = shape.attrs
    if shape.kind == "rect":
        parts = [f'x="{a["x"]}"', f'y="{a["y"]}"',
                 f'width="{a["width"]}"', f'height="{a["height"]}"']
        if a.get("rx"):
            parts += [f'rx="{a["rx"]}"', f'ry="{a.get("ry", a["rx"])}"']
        parts += _paint(a.get("fill"), a.get("stroke"), a.get("stroke_width", 1))
        return "<rect " + " ".join(parts) + "/>"
    if shape.kind == "ellipse":
        parts = [f'cx="{a["cx"]}"', f'cy="{a["cy"]}"',
                 f'rx="{a["rx"]}"', f'ry="{a["ry"]}"']
        parts += _paint(a.get("fill"), a.get("stroke"), a.get("stroke_width", 1))
        return "<ellipse " + " ".join(parts) + "/>"
    if shape.kind == "line":
        # Logisim 5.0.0 的 Line.paint 在自定义外观里以 gesture=null 调用会 NPE，
        # 因此输出等价的 <polyline>，渲染更安全。
        parts = [f'points="{a["x1"]},{a["y1"]} {a["x2"]},{a["y2"]}"',
                 f'stroke="{a.get("stroke") or "#000000"}"', 'fill="none"']
        if int(a.get("stroke_width", 1)) != 1:
            parts.append(f'stroke-width="{int(a["stroke_width"])}"')
        return "<polyline " + " ".join(parts) + "/>"
    if shape.kind in ("polygon", "polyline"):
        pts = " ".join(f"{x},{y}" for x, y in a["points"])
        parts = [f'points="{pts}"']
        if shape.kind == "polygon":
            parts += _paint(a.get("fill"), a.get("stroke"), a.get("stroke_width", 1))
        else:
            parts += [f'stroke="{a.get("stroke") or "#000000"}"', 'fill="none"']
            if int(a.get("stroke_width", 1)) != 1:
                parts.append(f'stroke-width="{int(a["stroke_width"])}"')
        return f"<{shape.kind} " + " ".join(parts) + "/>"
    if shape.kind == "text":
        text_anchor = {"start": "start", "middle": "middle", "end": "end"}[a["halign"]]
        baseline = {"top": "top", "middle": "central", "bottom": "bottom"}[a["valign"]]
        parts = [f'x="{a["x"]}"', f'y="{a["y"]}"',
                 f'fill="{a["fill"]}"', f'font-family="{xesc(a["font_family"])}"',
                 f'font-size="{a["font_size"]}"']
        if a.get("bold"):
            parts.append('font-weight="bold"')
        if a.get("italic"):
            parts.append('font-style="italic"')
        parts.append(f'text-anchor="{text_anchor}"')
        parts.append(f'dominant-baseline="{baseline}"')
        return "<text " + " ".join(parts) + ">" + xesc(a["text"]) + "</text>"
    raise ValueError(f"未知外观形状：{shape.kind}")


def _emit_appearance(circuit: Circuit) -> str:
    app = circuit.appearance
    defs = subcircuit_port_defs(circuit)
    pins = {c.key: c for c in circuit.comps if c.name == "Pin"}
    ax, ay = app.anchor
    out = ["    <appear>"]
    for shape in app.shapes:
        out.append("      " + _shape_xml(shape))
    out.append(f'      <circ-anchor facing="{app.facing}" x="{ax}" y="{ay}"/>')
    for d in defs:
        pin = pins[d["pin"]]
        px, py = _coord(pin.loc[0]), _coord(pin.loc[1])
        out.append(f'      <circ-port dir="{d["dir"]}" pin="{px},{py}" '
                   f'x="{d["x"]}" y="{d["y"]}"/>')
    out.append("    </appear>")
    return "\n".join(out)


def emit(circuit: Circuit) -> str:
    name = xesc(circuit.name)
    custom = getattr(circuit, "appearance", None) is not None
    out = [f'  <circuit name="{name}">',
           f'    <a name="appearance" val="{"custom" if custom else "logisim_evolution"}"/>',
           f'    <a name="circuit" val="{name}"/>',
           '    <a name="circuitnamedboxfixedsize" val="true"/>',
           '    <a name="simulationFrequency" val="1.0"/>']
    if custom:
        out.append(_emit_appearance(circuit))
    for c in circuit.comps:
        out.append(_emit_comp(c))
    for t in circuit.texts:
        if isinstance(t, dict):
            x, y = t["x"], t["y"]
            text = t.get("text", "")
            font = t.get("font", "SansSerif plain 16")
        else:
            x, y, text = t[:3]
            font = t[3] if len(t) > 3 else "SansSerif plain 16"
        out.append(f'    <comp lib="9" loc="({_coord(x)},{_coord(y)})" name="Text">')
        out.append(f'      <a name="text" val="{xesc(text)}"/>')
        out.append(f'      <a name="font" val="{xesc(font)}"/>')
        out.append('    </comp>')
    for seg in circuit.wires:
        kind, lo, hi, fixed = seg[:4]
        lo, hi, fixed = _coord(lo), _coord(hi), _coord(fixed)
        if kind == "h":
            out.append(f'    <wire from="({lo},{fixed})" to="({hi},{fixed})"/>')
        elif kind == "v":
            out.append(f'    <wire from="({fixed},{lo})" to="({fixed},{hi})"/>')
        else:
            raise ValueError(f"线段方向只能是 'h'/'v'：{seg!r}")
    out.append('  </circuit>')
    return "\n".join(out)


def emit_project(circuits, main=None):
    circuits = list(circuits)
    if not circuits:
        raise ValueError("emit_project 需要至少一个电路")
    names = [c.name for c in circuits]
    if len(set(names)) != len(names):
        raise ValueError("电路名重复：" + ", ".join(sorted({n for n in names if names.count(n) > 1})))
    main = main or circuits[0].name
    if main not in names:
        raise ValueError(f"main='{main}' 不在电路列表中：{names}")
    name_set = set(names)
    for c in circuits:
        for comp in c.comps:
            if comp.name == "Subcircuit":
                if comp.circuit is None:
                    raise ValueError(f"{c.name}.{comp.key}: Subcircuit 没有引用子电路")
                if comp.circuit.name not in name_set:
                    raise ValueError(
                        f"{c.name}.{comp.key}: 子电路 {comp.circuit.name!r} 不在 emit_project 的电路列表中")
    body = "\n".join(emit(c) for c in circuits)
    head = HEADER.replace("{main}", xesc(main))
    head = head.replace("</project>\n", "")
    return head + body + "\n</project>\n"


# ---------------------------------------------------------------- 几何辅助
def _seg(seg):
    return (seg[0], seg[1], seg[2], seg[3])


def _point_on_seg(p, seg):
    kind, lo, hi, fixed = seg[:4]
    x, y = p
    if kind == "h":
        return y == fixed and lo <= x <= hi
    return x == fixed and lo <= y <= hi


def _seg_connects(a, b):
    """两条线段在 Logisim 中是否电气连接。

    - 共线且区间重叠/相接：连接。
    - 垂直相交：交点是任一線段的端点时连接（T 型接点）；
      两段都在内部交叉则不连接。
    """
    a, b = _seg(a), _seg(b)
    if a[0] == b[0]:
        if a[3] != b[3]:
            return False
        return not (a[2] < b[1] or b[2] < a[1])
    if a[0] == "h":
        h, v = a, b
    else:
        h, v = b, a
    ix, iy = v[3], h[3]
    if not (h[1] <= ix <= h[2] and v[1] <= iy <= v[2]):
        return False
    return ix in (h[1], h[2]) or iy in (v[1], v[2])


class _UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


@dataclass
class ValidationReport:
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self):
        return not self.problems


def validate_report(circuit: Circuit, connectivity=True, unused_ports=False) -> ValidationReport:
    """检查元件重叠、位宽、悬空、短路、连通性；返回 problems/warnings。"""
    rep = ValidationReport()
    problems = rep.problems
    warnings = rep.warnings

    if not circuit.comps:
        problems.append("电路没有任何元件")
        return rep

    # 0) 重复 key（绕过 Circuit.add 直接构造时兜底）
    seen = set()
    for c in circuit.comps:
        if c.key in seen:
            problems.append(f"元件 key 重复: {c.key}")
        seen.add(c.key)

    # 1) 元件包围盒重叠
    boxes = []
    for c in circuit.comps:
        if c.name == "Text":
            continue
        try:
            boxes.append((c.key, c.bbox()))
        except ValueError as e:
            problems.append(str(e))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i][1], boxes[j][1]
            if not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]):
                problems.append(f"元件重叠: {boxes[i][0]} 与 {boxes[j][0]}")

    # 2) 端口表（声明网络的端口）
    all_ports = []        # 该元件所有端口
    port_comps = []       # (component, ports dict)
    unsupported = set()
    for c in circuit.comps:
        if c.name == "Text":
            continue
        try:
            ps = c.ports()
        except ValueError as e:
            if c.key not in unsupported:
                problems.append(f"元件 {c.key} 几何不支持: {e}")
                unsupported.add(c.key)
            continue
        port_comps.append((c, ps))
        for pname, (px, py, w, _f) in ps.items():
            all_ports.append((c.key, pname, px, py, w))

    port_list = []        # (net, key, pname, x, y, width, facing)
    for net in circuit.nets:
        if not net.terms:
            warnings.append(f"网络 {net.name} 没有任何端口")
            continue
        for term in net.terms:
            if not isinstance(term, (tuple, list)) or len(term) != 2:
                problems.append(f"网络 {net.name} 的端口项格式错误: {term!r}")
                continue
            key, pname = term
            try:
                c = circuit.find(key)
            except KeyError:
                problems.append(f"网络 {net.name}: 找不到元件 {key}")
                continue
            if c.key in unsupported:
                continue
            try:
                px, py, w, facing = c.ports()[pname]
            except KeyError:
                problems.append(f"网络 {net.name}: 元件 {key} 没有端口 {pname}（可用: {', '.join(c.ports())}）")
                continue
            port_list.append((net.name, key, pname, px, py, w, facing))

    # 3) 声明端口必须落在导线上
    for (nname, key, pname, px, py, w, _f) in port_list:
        if not any(_point_on_seg((px, py), s) for s in circuit.wires):
            problems.append(f"端口悬空: {key}.{pname} 在 ({px},{py})，网络 {nname}")

    # 4) 同一网络位宽一致
    bynet = {}
    for (nname, key, pname, px, py, w, _f) in port_list:
        bynet.setdefault(nname, set()).add(w)
    for nname, ws in bynet.items():
        if len(ws) > 1:
            problems.append(f"位宽冲突: 网络 {nname} 上出现 {sorted(ws)}")

    # 5) 线从端口中间穿过（不是端点）——Logisim 会把它连上
    for (key, pname, px, py, w) in all_ports:
        for s in circuit.wires:
            kind, lo, hi, fixed = s[:4]
            if kind == "h" and py == fixed and lo < px < hi:
                problems.append(f"线穿过端口（疑似短路）: {key}.{pname} 在 ({px},{py})")
            elif kind == "v" and px == fixed and lo < py < hi:
                problems.append(f"线穿过端口（疑似短路）: {key}.{pname} 在 ({px},{py})")

    # 5.5) 共线线段重叠（Logisim 会合并成同一根线，容易把两个网络并在一起）
    for i in range(len(circuit.wires)):
        a = circuit.wires[i]
        for j in range(i + 1, len(circuit.wires)):
            b = circuit.wires[j]
            if a[0] != b[0] or a[3] != b[3]:
                continue
            # 只报正长度重叠；端点相接是正常的折线连接
            if min(a[2], b[2]) <= max(a[1], b[1]):
                continue
            ta = a[4] if len(a) > 4 else None
            tb = b[4] if len(b) > 4 else None
            if ta is not None and ta == tb:
                continue
            problems.append(f"线段重叠（可能短路）: {a[:4]} 与 {b[:4]}")

    # 5.6) 视觉提示：导线穿过无关元件主体 / Tunnel 标签与同侧导线重合
    port_points_by_key = {
        c.key: {(int(px), int(py)) for (px, py, _w, _f) in ps.values()}
        for c, ps in port_comps
    }
    for seg in circuit.wires:
        kind, lo, hi, fixed = seg[:4]
        if kind == "h":
            endpoints = ((lo, fixed), (hi, fixed))
        else:
            endpoints = ((fixed, lo), (fixed, hi))
        for c, _ps in port_comps:
            if c.name in ("Tunnel", "Pin"):
                continue
            try:
                x0, y0, x1, y1 = c.bbox()
            except ValueError:
                continue
            if any(p in port_points_by_key.get(c.key, set()) for p in endpoints):
                continue  # 导线端点在它自己的端口上，属于正常进线
            if kind == "h":
                if y0 + 1 < fixed < y1 - 1 and min(hi, x1) - max(lo, x0) > 2:
                    warnings.append(f"导线穿过元件主体: 线段 {seg[:4]} 与 {c.key}({c.name}) {c.bbox()}")
            else:
                if x0 + 1 < fixed < x1 - 1 and min(hi, y1) - max(lo, y0) > 2:
                    warnings.append(f"导线穿过元件主体: 线段 {seg[:4]} 与 {c.key}({c.name}) {c.bbox()}")

    for c in circuit.comps:
        if c.name != "Tunnel" or c.loc is None:
            continue
        px, py = int(c.loc[0]), int(c.loc[1])
        facing = str(c.attrs.get("facing", "west")).strip().lower()
        label = c.attrs.get("label", "")
        for seg in circuit.wires:
            kind, lo, hi, fixed = seg[:4]
            if kind != "h" or fixed != py:
                continue
            if lo == px:       # 线从 Tunnel 向右走
                if facing == "west":
                    warnings.append(
                        f"Tunnel 标签与导线同侧重合: {c.key}(label={label}) 在 ({px},{py})，"
                        f"facing=west 标签向右；建议 facing='east'")
            elif hi == px:     # 线从 Tunnel 向左走
                if facing in ("east", "left"):
                    warnings.append(
                        f"Tunnel 标签与导线同侧重合: {c.key}(label={label}) 在 ({px},{py})，"
                        f"facing=east 标签向左；建议 facing='west'")

    # 6) 分线器位分配
    for c, ps in port_comps:
        if c.name != "Splitter":
            continue
        try:
            bits = splitter_bits(c.attrs)
        except ValueError as e:
            problems.append(f"分线器 {c.key}: {e}")
            continue
        fanout = int(c.attrs.get("fanout", 2))
        widths = [sum(1 for b in bits if b == k) for k in range(fanout)]
        if any(w == 0 for w in widths):
            warnings.append(f"分线器 {c.key}: 存在 0 位宽分支 {widths}（fanout 大于 incoming？）")

    # 7) Tunnel 同名标签的位宽必须一致
    tunnel_widths = {}
    for c, ps in port_comps:
        if c.name == "Tunnel":
            label = str(c.attrs.get("label", "")).strip()
            if not label:
                problems.append(f"Tunnel {c.key} 没有 label")
                continue
            w = ps["p"][2]
            tunnel_widths.setdefault(label, {}).setdefault(w, []).append(c.key)
    for label, widths in tunnel_widths.items():
        if len(widths) > 1:
            problems.append(f"Tunnel '{label}' 位宽不一致: " +
                            ", ".join(f"{w} 位({','.join(keys)})" for w, keys in sorted(widths.items())))

    # 8) 电气连通性
    if connectivity:
        W = len(circuit.wires)
        ports_flat = all_ports
        P = len(ports_flat)

        # 同名 Tunnel 的端口索引
        tunnel_ports = {}
        for c, _ps in port_comps:
            if c.name != "Tunnel":
                continue
            label = str(c.attrs.get("label", "")).strip()
            if not label:
                continue
            for pi, (key, pname, _px, _py, _w) in enumerate(ports_flat):
                if key == c.key and pname == "p":
                    tunnel_ports.setdefault(label, []).append(pi)
                    break

        def build_uf(with_tunnels):
            uf = _UF(W + P)
            for i in range(W):
                for j in range(i + 1, W):
                    if _seg_connects(circuit.wires[i], circuit.wires[j]):
                        uf.union(i, j)
            # 端口落在导线上（包括内部）即连接
            for pi, (_key, _pname, px, py, _w) in enumerate(ports_flat):
                for wi, s in enumerate(circuit.wires):
                    if _point_on_seg((px, py), s):
                        uf.union(W + pi, wi)
            # 坐标完全相同的端口直接相连（Logisim 也视为同一节点）
            bypoint = {}
            for pi, (_key, _pname, px, py, _w) in enumerate(ports_flat):
                bypoint.setdefault((px, py), []).append(pi)
            for group in bypoint.values():
                for pi in group[1:]:
                    uf.union(W + group[0], W + pi)
            # 同名 Tunnel 在全局相连
            if with_tunnels:
                for group in tunnel_ports.values():
                    for pi in group[1:]:
                        uf.union(W + group[0], W + pi)
            return uf

        uf = build_uf(True)        # 用于“同一网络的端口是否连通”
        uf_short = build_uf(False)  # 用于“不同网络是否真的短接”（Tunnel 是显式命名，不算短路）

        term_index = {}
        for pi, (key, pname, _px, _py, _w) in enumerate(ports_flat):
            term_index[(key, pname)] = pi

        # 每个声明网络的端口必须属于同一电气节点
        for net in circuit.nets:
            roots = {}
            for term in net.terms:
                if not isinstance(term, (tuple, list)) or len(term) != 2:
                    continue
                key, pname = term
                pi = term_index.get((key, pname))
                if pi is None:
                    continue
                root = uf.find(W + pi)
                roots.setdefault(root, []).append((key, pname))
            if not roots:
                continue
            if len(roots) > 1:
                detail = "；".join(
                    f"节点{idx + 1}: " + ", ".join(f"{k}.{p}" for k, p in terms[:4])
                    for idx, terms in enumerate(roots.values()))
                problems.append(f"网络 {net.name} 未连通（{len(roots)} 个独立节点）: {detail}")

        # 一个电气节点上不能出现两个不同网络名。
        # 这里刻意不含 Tunnel 合并：同名 Tunnel 是用户显式起的网名，
        # 局部网段用不同 net() 名字很常见（A_cmp/A_mul...），不应报短路。
        root_nets = {}
        for net in circuit.nets:
            for term in net.terms:
                if not isinstance(term, (tuple, list)) or len(term) != 2:
                    continue
                pi = term_index.get(tuple(term))
                if pi is None:
                    continue
                root_nets.setdefault(uf_short.find(W + pi), set()).add(net.name)
        for root, names in root_nets.items():
            if len(names) > 1:
                names = sorted(names)
                problems.append(f"网络短接: {', '.join(names)} 属于同一个电气节点")

    # 9) 未声明端口的提示（默认关闭，避免 OE 等未用端口刷屏）
    if unused_ports:
        declared = {(k, p) for (_n, k, p, *_rest) in port_list}
        for (key, pname, px, py, w) in all_ports:
            if (key, pname) in declared:
                continue
            if any(_point_on_seg((px, py), s) for s in circuit.wires):
                warnings.append(f"端口未纳入任何网络: {key}.{pname} 在 ({px},{py})")

    # 10) 网格对齐提示
    for s in circuit.wires:
        for v in s[1:4]:
            if v % GRID != 0:
                warnings.append(f"线段坐标不在 {GRID} 网格上: {s[:4]}")
                break
    for c in circuit.comps:
        if c.loc is not None and (c.loc[0] % GRID or c.loc[1] % GRID):
            warnings.append(f"元件 {c.key} 的 loc={c.loc} 不在 {GRID} 网格上")

    return rep


def validate(circuit: Circuit, verbose=True, connectivity=True, unused_ports=False):
    """检查并返回问题列表（保持旧 API）。"""
    rep = validate_report(circuit, connectivity=connectivity, unused_ports=unused_ports)
    if verbose:
        if rep.problems:
            print(f"[{circuit.name}] 发现 {len(rep.problems)} 个问题：")
            for p in rep.problems[:25]:
                print("   -", p)
            if len(rep.problems) > 25:
                print(f"   ...（还有 {len(rep.problems) - 25} 个）")
        else:
            print(f"[{circuit.name}] 布局/连线校验通过（元件无重叠、无短路、位宽一致、网络连通）")
        if rep.warnings:
            print(f"[{circuit.name}] {len(rep.warnings)} 条提示：")
            for w in rep.warnings[:10]:
                print("   *", w)
    return rep.problems
