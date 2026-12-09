# -*- coding: utf-8 -*-
"""把 Circuit 输出为 .circ，并做连接性校验。"""
from __future__ import annotations

from .core import Circuit, Comp, ports, bounds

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
    "AND Gate": "Gates", "OR Gate": "Gates", "XOR Gate": "Gates",
    "NAND Gate": "Gates", "NOR Gate": "Gates", "NOT Gate": "Gates",
    "Multiplexer": "Plexers",
    "Adder": "Arithmetic",
    "RAM": "Memory",
    "Text": "Base",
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
    return (str(v).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def emit(circuit: Circuit) -> str:
    out = [f'  <circuit name="{circuit.name}">',
           '    <a name="appearance" val="logisim_evolution"/>',
           f'    <a name="circuit" val="{circuit.name}"/>',
           '    <a name="circuitnamedboxfixedsize" val="true"/>',
           '    <a name="simulationFrequency" val="1.0"/>']
    for c in circuit.comps:
        lib = LIB[TOOL_LIB[c.name]]
        attrs = dict(c.attrs)
        attrs.setdefault("appearance", "NewPins")
        out.append(f'    <comp lib="{lib}" loc="({c.loc[0]},{c.loc[1]})" name="{c.name}">')
        for k, v in attrs.items():
            out.append(f'      <a name="{k}" val="{xesc(v)}"/>')
        out.append('    </comp>')
    for t in circuit.texts:
        out.append(f'    <comp lib="9" loc="({t[0]},{t[1]})" name="Text">')
        out.append(f'      <a name="text" val="{xesc(t[2])}"/>')
        out.append('      <a name="font" val="SansSerif plain 16"/>')
        out.append('    </comp>')
    for seg in circuit.wires:
        kind, lo, hi, fixed = seg[:4]
        if kind == "h":
            out.append(f'    <wire from="({lo},{fixed})" to="({hi},{fixed})"/>')
        else:
            out.append(f'    <wire from="({fixed},{lo})" to="({fixed},{hi})"/>')
    out.append('  </circuit>')
    return "\n".join(out)


def emit_project(circuits, main=None):
    main = main or circuits[0].name
    body = "\n".join(emit(c) for c in circuits)
    head = HEADER.replace("{main}", main)
    # 把 </project> 挪到最后
    head = head.replace("</project>\n", "")
    return head + body + "\n</project>\n"


# ---------------------------------------------------------------- 校验
def _point_on_seg(p, seg):
    kind, lo, hi, fixed = seg[:4]
    x, y = p
    if kind == "h":
        return y == fixed and lo <= x <= hi
    return x == fixed and lo <= y <= hi


def _tag(seg):
    return seg[4] if len(seg) > 4 else None


def validate(circuit: Circuit, verbose=True):
    """检查：元件重叠、端口位宽冲突、意外短路、悬空端口。"""
    problems = []

    # 1) 元件重叠
    boxes = [(c.key, c.bbox()) for c in circuit.comps if c.name != "Text"]
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i][1], boxes[j][1]
            if not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]):
                problems.append(f"元件重叠: {boxes[i][0]} 与 {boxes[j][0]}")

    # 2) 端口表
    port_list = []      # (net, key, pname, x, y, width)
    for net in circuit.nets:
        for key, pname in net.terms:
            c = circuit.find(key)
            px, py, w, _ = c.ports()[pname]
            port_list.append((net.name, key, pname, px, py, w))

    # 3) 每个端口必须落在某条线段的端点/线上
    for (nname, key, pname, px, py, w) in port_list:
        if not any(_point_on_seg((px, py), s) for s in circuit.wires):
            problems.append(f"端口悬空: {key}.{pname} 在 ({px},{py})")

    # 4) 位宽冲突：同一网络上端口位宽必须一致
    bynet = {}
    for (nname, key, pname, px, py, w) in port_list:
        bynet.setdefault(nname, set()).add(w)
    for nname, ws in bynet.items():
        if len(ws) > 1:
            problems.append(f"位宽冲突: 网络 {nname} 上出现 {sorted(ws)}")

    # 4.5) 线穿过某个端口（不是端点，而是从中间穿过）——Logisim 会把它连上
    for c in circuit.comps:
        if c.name == "Text":
            continue
        for pname, (px, py, w, _f) in c.ports().items():
            for seg in circuit.wires:
                kind, lo, hi, fixed = seg[:4]
                if pname is None:
                    continue
                if kind == "h" and py == fixed and lo < px < hi:
                    problems.append(f"线穿过端口（疑似短路）: {c.key}.{pname} 在 ({px},{py})")
                elif kind == "v" and px == fixed and lo < py < hi:
                    problems.append(f"线穿过端口（疑似短路）: {c.key}.{pname} 在 ({px},{py})")

    # 5) 线段之间的短路（共线重叠 / 端点压在别的线上）
    segs = circuit.wires
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            a, b = segs[i], segs[j]
            ta, tb = _tag(a), _tag(b)
            same_net = ta is not None and ta == tb
            if a[0] == b[0] and a[3] == b[3]:
                if not (a[2] < b[1] or b[2] < a[1]):
                    if not same_net:
                        problems.append(f"线段重叠: {a} 与 {b}")
                continue
            for p in ((a[1], a[3]) if a[0] == "h" else (a[3], a[1]),
                      (a[2], a[3]) if a[0] == "h" else (a[3], a[2])):
                if _point_on_seg(p, b) and p not in (
                        (b[1], b[3]) if b[0] == "h" else (b[3], b[1]),
                        (b[2], b[3]) if b[0] == "h" else (b[3], b[2])):
                    if not same_net:
                        problems.append(f"端点压线(短路): {a[:4]} 的端点 {p} 落在 {b[:4]} 上")

    if verbose:
        if problems:
            print(f"[{circuit.name}] 发现 {len(problems)} 个问题：")
            for p in problems[:25]:
                print("   -", p)
        else:
            print(f"[{circuit.name}] 布局/连线校验通过（元件无重叠、无短路、位宽一致）")
    return problems
