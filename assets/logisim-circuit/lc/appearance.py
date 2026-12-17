# -*- coding: utf-8 -*-
"""子电路自定义外观（Logisim `<appear>` SVG 画布）的 Python 模型。

坐标是外观画布坐标；父电路里子电路实例的端口偏移 =
(circ-port 坐标 - circ-anchor 坐标)。支持 Logisim 5.0.0 的常见 SVG 形状：
rect / round-rect / text / line / ellipse / polygon / polyline。
"""
from __future__ import annotations

from dataclasses import dataclass, field

_NAMED_COLORS = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000",
    "green": "#00aa00", "blue": "#0000ff", "yellow": "#ffff00",
    "orange": "#ff9900", "gray": "#808080", "grey": "#808080",
    "cyan": "#00ffff", "magenta": "#ff00ff", "brown": "#996633",
    "pink": "#ffcccc", "lightgray": "#d3d3d3", "lightgrey": "#d3d3d3",
}


def norm_color(value):
    """把颜色归一成 #rrggbb；None / 'none' 返回 None。"""
    if value is None:
        return None
    s = str(value).strip().lower()
    if s in ("", "none"):
        return None
    if s in _NAMED_COLORS:
        return _NAMED_COLORS[s]
    if len(s) == 7 and s.startswith("#"):
        try:
            int(s[1:], 16)
            return s
        except ValueError:
            pass
    raise ValueError(f"颜色必须是 #rrggbb 或常见颜色名：{value!r}")


@dataclass
class Shape:
    kind: str
    attrs: dict = field(default_factory=dict)

    def bbox(self):
        a = self.attrs
        k = self.kind
        if k == "rect":
            return (a["x"], a["y"], a["x"] + a["width"], a["y"] + a["height"])
        if k == "ellipse":
            return (a["cx"] - a["rx"], a["cy"] - a["ry"],
                    a["cx"] + a["rx"], a["cy"] + a["ry"])
        if k == "line":
            return (min(a["x1"], a["x2"]), min(a["y1"], a["y2"]),
                    max(a["x1"], a["x2"]), max(a["y1"], a["y2"]))
        if k in ("polygon", "polyline"):
            xs = [p[0] for p in a["points"]]
            ys = [p[1] for p in a["points"]]
            return (min(xs), min(ys), max(xs), max(ys))
        if k == "text":
            size = a["font_size"]
            # 粗略估算文字宽度：中文按 1 个字号，ASCII 按 0.6 个字号
            width = sum(size if ord(ch) > 0x2E80 else 0.6 * size for ch in a["text"])
            height = size * 1.2
            h, v = a["halign"], a["valign"]
            if h == "start":
                x0, x1 = a["x"], a["x"] + width
            elif h == "end":
                x0, x1 = a["x"] - width, a["x"]
            else:
                x0, x1 = a["x"] - width / 2, a["x"] + width / 2
            if v == "top":
                y0, y1 = a["y"], a["y"] + height
            elif v == "bottom":
                y0, y1 = a["y"] - height, a["y"]
            else:
                y0, y1 = a["y"] - height / 2, a["y"] + height / 2
            return (x0, y0, x1, y1)
        return (a.get("x", 0), a.get("y", 0), a.get("x", 0), a.get("y", 0))


@dataclass
class AppearancePort:
    pin: str          # 子电路里 Pin 元件的 key
    x: int
    y: int
    dir: str | None = None   # 'in' / 'out'；None 时按 Pin 类型推导


class Appearance:
    """一个 Circuit 的自定义外观。用 `c.appearance = lc.Appearance()` 挂到电路上。"""

    def __init__(self, anchor=(0, 0), facing="east"):
        ax, ay = int(anchor[0]), int(anchor[1])
        if ax % 10 or ay % 10:
            raise ValueError(f"外观 anchor 必须在 10 网格上：{anchor!r}")
        self.anchor = (ax, ay)
        self.facing = str(facing).lower()
        if self.facing != "east":
            raise ValueError("自定义外观目前只支持 facing='east'")
        self.shapes: list[Shape] = []
        self.ports: list[AppearancePort] = []

    # ---- 形状 ----
    def rect(self, x, y, width, height, *, fill=None, stroke="#000000",
             stroke_width=1, radius=0):
        if radius:
            self.shapes.append(Shape("rect", {
                "x": int(x), "y": int(y), "width": int(width), "height": int(height),
                "rx": int(radius), "ry": int(radius),
                "fill": norm_color(fill), "stroke": norm_color(stroke),
                "stroke_width": int(stroke_width)}))
        else:
            self.shapes.append(Shape("rect", {
                "x": int(x), "y": int(y), "width": int(width), "height": int(height),
                "fill": norm_color(fill), "stroke": norm_color(stroke),
                "stroke_width": int(stroke_width)}))
        return self

    def text(self, x, y, text, *, size=16, fill="#000000", bold=False,
             italic=False, family="SansSerif", halign="middle", valign="middle"):
        if halign not in ("start", "middle", "end"):
            raise ValueError("text halign 只能是 start/middle/end")
        if valign not in ("top", "middle", "bottom"):
            raise ValueError("text valign 只能是 top/middle/bottom")
        self.shapes.append(Shape("text", {
            "x": int(x), "y": int(y), "text": str(text),
            "font_size": int(size), "font_family": str(family),
            "bold": bool(bold), "italic": bool(italic),
            "fill": norm_color(fill) or "#000000",
            "halign": halign, "valign": valign}))
        return self

    def line(self, x1, y1, x2, y2, *, stroke="#000000", stroke_width=1):
        self.shapes.append(Shape("line", {
            "x1": int(x1), "y1": int(y1), "x2": int(x2), "y2": int(y2),
            "stroke": norm_color(stroke) or "#000000",
            "stroke_width": int(stroke_width)}))
        return self

    def ellipse(self, cx, cy, rx, ry, *, fill=None, stroke="#000000", stroke_width=1):
        self.shapes.append(Shape("ellipse", {
            "cx": int(cx), "cy": int(cy), "rx": int(rx), "ry": int(ry),
            "fill": norm_color(fill), "stroke": norm_color(stroke),
            "stroke_width": int(stroke_width)}))
        return self

    def polygon(self, points, *, fill=None, stroke="#000000", stroke_width=1):
        self.shapes.append(Shape("polygon", {
            "points": [(int(x), int(y)) for x, y in points],
            "fill": norm_color(fill), "stroke": norm_color(stroke),
            "stroke_width": int(stroke_width)}))
        return self

    def polyline(self, points, *, stroke="#000000", stroke_width=1):
        self.shapes.append(Shape("polyline", {
            "points": [(int(x), int(y)) for x, y in points],
            "stroke": norm_color(stroke) or "#000000",
            "stroke_width": int(stroke_width)}))
        return self

    # ---- 端口 ----
    def port(self, pin, x, y, dir=None):
        """把子电路里的 Pin（按 key）暴露到外观的 (x, y) 位置。"""
        if dir is not None and dir not in ("in", "out"):
            raise ValueError("port dir 只能是 'in' / 'out' / None")
        xi, yi = int(x), int(y)
        if xi % 10 or yi % 10:
            raise ValueError(f"外观端口坐标必须在 10 网格上：({xi},{yi})")
        self.ports.append(AppearancePort(str(pin), xi, yi, dir))
        return self

    # ---- 几何 ----
    def bbox(self):
        """外观画布坐标下的包围盒 (x0, y0, x1, y1)，含形状、端口点和锚点。"""
        xs0, ys0, xs1, ys1 = [], [], [], []
        for s in self.shapes:
            x0, y0, x1, y1 = s.bbox()
            xs0.append(x0); ys0.append(y0); xs1.append(x1); ys1.append(y1)
        for p in self.ports:
            xs0.append(p.x); ys0.append(p.y); xs1.append(p.x); ys1.append(p.y)
        xs0.append(self.anchor[0]); ys0.append(self.anchor[1])
        xs1.append(self.anchor[0]); ys1.append(self.anchor[1])
        return (min(xs0), min(ys0), max(xs1), max(ys1))

    def offset_bbox(self):
        ax, ay = self.anchor
        x0, y0, x1, y1 = self.bbox()
        return (x0 - ax, y0 - ay, x1 - ax, y1 - ay)


def box_appearance(circuit, *, title=None, fill="#ffe599", stroke="#000000",
                   stroke_width=2, width=None, port_gap=20, padding=20,
                   text_color="#000000", font_size=16):
    """给子电路自动生成一个简单的彩色方块外观。

    输入 Pin 放在左边、输出 Pin 放在右边（按 Pin 在电路里的顺序），
    可选在正中间加标题。返回 Appearance 并挂到 circuit.appearance。
    例：lc.box_appearance(regfile, title="RegFile", fill="#ffe599")
    """
    pins = [c for c in circuit.comps if c.name == "Pin"]
    if not pins:
        raise ValueError(f"电路 {circuit.name} 没有 Pin，无法生成外观端口")
    def is_out(c):
        return str(c.attrs.get("type", "")).strip().lower() == "output"
    inputs = [c for c in pins if not is_out(c)]
    outputs = [c for c in pins if is_out(c)]
    n = max(len(inputs), len(outputs), 1)
    height = max(60, 2 * padding + (n - 1) * port_gap)
    height = int(round(height / 10) * 10)
    if width is None:
        title_w = 0 if not title else int(sum(font_size if ord(ch) > 0x2E80 else 0.6 * font_size
                                                 for ch in str(title)))
        width = max(160, title_w + 2 * padding, 140)
        width = int(round(width / 10) * 10)
    app = Appearance(anchor=(0, 0))
    app.rect(0, 0, width, height, fill=fill, stroke=stroke, stroke_width=stroke_width)
    if title:
        app.text(width // 2, height // 2, str(title), size=font_size,
                 fill=text_color, bold=True)

    def place(group, x, dir_):
        m = len(group)
        if m == 0:
            return
        start = (height - (m - 1) * port_gap) // 2
        for i, pin in enumerate(group):
            y = int(round((start + i * port_gap) / 10) * 10)
            app.port(pin.key, x, y, dir_)
    place(inputs, 0, "in")
    place(outputs, width, "out")
    circuit.appearance = app
    return app
