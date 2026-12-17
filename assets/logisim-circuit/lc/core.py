# -*- coding: utf-8 -*-
"""lc —— Logisim Evolution 电路布局/走线/校验库（DSH skill 的核心实现）。

设计目标
  1. 元件由摆放器统一安排，绝不重叠（列式布局 + 边界检查）。
  2. 分线器（Splitter）朝信号流向摆放，分支朝向消费者一侧。
  3. 连线由“干线 + 支线”正交布线器生成，干线走独立车道，尽量少交叉。
  4. 生成后自动校验：位宽冲突、意外短路（端点压在别的线上）、悬空端口、元件重叠、
     以及真正的电气连通性（同一网络必须连在一起，不同网络不能暗中相连）。

坐标约定
  `.circ` 使用绝对网格坐标；本模块记录的端口坐标都是相对元件 `loc` 的偏移。
  所有几何均按 Logisim Evolution 5.0.0 的 `logisim_evolution` 外观核验。
"""
from __future__ import annotations

from dataclasses import dataclass, field

GRID = 10

# ---------------------------------------------------------------- 取属性
def _int(value, default=None):
    """把属性值转成 int，兼容十进制 / 0x / 0b / 0o 字符串。"""
    if value is None:
        if default is None:
            raise ValueError("缺少必需的整数属性")
        return int(default)
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    s = str(value).strip()
    if not s:
        if default is None:
            raise ValueError("空属性值")
        return int(default)
    low = s.lower()
    if low.startswith("0x"):
        return int(s, 16)
    if low.startswith("0b"):
        return int(s, 2)
    if low.startswith("0o"):
        return int(s, 8)
    return int(s, 10)


def _bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes", "on")


def _appearance(attrs, default="logisim_evolution"):
    return str(attrs.get("appearance", default)).strip().lower()


def normalize_selloc(attrs) -> str:
    """把 selloc / selectLoc 的常见写法归一为 Logisim 的 'bl' / 'tr'。"""
    raw = attrs.get("selloc", attrs.get("selectLoc", "bl"))
    s = str(raw).strip().lower().replace("_", "").replace("-", "")
    return {"bottomleft": "bl", "bl": "bl",
            "topright": "tr", "tr": "tr"}.get(s, s)


def _java_div(a, b):
    """Java 整数除法：向零截断。"""
    return int(a / b)


# ---------------------------------------------------------------- 分线器
def _splitter_default_bits(fanout: int, incoming: int) -> list[int]:
    """复刻 Logisim SplitterAttributes.computeDistribution(fanout, bits, 1)。

    返回值是 **0 基** 的 XML 位序：bit[i] = 该输入位进入哪个分支。
    """
    if fanout >= incoming:
        return list(range(incoming))
    counts = []
    base, extra = divmod(incoming, fanout)
    for k in range(fanout):
        counts.append(base + (1 if k < extra else 0))
    out = []
    for k, n in enumerate(counts):
        out.extend([k] * n)
    return out


def splitter_bits(attrs) -> list[int]:
    """返回每个输入位对应的分支号（0 基），-1 表示 none（丢弃）。"""
    fanout = _int(attrs.get("fanout", 2))
    incoming = _int(attrs.get("incoming", 2))
    if fanout < 1:
        raise ValueError("Splitter.fanout 必须 >= 1")
    if incoming < 1:
        raise ValueError("Splitter.incoming 必须 >= 1")
    default = _splitter_default_bits(fanout, incoming)
    bits = []
    for i in range(incoming):
        raw = attrs.get(f"bit{i}")
        if raw is None:
            bits.append(default[i])
        elif str(raw).strip().lower() == "none":
            bits.append(-1)
        else:
            v = _int(raw)
            if not 0 <= v < fanout:
                raise ValueError(
                    f"Splitter.bit{i}={v} 超出 0..{fanout - 1}；丢弃该位请写 'none'")
            bits.append(v)
    return bits


def splitter_branches(attrs):
    """返回 [(dx, dy, width)]，坐标相对 loc。

    facing="east"（默认）：分支在右侧；
    facing="west"：分支翻到左侧，b0 变成最靠近 loc 的那条（+10）。
    """
    fanout = _int(attrs.get("fanout", 2))
    bits = splitter_bits(attrs)
    spacing = _int(attrs.get("spacing", 1))
    if not 1 <= spacing <= 9:
        raise ValueError("Splitter.spacing 必须在 1..9")
    appear = str(attrs.get("appear", "left")).strip().lower()
    if appear not in ("left", "right", "center", "legacy"):
        raise ValueError("Splitter.appear 只能是 left/right/center/legacy")
    facing = str(attrs.get("facing", "east")).strip().lower()
    if facing not in ("east", "west"):
        raise ValueError("本库的 Splitter 只支持 facing=east/west")
    gap = 10 * spacing
    m = 1 if facing == "east" else -1
    justify = 0 if appear in ("center", "legacy") else (1 if appear == "right" else -1)
    if justify == 0:
        y0 = -gap * (fanout // 2)
    elif m * justify > 0:
        y0 = 10
    else:
        y0 = -(10 + gap * (fanout - 1))
    out = []
    for k in range(fanout):
        width = sum(1 for b in bits if b == k)
        out.append((m * 20, y0 + gap * k, width))
    return out


# ---------------------------------------------------------------- 元件端口
def ports(name, loc, attrs):
    """返回 {端口名: (x, y, width, facing)}，坐标已换算为绝对坐标。"""
    x, y = loc
    P = {}

    if name == "Pin":
        w = _int(attrs.get("width", 1))
        facing = str(attrs.get("facing", "east" if attrs.get("type") != "output" else "west"))
        P["p"] = (x, y, w, facing)

    elif name == "Splitter":
        west = str(attrs.get("facing", "east")).strip().lower() in ("west", "left")
        P["in"] = (x, y, _int(attrs.get("incoming", 2)), "east" if west else "west")
        for k, (dx, dy, w) in enumerate(splitter_branches(attrs)):
            P[f"b{k}"] = (x + dx, y + dy, w, "west" if west else "east")

    elif name == "RAM":
        if _appearance(attrs) == "classic":
            raise ValueError("RAM 仅支持 logisim_evolution 外观")
        databus = str(attrs.get("databus", "bibus")).strip().lower()
        if databus not in ("bibus", "separated", "separate"):
            raise ValueError("RAM 只支持 databus='bibus'（读写分离总线）")
        enables = str(attrs.get("enables", "byte")).strip().lower()
        if enables != "byte":
            raise ValueError("RAM 目前只支持 enables='byte'")
        if _bool(attrs.get("clearpin", False)):
            raise ValueError("RAM 暂不支持 clearpin=true")
        trigger = str(attrs.get("trigger", "rising")).strip().lower()
        if trigger in ("high", "low"):
            raise ValueError("RAM 暂不支持电平触发（trigger=high/low）")
        line = str(attrs.get("line", "single")).strip().lower()
        if line != "single":
            raise ValueError("RAM 目前只支持 line='single'")
        aw, dw = _int(attrs.get("addrWidth", 5)), _int(attrs.get("dataWidth", 8))
        P.update({
            "A": (x, y + 10, aw, "west"),
            "str": (x, y + 50, 1, "west"),
            "OE": (x, y + 60, 1, "west"),
            "clk": (x, y + 70, 1, "west"),
            "Din": (x, y + 90, dw, "west"),
            "Dout": (x + 240, y + 90, dw, "east"),
        })

    elif name == "ROM":
        if _appearance(attrs) == "classic":
            raise ValueError("ROM 仅支持 logisim_evolution 外观")
        line = str(attrs.get("line", "single")).strip().lower()
        if line != "single":
            raise ValueError("ROM 目前只支持 line='single'")
        aw, dw = _int(attrs.get("addrWidth", 8)), _int(attrs.get("dataWidth", 8))
        y_out = 60 + (10 if dw == 1 else 0)
        P.update({
            "A": (x, y + 10, aw, "west"),
            "Dout": (x + 240, y + y_out, dw, "east"),
        })

    elif name == "Register":
        if _appearance(attrs) == "classic":
            raise ValueError("Register 仅支持 logisim_evolution 外观")
        w = _int(attrs.get("width", 8))
        P.update({
            "Q": (x + 60, y + 30, w, "east"),
            "D": (x, y + 30, w, "west"),
            "clk": (x, y + 70, 1, "west"),
            "clr": (x + 30, y + 90, 1, "south"),
            "en": (x, y + 50, 1, "west"),
        })

    elif name == "D Flip-Flop":
        if _appearance(attrs) == "classic":
            raise ValueError("D Flip-Flop 仅支持 logisim_evolution 外观")
        P.update({
            "D": (x - 10, y + 10, 1, "west"),
            "clk": (x - 10, y + 50, 1, "west"),
            "Q": (x + 50, y + 10, 1, "east"),
            "Qn": (x + 50, y + 50, 1, "east"),
            "R": (x + 20, y + 60, 1, "south"),
            "S": (x + 20, y, 1, "north"),
        })

    elif name == "Counter":
        if _appearance(attrs) == "classic":
            raise ValueError("Counter 仅支持 logisim_evolution 外观")
        w = _int(attrs.get("width", 8))
        sw = 150 + _java_div(w - 8, 5) * 10
        yq = 120 if w == 1 else 110
        P.update({
            "Q": (x + sw + 40, y + yq, w, "east"),
            "D": (x, y + yq, w, "west"),
            "clk": (x, y + 80, 1, "west"),
            "clr": (x, y + 20, 1, "west"),
            "ld": (x, y + 30, 1, "west"),
            "ud": (x, y + 50, 1, "west"),
            "en": (x, y + 70, 1, "west"),
            "carry": (x + sw + 40, y + 50, 1, "east"),
        })

    elif name == "Comparator":
        w = _int(attrs.get("width", 8))
        P.update({
            "A": (x - 40, y - 10, w, "west"),
            "B": (x - 40, y + 10, w, "west"),
            "gt": (x, y - 10, 1, "east"),
            "eq": (x, y, 1, "east"),
            "lt": (x, y + 10, 1, "east"),
        })

    elif name == "Shifter":
        w = _int(attrs.get("width", 8))
        sw = 1
        while (1 << sw) < max(w, 1):
            sw += 1
        P.update({
            "data": (x - 40, y - 10, w, "west"),
            "shift": (x - 40, y + 10, sw, "west"),
            "out": (x, y, w, "east"),
        })

    elif name == "Subtractor":
        w = _int(attrs.get("width", 8))
        P.update({
            "A": (x - 40, y - 10, w, "west"),
            "B": (x - 40, y + 10, w, "west"),
            "S": (x, y, w, "east"),
            "BorrowIn": (x - 20, y - 20, 1, "north"),
            "BorrowOut": (x - 20, y + 20, 1, "south"),
        })

    elif name == "Negator":
        w = _int(attrs.get("width", 8))
        P.update({"in": (x - 40, y, w, "west"), "out": (x, y, w, "east")})

    elif name == "Multiplier":
        w = _int(attrs.get("width", 8))
        P.update({
            "A": (x - 40, y - 10, w, "west"),
            "B": (x - 40, y + 10, w, "west"),
            "S": (x, y, w, "east"),
            "Cin": (x - 20, y - 20, w, "north"),
            "Cout": (x - 20, y + 20, w, "south"),
        })

    elif name == "Bit Extender":
        iw = _int(attrs.get("in_width", 8))
        ow = _int(attrs.get("out_width", 16))
        typ = str(attrs.get("type", "sign")).strip().lower()
        P.update({"out": (x, y, ow, "east"), "in": (x - 40, y, iw, "west")})
        if typ == "input":
            P["ext"] = (x - 20, y - 20, 1, "north")

    elif name == "Adder":
        w = _int(attrs.get("width", 8))
        P.update({
            "A": (x - 40, y - 10, w, "west"),
            "B": (x - 40, y + 10, w, "west"),
            "S": (x, y, w, "east"),
            "Cin": (x - 20, y - 20, 1, "north"),
            "Cout": (x - 20, y + 20, 1, "south"),
        })

    elif name == "Multiplexer":
        facing = str(attrs.get("facing", "east")).strip().lower()
        if facing != "east":
            raise ValueError("本库的 Multiplexer 只支持 facing=east")
        if _bool(attrs.get("enable", False)):
            raise ValueError("Multiplexer 的 enable 端口暂不支持（请用 enable=false）")
        selloc = str(attrs.get("selloc", "bl")).strip().lower()
        if selloc not in ("bl",):
            raise ValueError("Multiplexer 暂只支持 selloc=bl")
        size = _int(attrs.get("size", 40))
        if size != 40:
            raise ValueError("Multiplexer 暂只支持 size=40（wide）")
        selb = _int(attrs.get("select", 1))
        if selb < 1:
            raise ValueError("Multiplexer.select 必须 >= 1")
        w = _int(attrs.get("width", 1))
        n = 1 << selb
        if n == 2:
            P.update({"in0": (x - 30, y - 10, w, "west"),
                      "in1": (x - 30, y + 10, w, "west")})
            P["sel"] = (x - 20, y + 20, selb, "south")
        else:
            # Logisim 的 wide MUX：输入从 -5N 开始，每 10px 一个；sel 在 +5N
            dy0 = -5 * n
            for i in range(n):
                P[f"in{i}"] = (x - 40, y + dy0 + 10 * i, w, "west")
            P["sel"] = (x - 20, y + 5 * n, selb, "south")
        P["out"] = (x, y, w, "east")

    elif name == "Decoder":
        facing = str(attrs.get("facing", "east")).strip().lower()
        if facing not in ("east", "west"):
            raise ValueError("本库的 Decoder 只支持 facing=east/west")
        selloc = normalize_selloc(attrs)
        if selloc not in ("bl", "tr"):
            raise ValueError("Decoder.selloc 只能是 bl/tr")
        selw = _int(attrs.get("select", 1))
        outputs = 1 << selw
        m = 1 if facing == "east" else -1
        if outputs == 2:
            oy = 10 if selloc == "tr" else -30
            P["out0"] = (x + 10 * m, y + oy, 1, "east")
            P["out1"] = (x + 10 * m, y + oy + 20, 1, "east")
        else:
            oy = 0 if selloc == "tr" else -10 * outputs
            for i in range(outputs):
                P[f"out{i}"] = (x + 20 * m, y + oy + 10 * i, 1, "east")
        P["sel"] = (x, y, selw, "west")
        if _bool(attrs.get("enable", True), True):
            P["en"] = (x - 10 * m, y, 1, "west")

    elif name == "Priority Encoder":
        facing = str(attrs.get("facing", "east")).strip().lower()
        if facing not in ("east", "west"):
            raise ValueError("本库的 Priority Encoder 只支持 facing=east/west")
        selw = _int(attrs.get("select", 3))
        n = 1 << selw
        m = 1 if facing == "east" else -1
        bx = -40 * m
        yy = -5 * n + 10
        for i in range(n):
            P[f"in{i}"] = (x + bx, y + yy + 10 * i, 1, "west")
        P["out"] = (x, y, selw, "east")
        P["enIn"] = (x + bx // 2, y + yy + 10 * n, 1, "west")
        P["enOut"] = (x + bx // 2, y + yy - 10, 1, "east")
        P["gs"] = (x, y + 10, 1, "east")

    elif name == "BitSelector":
        facing = str(attrs.get("facing", "east")).strip().lower()
        if facing not in ("east", "west"):
            raise ValueError("本库的 BitSelector 只支持 facing=east/west")
        selloc = normalize_selloc(attrs)
        if selloc not in ("bl", "tr"):
            raise ValueError("BitSelector.selloc 只能是 bl/tr")
        dw = _int(attrs.get("width", 8))
        gw = _int(attrs.get("group", 1))
        groups = (dw + gw - 1) // gw - 1
        selw = 1
        while groups != 1 and groups > 1:
            groups >>= 1
            selw += 1
        m = 1 if facing == "east" else -1
        # sel 的竖直偏移随 facing 翻转：east/bl 和 west/tr 在下，另外两种在上
        sel_dy = 10 if (facing == "east") == (selloc == "bl") else -10
        P["out"] = (x, y, gw, "east")
        P["data"] = (x - 30 * m, y, dw, "west")
        P["sel"] = (x - 10 * m, y + sel_dy, selw, "west")

    elif name in ("AND Gate", "OR Gate", "XOR Gate", "NAND Gate", "NOR Gate"):
        n = _int(attrs.get("inputs", 2))
        if n == 2:
            P.update({"in0": (x - 50, y - 20, 1, "west"), "in1": (x - 50, y + 20, 1, "west")})
        elif n == 3:
            P.update({"in0": (x - 50, y - 20, 1, "west"), "in1": (x - 50, y, 1, "west"),
                      "in2": (x - 50, y + 20, 1, "west")})
        else:
            raise ValueError("门电路目前只支持 2/3 输入")
        P["out"] = (x, y, 1, "east")

    elif name == "NOT Gate":
        P.update({"in": (x - 30, y, 1, "west"), "out": (x, y, 1, "east")})

    elif name == "Clock":
        P["out"] = (x, y, 1, "east")

    elif name == "Tunnel":
        P["p"] = (x, y, _int(attrs.get("width", 1)), "east")

    elif name == "Constant":
        P["out"] = (x, y, _int(attrs.get("width", 1)), "east")

    elif name == "Text":
        pass

    else:
        raise ValueError(f"未支持的元件 {name}")
    return P


# ---------------------------------------------------------------- 元件包围盒
def bounds(name, loc, attrs):
    """返回 (x0, y0, x1, y1)，用于防重叠。"""
    x, y = loc

    if name == "Pin":
        # 引脚的图形比端口大，但 10px 间距排列是常见画法；
        # 用端口点附近的小盒做防重叠，避免相邻引脚互相误报。
        return (x - 5, y - 5, x + 5, y + 5)

    if name == "Splitter":
        br = splitter_branches(attrs)
        ys = [b[1] for b in br] or [0]
        return (x - 30, y + min(ys) - 10, x + 30, y + max(ys) + 10)

    if name == "RAM":
        dw = _int(attrs.get("dataWidth", 8))
        return (x, y, x + 240, y + 90 + 20 * min(8, dw))

    if name == "ROM":
        dw = _int(attrs.get("dataWidth", 8))
        return (x, y, x + 240, y + 60 + 20 * min(8, dw))

    if name == "Register":
        return (x, y, x + 60, y + 90)

    if name == "D Flip-Flop":
        return (x - 10, y, x + 50, y + 60)

    if name == "Counter":
        w = _int(attrs.get("width", 8))
        sw = 150 + _java_div(w - 8, 5) * 10
        bits_per_row = 1 if w <= 8 else 4 if w <= 32 else 8
        rows = (w + bits_per_row - 1) // bits_per_row
        return (x, y, x + sw + 40, y + 110 + 20 * rows)

    if name == "Comparator" or name == "Shifter" or name == "Subtractor" \
            or name == "Negator" or name == "Multiplier" or name == "Bit Extender":
        return (x - 40, y - 20, x, y + 20)

    if name == "Adder":
        return (x - 40, y - 30, x + 40, y + 30)

    if name == "Multiplexer":
        selb = _int(attrs.get("select", 1))
        n = 1 << selb
        if n == 2:
            return (x - 30, y - 20, x, y + 20)
        # wide MUX：宽度 40，高度 10N+20，输入从 -5N 到 +5N-10
        return (x - 40, y - 5 * n - 10, x, y + 5 * n + 10)

    if name == "Decoder":
        facing = str(attrs.get("facing", "east")).strip().lower()
        selloc = normalize_selloc(attrs)
        selw = _int(attrs.get("select", 1))
        outputs = 1 << selw
        if outputs == 2:
            bx0 = x - 20 if facing == "east" else x - 10
            bx1 = x + 10 if facing == "east" else x + 20
            if selloc == "tr":
                return (bx0, y - 5, bx1, y + 45)
            return (bx0, y - 45, bx1, y + 5)
        if selloc == "tr":
            return (x - 20, y - 10, x + 20, y + 10 * outputs + 10)
        return (x - 20, y - 10 * outputs - 10, x + 20, y + 10)

    if name == "Priority Encoder":
        facing = str(attrs.get("facing", "east")).strip().lower()
        selw = _int(attrs.get("select", 3))
        n = 1 << selw
        if facing == "east":
            return (x - 40, y - 5 * n, x, y + 5 * n + 10)
        return (x, y - 5 * n, x + 40, y + 5 * n + 10)

    if name == "BitSelector":
        facing = str(attrs.get("facing", "east")).strip().lower()
        if facing == "east":
            return (x - 30, y - 15, x, y + 15)
        return (x, y - 15, x + 30, y + 15)

    if name in ("AND Gate", "OR Gate", "XOR Gate", "NAND Gate", "NOR Gate"):
        return (x - 50, y - 30, x + 10, y + 30)

    if name == "NOT Gate":
        return (x - 30, y - 20, x + 10, y + 20)

    if name == "Clock":
        return (x - 30, y - 10, x + 10, y + 10)

    if name == "Tunnel":
        text = str(attrs.get("label", ""))
        w = max(24, 8 * len(text))
        facing = str(attrs.get("facing", "west")).strip().lower()
        # facing=west（默认）标签向右伸；facing=east 标签向左伸
        if facing in ("east", "left"):
            return (x - w, y - 10, x + 6, y + 10)
        return (x - 6, y - 10, x + w, y + 10)

    if name == "Constant":
        return (x - 10, y - 10, x + 30, y + 10)

    if name == "Text":
        return (x, y, x + 600, y + 24)

    return (x - 20, y - 20, x + 20, y + 20)


def rom_contents(values, addr_width, data_width):
    """生成 ROM 的 contents 属性值（v2.0 raw 十六进制字）。

    例：rom_contents([0x11, 0x22], 2, 8) ->
        "addr/data: 2 8\n11 22"
    未给出的地址按 Logisim 行为补 0。
    """
    digits = max(1, (int(data_width) + 3) // 4)
    mask = (1 << int(data_width)) - 1
    words = [format(int(v) & mask, f"0{digits}x") for v in values]
    return f"addr/data: {int(addr_width)} {int(data_width)}\n" + " ".join(words)


# ---------------------------------------------------------------- 数据模型
@dataclass
class Comp:
    name: str
    attrs: dict = field(default_factory=dict)
    loc: tuple | None = None
    key: str = ""
    circuit: object | None = None   # Subcircuit 引用的子电路（Circuit）

    def ports(self):
        if self.loc is None:
            raise ValueError(f"元件 {self.key} 尚未布局（loc 为空），请先调用 place_columns 或设置 loc")
        if self.name == "Subcircuit":
            return subcircuit_ports(self.circuit, self.loc)
        return ports(self.name, self.loc, self.attrs)

    def bbox(self):
        if self.loc is None:
            raise ValueError(f"元件 {self.key} 尚未布局（loc 为空）")
        if self.name == "Subcircuit":
            return subcircuit_bounds(self.circuit, self.loc)
        return bounds(self.name, self.loc, self.attrs)


def subcircuit_pins(child):
    """子电路里所有 Pin 的信息：{key: (label, width, dir, loc)}。"""
    if child is None:
        raise ValueError("Subcircuit 没有引用子电路（circuit=...）")
    out = {}
    for c in child.comps:
        if c.name != "Pin":
            continue
        if c.loc is None:
            raise ValueError(f"子电路 {child.name} 的 Pin {c.key} 尚未布局")
        width = _int(c.attrs.get("width", 1))
        is_out = str(c.attrs.get("type", "")).strip().lower() == "output"
        label = str(c.attrs.get("label", "")).strip() or c.key
        out[c.key] = (label, width, "out" if is_out else "in", c.loc)
    return out


def subcircuit_port_defs(child):
    """校验并返回子电路外观端口定义。"""
    if child is None:
        raise ValueError("Subcircuit 没有引用子电路（circuit=...）")
    app = getattr(child, "appearance", None)
    if app is None:
        raise ValueError(f"子电路 {child.name} 没有自定义外观（appearance）；Subcircuit 需要它")
    if app.facing != "east":
        raise ValueError("自定义外观目前只支持 anchor facing='east'")
    pins = subcircuit_pins(child)
    ax, ay = app.anchor
    seen_pins = set()
    seen_names = set()
    defs = []
    for p in app.ports:
        if p.pin not in pins:
            raise ValueError(f"外观端口引用了不存在的 Pin：{p.pin}")
        if p.pin in seen_pins:
            raise ValueError(f"Pin {p.pin} 在外观里被暴露了多次")
        seen_pins.add(p.pin)
        label, width, expected_dir, _loc = pins[p.pin]
        if p.dir is not None and p.dir != expected_dir:
            raise ValueError(
                f"外观端口 {p.pin} 的 dir={p.dir}，但该 Pin 实际是 {expected_dir}")
        if label in seen_names:
            raise ValueError(f"子电路 {child.name} 的端口名重复：{label}")
        seen_names.add(label)
        defs.append({
            "name": label, "pin": p.pin,
            "offset": (p.x - ax, p.y - ay), "width": width,
            "dir": expected_dir, "x": p.x, "y": p.y,
        })
    missing = [k for k in pins if k not in seen_pins]
    if missing:
        raise ValueError(
            f"子电路 {child.name} 有 Pin 未在外观中暴露：{', '.join(missing)}")
    return defs


def subcircuit_ports(child, loc):
    x, y = loc
    P = {}
    for d in subcircuit_port_defs(child):
        dx, dy = d["offset"]
        facing = "east" if d["dir"] == "out" else "west"
        P[d["name"]] = (x + dx, y + dy, d["width"], facing)
    return P


def subcircuit_bounds(child, loc):
    if child is None:
        raise ValueError("Subcircuit 没有引用子电路（circuit=...）")
    app = getattr(child, "appearance", None)
    if app is None:
        raise ValueError(f"子电路 {child.name} 没有自定义外观（appearance）")
    x, y = loc
    x0, y0, x1, y1 = app.offset_bbox()
    return (x + x0, y + y0, x + x1, y + y1)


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
        self.appearance = None   # 可选：lc.Appearance（子电路自定义外观）

    def set_appearance(self, appearance=None, anchor=(0, 0)):
        """给电路设置自定义外观；不传 appearance 时新建一个空外观。"""
        if appearance is None:
            from .appearance import Appearance
            appearance = Appearance(anchor=anchor)
        self.appearance = appearance
        return appearance

    # ---- 元件 ----
    def add(self, name, key, **attrs):
        if any(c.key == key for c in self.comps):
            raise ValueError(f"元件 key 重复：{key}")
        if name == "Subcircuit":
            child = attrs.pop("circuit", None)
            if child is None:
                raise ValueError("Subcircuit 需要 circuit=子电路")
            facing = str(attrs.pop("facing", "east")).strip().lower()
            if facing != "east":
                raise ValueError("Subcircuit 目前只支持 facing='east'")
            c = Comp(name, attrs, key=key, circuit=child)
            self.comps.append(c)
            return c
        # 兼容写法/默认值归一
        if name == "Splitter" and "bits" in attrs:
            bits = attrs.pop("bits")
            for i, v in enumerate(bits):
                attrs.setdefault(f"bit{i}", "none" if v is None else v)
        if name in ("Decoder", "BitSelector"):
            if "selectLoc" in attrs:
                attrs["selloc"] = attrs.pop("selectLoc")
            if "selloc" in attrs:
                attrs["selloc"] = normalize_selloc(attrs)
        if name == "Pin":
            # 输出引脚默认朝左；和 ports() 的建模保持一致
            if str(attrs.get("type", "")).strip().lower() == "output":
                attrs.setdefault("facing", "west")
        if name == "RAM":
            attrs.setdefault("databus", "bibus")
        if name == "Counter":
            # Logisim 的 max 默认值不会随 width 自动变大；这里补成满量程
            attrs.setdefault("max", (1 << _int(attrs.get("width", 8))) - 1)
        c = Comp(name, attrs, key=key)
        self.comps.append(c)
        return c

    def add_subcircuit(self, key, child, **attrs):
        """添加一个子电路黑盒实例（等价于 c.add("Subcircuit", key, circuit=child)）。"""
        return self.add("Subcircuit", key, circuit=child, **attrs)

    def find(self, key):
        for c in self.comps:
            if c.key == key:
                return c
        raise KeyError(key)

    # ---- 网络声明 ----
    def net(self, name, *terms):
        self.nets.append(Net(name, list(terms)))

    # ---- 线段的便捷写法 ----
    def h(self, x1, x2, y, tag=None):
        """水平线段（闭区间）。"""
        self.wires.append(("h", x1, x2, y, tag) if tag is not None else ("h", x1, x2, y))

    def v(self, y1, y2, x, tag=None):
        """竖直线段（闭区间）。"""
        self.wires.append(("v", y1, y2, x, tag) if tag is not None else ("v", y1, y2, x))


# ---------------------------------------------------------------- 列式布局
def place_columns(circuit, columns, x0=100, y0=120, col_gap=140, row_gap=60, stagger=None):
    """columns: [[key, ...], ...]；同列元件按顺序纵向排列，列宽取该列最宽者。

    stagger={列号: 像素} 让同一列第 i 个元件右移 i*像素，用于错开竖线；
    列宽会把这个偏移算进去，避免压到下一列。
    """
    def snap(v):
        return int(round(v / GRID)) * GRID

    x = x0
    stagger = stagger or {}
    for ci, col in enumerate(columns):
        comps = [circuit.find(k) for k in col]
        if not comps:
            x += col_gap
            continue
        y = y0
        step = int(stagger.get(ci, 0))
        max_right = x
        for i, c in enumerate(comps):
            bx0, by0, _bx1, _by1 = bounds(c.name, (0, 0), c.attrs)
            # 让包围盒左上角尽量落在 (x + i*step, y)；
            # 但 loc 必须落在 10 网格上，所以最后再 snap 一次。
            c.loc = (snap(x + i * step - bx0), snap(y - by0))
            bb = c.bbox()
            max_right = max(max_right, bb[2])
            y = bb[3] + row_gap
        x = max_right + col_gap
    return circuit


# ---------------------------------------------------------------- 自动布线（beta）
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
    k1, lo1, hi1, f1 = new[:4]
    for raw in segs:
        k2, lo2, hi2, f2 = raw[:4]
        if k1 == k2 and f1 == f2:
            if not (hi1 < lo2 or hi2 < lo1):
                return True
            continue
        for (px, py) in ((lo1, f1) if k1 == 'h' else (f1, lo1),
                         (hi1, f1) if k1 == 'h' else (f1, hi1)):
            if k2 == 'h' and py == f2 and lo2 < px < hi2:
                return True
            if k2 == 'v' and px == f2 and lo2 < py < hi2:
                return True
        for (px, py) in ((lo2, f2) if k2 == 'h' else (f2, lo2),
                         (hi2, f2) if k2 == 'h' else (f2, hi2)):
            if k1 == 'h' and py == f1 and lo1 < px < hi1:
                return True
            if k1 == 'v' and px == f1 and lo1 < py < hi1:
                return True
    return False


def route(circuit, margin=40, step=10, verbose=True):
    """通道式正交布线：每个网络独占一条水平通道（y 唯一），终端用竖线接入。

    注意：这是 beta 实现，只适合简单扇出；复杂电路请用显式线段 + net()。
    """
    segs = []
    warns = []
    boxes = [(c.key, c.bbox()) for c in circuit.comps if c.name != 'Text']

    def body_blocked(seg, skip_keys):
        k, lo, hi, f = seg[:4]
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

    plans = []
    for net in circuit.nets:
        pts, keys = [], set()
        for key, pname in net.terms:
            c = circuit.find(key)
            try:
                px, py, w, facing = c.ports()[pname]
            except KeyError:
                raise ValueError(f"网络 {net.name}: 元件 {key} 没有端口 {pname}")
            pts.append((px, py))
            keys.add(key)
        if not pts:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        plans.append({'net': net, 'pts': pts, 'keys': keys, 'minx': min(xs), 'maxx': max(xs),
                      'miny': min(ys), 'maxy': max(ys)})

    plans.sort(key=lambda d: (d['miny'], d['minx']))

    for plan in plans:
        net, pts, keys = plan['net'], plan['pts'], plan['keys']
        done = False
        for attempt in range(80):
            lane = plan['maxy'] + margin + attempt * step
            trunk = ('h', plan['minx'], plan['maxx'], lane)
            if body_blocked(trunk, keys) or _conflict(trunk, segs):
                continue
            by_x = {}
            for (px, py) in pts:
                by_x[px] = min(by_x.get(px, py), py)
            risers = []
            ok = True
            for px, top in sorted(by_x.items()):
                if top == lane:
                    continue
                placed_r = False
                r = ('v', min(top, lane), max(top, lane), px)
                if not body_blocked(r, keys) and not _conflict(r, segs + risers):
                    risers.append(r)
                    placed_r = True
                else:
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
