# -*- coding: utf-8 -*-
"""lc：Logisim Evolution 电路自动布局/走线/校验/验证。"""
from .core import (Circuit, Comp, Net, place_columns, route, ports, bounds,
                   splitter_bits, splitter_branches, normalize_selloc,
                   rom_contents, GRID)
from .appearance import Appearance, AppearancePort, Shape, box_appearance
from .emit import (emit_project, emit, validate, validate_report,
                   ValidationReport, TOOL_LIB)


def find_logisim_jar(*args, **kwargs):
    from .verify import find_logisim_jar as f
    return f(*args, **kwargs)


def find_java(*args, **kwargs):
    from .verify import find_java as f
    return f(*args, **kwargs)


def run_test_vectors(*args, **kwargs):
    """运行 Logisim test-vector；见 lc.verify 模块。"""
    from .verify import run_test_vectors as f
    return f(*args, **kwargs)


def verify_circuit(*args, **kwargs):
    """run_test_vectors 的别名（避免和 lc.verify 模块同名）。"""
    return run_test_vectors(*args, **kwargs)


def render_project(*args, **kwargs):
    """无界面导出 PNG；见 lc.render 模块。"""
    from .render import render_project as f
    return f(*args, **kwargs)


__all__ = [
    "Circuit", "Comp", "Net", "place_columns", "route", "ports", "bounds",
    "splitter_bits", "splitter_branches", "normalize_selloc", "rom_contents", "GRID",
    "Appearance", "AppearancePort", "Shape", "box_appearance",
    "emit_project", "emit", "validate", "validate_report", "ValidationReport",
    "TOOL_LIB",
    "find_logisim_jar", "find_java", "run_test_vectors", "verify_circuit",
    "render_project",
]
