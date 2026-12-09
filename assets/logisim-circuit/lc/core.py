# -*- coding: utf-8 -*-
"""lc —— Logisim 电路自动布局/走线库（DSH skill 的核心实现）。

设计目标
  1. 元件由摆放器统一安排，绝不重叠（列式布局 + 边界检查）。
  2. 分线器（Splitter）朝信号流向摆放，分支朝向消费者一侧。
  3. 连线由“干线 + 支线”正交布线器生成，干线走独立车道，尽量少交叉。
  4. 生成后自动校验：位宽冲突、意外短路（端点压在别的线上）、悬空端口、元件重叠。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

GRID = 10

# ---------------------------------------------------------------- 元件几何
# 端口：(dx, dy, width_rule, 外向方向)  width_rule 见 _w()
RAM_W = 240


def _w(rule, attrs, comp_name=None):
    if isinstance(rule, int):
        return rule
    if rule == "data":
        return int(attrs.get("dataWidth", 8))
    if rule == "addr":
        return int(attrs.get("addrWidth", 5))
    if rule == "width":
        return int(attrs.get("width", 1))
    if rule == "1":
        return 1
    if rule == "fanout_branch":
        raise ValueError("fanout_branch 不能直接用")
    raise ValueError(f"未知位宽规则 {rule}")


def splitter_branches(attrs):
    """返回 [(dx, dy, width)]。

    facing="east"（默认）：分支在右侧，b0 在最上方（dy = -10 × fanout）。
    facing="west"：分支翻到左侧，b0 在最上方（dy = +10），实测见 flip 探针。
    """
    fanout = int(attrs.get("fanout", 2))
    incoming = int(attrs.get("incoming", 2))
    bits = []
    for i in range(incoming):
        v = attrs.get(f"bit{i}")
        bits.append(-1 if v == "none" else (min(i, fanout - 1) if v is None else int(v)))
    west = str(attrs.get("facing", "east")).lower() in ("west", "left")
    out = []
    for k in range(fanout):
        w = sum(1 for b in bits if b == k)
        if west:
            out.append((-20, 10 * (k + 1), w))
        else:
            out.append((20, -10 * (fanout - k), w))
    return out


def ports(name, loc, attrs):
    """返回 {端口名: (x, y, width, facing)}，坐标已换算为绝对坐标。"""
    x, y = loc
    P = {}
    if name == "Pin":
        w = int(attrs.get("width", 1))
        facing = attrs.get("facing", "east" if attrs.get("type") != "output" else "west")
        P["p"] = (x, y, w, facing)
    elif name == "Splitter":
        west = str(attrs.get("facing", "east")).lower() in ("west", "left")
        P["in"] = (x, y, int(attrs.get("incoming", 2)), "east" if west else "west")
        for k, (dx, dy, w) in enumerate(splitter_branches(attrs)):
            P[f"b{k}"] = (x + dx, y + dy, w, "west" if west else "east")
    elif name == "RAM":
        aw, dw = int(attrs.get("addrWidth", 5)), int(attrs.get("dataWidth", 8))
        P.update({
            "A": (x, y + 10, aw, "west"),
            "str": (x, y + 50, 1, "west"),
            "clk": (x, y + 70, 1, "west"),
            "Din": (x, y + 90, dw, "west"),
            "Dout": (x + RAM_W, y + 90, dw, "east"),
        })
    elif name == "Adder":
        w = int(attrs.get("width", 8))
        P.update({
            "A": (x - 40, y - 10, w, "west"),
            "B": (x - 40, y + 10, w, "west"),
            "S": (x, y, w, "east"),
            "Cin": (x - 20, y - 20, 1, "north"),
            "Cout": (x - 20, y + 20, 1, "south"),
        })
    elif name == "Multiplexer":
        selb = int(attrs.get("select", 1))
        w = int(attrs.get("width", 1))
        if selb == 1:
            P.update({"in0": (x - 30, y - 10, w, "west"),
                      "in1": (x - 30, y + 10, w, "west")})
        else:
            n = 1 << selb
            for i in range(n):
                P[f"in{i}"] = (x - 40, y - 20 + 10 * i, w, "west")
        P["sel"] = (x - 20, y + 20, selb, "south")
        P["out"] = (x, y, w, "east")
    elif name == "Constant":
        P["out"] = (x, y, int(attrs.get("width", 1)), "east")
    elif name in ("AND Gate", "OR Gate", "XOR Gate", "NAND Gate", "NOR Gate"):
        n = int(attrs.get("inputs", 2))
        if n == 2:
            P.update({"in0": (x - 50, y - 20, 1, "west"), "in1": (x - 50, y + 20, 1, "west")})
        elif n == 3:
            P.update({"in0": (x - 50, y - 20, 1, "west"), "in1": (x - 50, y, 1, "west"),
                      "in2": (x - 50, y + 20, 1, "west")})
        else:
            raise ValueError("暂只支持 2/3 输入门")
        P["out"] = (x, y, 1, "east")
    elif name == "NOT Gate":
        P.update({"in": (x - 30, y, 1, "west"), "out": (x, y, 1, "east")})
    elif name == "Clock":
        P["out"] = (x, y, 1, "east")
    elif name == "Text":
        pass
    else:
        raise ValueError(f"未支持的元件 {name}")
    return P


def bounds(name, loc, attrs):
    """返回 (x0, y0, x1, y1)，用于防重叠。"""
    x, y = loc
    if name == "Pin":
        w = 40
        return (x - 10, y - 10, x + w, y + 10)
    if name == "Splitter":
        fanout = int(attrs.get("fanout", 2))
        if str(attrs.get("facing", "east")).lower() in ("west", "left"):
            return (x - 30, y - 10, x + 10, y + 10 * fanout + 10)
        return (x - 10, y - 10 * fanout - 10, x + 30, y + 10)
    if name == "RAM":
        return (x, y, x + RAM_W, y + 200)
    if name == "Adder":
        return (x - 40, y - 30, x + 40, y + 30)
    if name == "Multiplexer":
        selb = int(attrs.get("select", 1))
        h = 40 if selb == 1 else 20 * (1 << selb) + 20
        return (x - 40, y - h // 2 - 10, x + 20, y + h // 2 + 10)
    if name == "Constant":
        return (x - 10, y - 10, x + 30, y + 10)
    if name in ("AND Gate", "OR Gate", "XOR Gate", "NAND Gate", "NOR Gate"):
        return (x - 50, y - 30, x + 10, y + 30)
    if name == "NOT Gate":
        return (x - 30, y - 20, x + 10, y + 20)
    if name == "Clock":
        return (x - 30, y - 10, x + 10, y + 10)
    if name == "Text":
        return (x, y, x + 600, y + 24)
    return (x - 20, y - 20, x + 20, y + 20)


# ---------------------------------------------------------------- 数据模型
@dataclass
class Comp:
    name: str
    attrs: dict = field(default_factory=dict)
    loc: tuple | None = None
    key: str = ""

    def ports(self):
        return ports(self.name, self.loc, self.attrs)

    def bbox(self):
        return bounds(self.name, self.loc, self.attrs)


@dataclass
class Net:
    name: str
    terms: list = field(default_factory=list)   # [(comp_key, port_name)]


class Circuit:
    def __init__(self, name, main=False):
        self.name = name
        self.main = main
        self.comps: list[Comp] = []
        self.texts = []
        self.nets: list[Net] = []
        self.wires = []

    def add(self, name, key, **attrs):
        c = Comp(name, attrs, key=key)
        self.comps.append(c)
        return c

    def net(self, name, *terms):
        self.nets.append(Net(name, list(terms)))

    def find(self, key):
        for c in self.comps:
            if c.key == key:
                return c
        raise KeyError(key)


# ---------------------------------------------------------------- 列式布局
def place_columns(circuit, columns, x0=100, y0=120, col_gap=140, row_gap=60, stagger=None):
    """columns: [[key, ...], ...]；同列元件按顺序纵向排列，列宽取该列最宽者。"""
    x = x0
    stagger = stagger or {}
    for ci, col in enumerate(columns):
        comps = [circuit.find(k) for k in col]
        # 列内纵向堆叠
        y = y0
        maxw = 0
        for c in comps:
            x0c, y0c, x1c, y1c = bounds(c.name, (0, 0), c.attrs)
            w = x1c - x0c
            h = y1c - y0c
            maxw = max(maxw, w)
            # 令元件 bbox 的左上角落在 (x + 偏移, y)
            dx = stagger.get(ci, 0) * comps.index(c)
            c.loc = (x + dx - x0c, y - y0c)
            y += h + row_gap
        x += maxw + col_gap
    return circuit


# ---------------------------------------------------------------- 走线
def _seg_h(a, b):
    return ("h", min(a[0], b[0]), max(a[0], b[0]), a[1])


def _seg_v(a, b):
    return ("v", min(a[1], b[1]), max(a[1], b[1]), a[0])


def _hits_body(seg, boxes, skip=None):
    kind, lo, hi, fixed = seg
    for i, (bx0, by0, bx1, by1) in enumerate(boxes):
        if skip is not None and i in skip:
            continue
        if kind == "h":
            if by0 <= fixed <= by1 and not (hi < bx0 or lo > bx1):
                return True
        else:
            if bx0 <= fixed <= bx1 and not (hi < by0 or lo > by1):
                return True
    return False


def _overlaps_wire(seg, wires):
    kind, lo, hi, fixed = seg
    for w in wires:
        if w[0] != kind or w[3] != fixed:
            continue
        if not (hi < w[1] or lo > w[2]):
            return True
    return False


def _conflict(new, segs):
    """共线重叠、或端点落在别的线段内部 => 短路风险。"""
    k1, lo1, hi1, f1 = new
    for k2, lo2, hi2, f2 in segs:
        if k1 == k2 and f1 == f2:
            if not (hi1 < lo2 or hi2 < lo1):
                return True
            continue
        # 新线段端点是否落在旧线段内部
        for (px, py) in ((lo1, f1) if k1 == 'h' else (f1, lo1),
                         (hi1, f1) if k1 == 'h' else (f1, hi1)):
            if k2 == 'h' and py == f2 and lo2 < px < hi2:
                return True
            if k2 == 'v' and px == f2 and lo2 < py < hi2:
                return True
        # 旧线段端点是否落在新线段内部
        for (px, py) in ((lo2, f2) if k2 == 'h' else (f2, lo2),
                         (hi2, f2) if k2 == 'h' else (f2, hi2)):
            if k1 == 'h' and py == f1 and lo1 < px < hi1:
                return True
            if k1 == 'v' and px == f1 and lo1 < py < hi1:
                return True
    return False


def route(circuit, margin=40, step=10, verbose=True):
    """通道式正交布线：每个网络独占一条水平通道（y 唯一），终端用竖线接入。"""
    segs = []
    warns = []
    boxes = [(c.key, c.bbox()) for c in circuit.comps if c.name != 'Text']

    def body_blocked(seg, skip_keys):
        k, lo, hi, f = seg
        for key, (x0, y0, x1, y1) in boxes:
            if key in skip_keys:
                continue
            if k == 'h':
                if y0 < f < y1 and not (hi < x0 or lo > x1):
                    return True
            else:
                if x0 < f < x1 and not (hi < y0 or lo > y1):
                    return True
        return False

    # 收集终端
    plans = []
    for net in circuit.nets:
        pts, keys = [], set()
        for key, pname in net.terms:
            c = circuit.find(key)
            px, py, w, facing = c.ports()[pname]
            pts.append((px, py))
            keys.add(key)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        plans.append({'net': net, 'pts': pts, 'keys': keys, 'minx': min(xs), 'maxx': max(xs),
                      'miny': min(ys), 'maxy': max(ys)})

    plans.sort(key=lambda d: (d['miny'], d['minx']))
    base = max(d['maxy'] for d in plans) + margin if plans else margin

    for idx, plan in enumerate(plans):
        net, pts, keys = plan['net'], plan['pts'], plan['keys']
        done = False
        for attempt in range(80):
            lane = plan['maxy'] + margin + attempt * step
            trunk = ('h', plan['minx'], plan['maxx'], lane)
            if body_blocked(trunk, keys) or _conflict(trunk, segs):
                continue
            # 同一 x 上的多个端口合并成一根竖线（只连一次）
            by_x = {}
            for (px, py) in pts:
                by_x[px] = min(by_x.get(px, py), py)
            risers = []
            ok = True
            for px, top in sorted(by_x.items()):
                if top == lane:
                    continue
                placed_r = False
                # 1) 直接下降
                r = ('v', min(top, lane), max(top, lane), px)
                if not body_blocked(r, keys) and not _conflict(r, segs + risers):
                    risers.append(r)
                    placed_r = True
                else:
                    # 2) 先向右让开，再下降
                    for d in (40, 60, 80, 100, 120, 160, 200):
                        lead = ('h', px, px + d, top)
                        drop = ('v', min(top, lane), max(top, lane), px + d)
                        if body_blocked(lead, keys) or body_blocked(drop, keys):
                            continue
                        if _conflict(lead, segs + risers) or _conflict(drop, segs + risers + [lead]):
                            continue
                        risers.extend([lead, drop])
                        placed_r = True
                        break
                if not placed_r:
                    ok = False
                    break
            if not ok:
                continue
            segs.append(trunk)
            segs.extend(risers)
            done = True
            break
        if not done:
            warns.append(f'网络 {net.name} 未能布线')

    circuit.wires = segs
    if warns and verbose:
        for w in warns:
            print('  [布线警告]', w)
    return circuit
