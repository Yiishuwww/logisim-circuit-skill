# -*- coding: utf-8 -*-
"""无界面把 .circ 导出为 PNG（用 Logisim 自己的绘制器）。

原理：tools/render/RenderCirc.class 加载工程并逐个电路 draw 到 BufferedImage。
必须加 -Djava.awt.headless=true，并且 renderer 末尾调用 System.exit(0)
（否则 AWT 事件线程会让 JVM 不退出）。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from .verify import ASSET_ROOT, find_java, find_logisim_jar

RENDER_DIR = ASSET_ROOT / "tools" / "render"
PREFS_JAR = ASSET_ROOT / "tools" / "prefs.jar"


def render_project(circ_file, out_dir, scale=2.0, *, jar=None, java=None, timeout=90):
    """把工程里所有电路渲染为 <out_dir>/<circuit>.png，返回 PNG 路径列表。"""
    circ = Path(circ_file).expanduser()
    if not circ.is_file():
        raise FileNotFoundError(f"电路文件不存在：{circ}")
    out = Path(out_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    if not (RENDER_DIR / "RenderCirc.class").is_file():
        raise FileNotFoundError(
            f"缺少渲染器：{RENDER_DIR / 'RenderCirc.class'}（用 tools/render/RenderCirc.java 编译）")

    jar_path = find_logisim_jar(jar)
    java_exe = find_java(java)
    cp_parts = [str(RENDER_DIR)]
    if PREFS_JAR.is_file():
        cp_parts.append(str(PREFS_JAR))
    cp_parts.append(str(jar_path))
    cp = os.pathsep.join(cp_parts)
    cmd = [java_exe, "-Djava.awt.headless=true",
           "-Djava.util.prefs.PreferencesFactory=MemPrefsFactory",
           "-cp", cp, "RenderCirc", str(circ), str(out), str(scale)]
    try:
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as e:
        msg = e.stdout or ""
        if isinstance(msg, bytes):
            msg = msg.decode("utf-8", "replace")
        raise RuntimeError(f"PNG 导出超时（{timeout}s）：{msg}") from e
    except OSError as e:
        raise RuntimeError(f"无法启动 Java：{e}") from e

    text = proc.stdout or ""
    if proc.returncode != 0:
        raise RuntimeError(f"PNG 导出失败（exit {proc.returncode}）：\n{text[-2000:]}")
    paths = []
    for m in re.finditer(r"rendered .* -> (.+)$", text, re.M):
        p = Path(m.group(1).strip())
        # Java 在 Windows 上按本地代码页打印路径，而这里按 UTF-8 解码 text。
        # 项目或输出目录含中文时，stdout 路径会变成乱码（PNG 本身已正常写出）。
        # 只接受确实存在的路径，随后用输出目录里的 PNG 兜底。
        if p.is_file():
            paths.append(p)
    if not paths:
        # 兜底：按实际输出文件找（包括 stdout 路径受本地代码页影响的情况）
        for p in sorted(out.glob("*.png")):
            paths.append(p)
    if not paths:
        raise RuntimeError(f"渲染器没有产出 PNG：\n{text[-2000:]}")
    return paths


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="无界面导出 .circ 的 PNG")
    ap.add_argument("circ_file")
    ap.add_argument("out_dir")
    ap.add_argument("--scale", type=float, default=2.0)
    ap.add_argument("--jar")
    ap.add_argument("--java")
    ap.add_argument("--timeout", type=int, default=90)
    args = ap.parse_args(argv)
    for p in render_project(args.circ_file, args.out_dir, args.scale,
                            jar=args.jar, java=args.java, timeout=args.timeout):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
