# -*- coding: utf-8 -*-
"""用 Logisim Evolution 自带的 test-vector 真跑电路。

重要事实（5.0.0 实测）：
  * 必须带 prefs 垫片（tools/prefs.jar），否则会弹 Preferences 相关对话框；
  * **不能**加 -Djava.awt.headless=true（测试向量模式会构造菜单栏，直接 HeadlessException）；
  * Logisim 在向量失败/格式错误时**退出码仍然是 0**，必须解析输出里的
    "Passed : N, Failed : M"（或中文“通过：N，失败：M”）。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ASSET_ROOT = Path(__file__).resolve().parent.parent
PREFS_JAR = ASSET_ROOT / "tools" / "prefs.jar"


# ---------------------------------------------------------------- 查找工具
def _is_logisim_jar(p: Path) -> bool:
    name = p.name.lower()
    return p.is_file() and name.endswith(".jar") and "logisim-evolution" in name


def _search_jar(root: Path, max_depth=4):
    """在 root 下浅层搜索 logisim-evolution*.jar（避免全盘递归）。"""
    root = Path(root)
    if not root.exists():
        return
    queue = [(root, 0)]
    while queue:
        d, depth = queue.pop(0)
        try:
            for child in d.iterdir():
                if child.is_file() and _is_logisim_jar(child):
                    yield child
                elif child.is_dir() and depth < max_depth and not child.name.startswith("."):
                    queue.append((child, depth + 1))
        except (PermissionError, OSError):
            continue


def find_logisim_jar(explicit=None) -> Path:
    """寻找 logisim-evolution-*-all.jar。

    优先级：显式参数 > 环境变量 LOGISIM_JAR/LOGISIM_HOME > 常见安装位置。
    """
    if explicit:
        p = Path(explicit).expanduser()
        if p.is_dir():
            hits = sorted(_search_jar(p), key=lambda q: q.stat().st_mtime, reverse=True)
            if hits:
                return hits[0]
        elif p.is_file() and p.suffix.lower() == ".jar":
            return p
        raise FileNotFoundError(f"找不到 Logisim jar：{p}")

    env_jar = os.environ.get("LOGISIM_JAR")
    if env_jar:
        p = Path(env_jar).expanduser()
        if p.is_file():
            return p
    env_home = os.environ.get("LOGISIM_HOME")
    if env_home:
        hits = sorted(_search_jar(Path(env_home)), key=lambda q: q.stat().st_mtime, reverse=True)
        if hits:
            return hits[0]

    home = Path.home()
    roots = [
        home / "Documents" / "logisim-evolution",
        home / "AppData" / "Local" / "Programs",
        Path("C:/Program Files"),
        Path("C:/Program Files (x86)"),
        Path("D:/anzhuangbao"),
        Path("D:/tools"),
        Path("/usr/share"),
        Path("/usr/local/share"),
        Path("/opt"),
    ]
    hits = []
    for root in roots:
        hits.extend(_search_jar(root, max_depth=4))
    if hits:
        # 优先 5.x / 文件名最大的
        hits.sort(key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
        return hits[0]

    which = shutil.which("logisim-evolution") or shutil.which("logisim")
    if which:
        w = Path(which).resolve()
        for parent in [w.parent, *w.parents[:3]]:
            cand = list(_search_jar(parent, max_depth=2))
            if cand:
                return sorted(cand, key=lambda p: p.stat().st_mtime, reverse=True)[0]

    raise FileNotFoundError(
        "找不到 logisim-evolution 的 jar。请设置环境变量 LOGISIM_JAR 指向 "
        "logisim-evolution-*-all.jar（例如 D:/anzhuangbao/logisim-evolution/app/"
        "logisim-evolution-5.0.0-all.jar），或把它作为参数传入。")


def find_java(explicit=None) -> str:
    if explicit:
        return str(explicit)
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        exe = Path(java_home) / "bin" / ("java.exe" if os.name == "nt" else "java")
        if exe.is_file():
            return str(exe)
    java = shutil.which("java")
    if java:
        return java
    raise FileNotFoundError("找不到 java；请安装 JDK/JRE 并加入 PATH，或设置 JAVA_HOME。")


# ---------------------------------------------------------------- 结果
@dataclass
class VerifyResult:
    passed: int = 0
    failed: int = 0
    ok: bool = False
    returncode: int | None = None
    output: str = ""
    errors: list[str] = field(default_factory=list)
    reason: str = ""

    def __str__(self):
        if self.ok:
            return f"验证通过：{self.passed} 个向量全部通过"
        if self.passed or self.failed:
            return f"验证失败：通过 {self.passed}，失败 {self.failed}"
        return f"验证失败：{self.reason or '未得到测试结果'}"


# ---------------------------------------------------------------- 运行
def run_test_vectors(circuit_name, test_vector, circ_file, *,
                     jar=None, java=None, prefs_jar=None, timeout=120) -> VerifyResult:
    """运行 `logisim -w <circuit> <tv> <circ>` 并解析结果。"""
    tv = Path(test_vector).expanduser()
    cf = Path(circ_file).expanduser()
    if not tv.is_file():
        raise FileNotFoundError(f"测试向量文件不存在：{tv}")
    if not cf.is_file():
        raise FileNotFoundError(f"电路文件不存在：{cf}")

    jar_path = find_logisim_jar(jar)
    java_exe = find_java(java)
    prefs = Path(prefs_jar).expanduser() if prefs_jar else PREFS_JAR
    if not prefs.is_file():
        raise FileNotFoundError(
            f"缺少 prefs 垫片：{prefs}。它用于在无法写注册表/Preferences 的环境中启动 Logisim。")

    cp = os.pathsep.join([str(prefs), str(jar_path)])
    cmd = [
        java_exe,
        "-Djava.util.prefs.PreferencesFactory=MemPrefsFactory",
        "-Duser.language=en",
        "-Duser.country=US",
        "-cp", cp,
        "com.cburch.logisim.Main",
        "-o", "en",
        "-w", str(circuit_name), str(tv), str(cf),
    ]

    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "")
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return VerifyResult(ok=False, output=out, reason=f"运行超时（{timeout}s）")
    except OSError as e:
        return VerifyResult(ok=False, reason=f"无法启动 Java：{e}")

    out = proc.stdout or ""
    m = re.search(r"Passed\s*:\s*(\d+)\s*,\s*Failed\s*:\s*(\d+)", out, re.I)
    if m is None:
        m = re.search(r"通过\s*[:：]\s*(\d+)\s*[，,]\s*失败\s*[:：]\s*(\d+)", out)

    result = VerifyResult(returncode=proc.returncode, output=out)
    if m is not None:
        result.passed, result.failed = int(m.group(1)), int(m.group(2))
        result.ok = (result.failed == 0 and result.passed > 0 and proc.returncode == 0)
        if not result.ok and result.failed == 0:
            result.reason = "测试统计异常（没有通过的向量）"
    else:
        # 常见错误：电路名不对、向量格式错、引脚不匹配
        patterns = [
            (r"Circuit '([^']+)' not found", "找不到电路"),
            (r"Test Vector data format error[:：]\s*(.*)", "测试向量格式错误"),
            (r"Column (\S+) has no matching pin", "测试向量的列没有对应引脚"),
            (r"加载测试向量出错[:：]\s*(.*)", "加载测试向量出错"),
            (r"准备测试向量出错[:：]\s*(.*)", "准备测试向量出错"),
        ]
        for pat, label in patterns:
            mm = re.search(pat, out)
            if mm:
                result.reason = f"{label}: {mm.group(1) if mm.groups() else ''}".strip()
                break
        if not result.reason:
            tail = "\n".join(out.strip().splitlines()[-8:])
            result.reason = "未得到 Passed/Failed 统计" + (f"：{tail}" if tail else "")

    # 收集向量级的错误行
    for line in out.splitlines():
        if re.search(r"(Error on test vector|出错[:：]|expected|Error:)", line):
            s = line.strip()
            if s and s not in result.errors:
                result.errors.append(s)
    return result


def verify(*args, **kwargs) -> VerifyResult:
    """run_test_vectors 的别名。"""
    return run_test_vectors(*args, **kwargs)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="用 Logisim test-vector 验证 .circ")
    ap.add_argument("circuit", help="电路名（.circ 里的 circuit name）")
    ap.add_argument("test_vector", help="测试向量文件")
    ap.add_argument("circ_file", help=".circ 工程文件")
    ap.add_argument("--jar", help="logisim-evolution-*-all.jar 路径")
    ap.add_argument("--java", help="java 可执行文件路径")
    ap.add_argument("--timeout", type=int, default=120)
    args = ap.parse_args(argv)

    r = run_test_vectors(args.circuit, args.test_vector, args.circ_file,
                         jar=args.jar, java=args.java, timeout=args.timeout)
    print(r)
    if r.errors:
        for e in r.errors[:12]:
            print("  -", e)
    if not r.ok:
        tail = "\n".join(r.output.strip().splitlines()[-12:])
        if tail:
            print("---- Logisim 输出 ----")
            print(tail)
    return 0 if r.ok else 1


if __name__ == "__main__":
    sys.exit(main())
