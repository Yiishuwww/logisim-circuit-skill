# 构建 → 校验 → 验证 → 出图

## 1. 构建

```python
import lc

c = lc.Circuit("Cache", main=True)
c.add("Pin", "A", width=7, label="A")
c.add("RAM", "D", addrWidth=5, dataWidth=32, label="D")   # RAM 默认 databus=bibus
c.add("Register", "V", width=8, label="V")
c.add("Counter", "LRU", width=2, label="LRU")
c.add("Tunnel", "CLK1", label="CLK", width=1)
lc.place_columns(c, [["A"], ["D"], ["V"], ["LRU"]],
                 x0=120, y0=140, col_gap=160)
c.h(140, 700, 150)                       # 或者 c.wires.append(("h", x1, x2, y))
c.net("A", ("A", "p"), ("D", "A"))
```

要点：

- `place_columns(c, columns, x0, y0, col_gap, row_gap, stagger={列号: 像素})`：
  每列元件纵向排开，列宽取最宽元件；`stagger` 让同一列第 i 个元件右移 `i*像素`，
  用于错开竖线。列宽已经把 stagger 算进去。
- `c.h(x1, x2, y)` / `c.v(y1, y2, x)` 是水平/竖直线段的便捷写法（闭区间），
  可选第 5 个参数 `tag` 只给校验器看，不会写进 `.circ`。
- 坐标必须是 10 的整数倍；线段端点要落在端口、另一条线端点或（故意做 T 接时）线上。
- **Tunnel**：同名 `label` 全电路相连。长距离/多扇出信号优先用 Tunnel，图会干净很多。
- **分线器**：`bits=[...]` 可替代 `bit0=...` 的写法；`"none"` 丢弃该位。
  未指定位分配时按 Logisim 默认的**连续块**分配。
- **ROM**：`contents=lc.rom_contents([0x11, 0x22, ...], addrWidth, dataWidth)`。
- **Counter**：`width` 变化时尺寸会变；本库会自动把 `max` 补成 `2^width-1`。
- **子电路黑盒 / 自定义外观**：`top.add_subcircuit("U1", child)` + `child.set_appearance()`（或 `lc.box_appearance(child, title=..., fill=...)`）；子电路需要外观端口覆盖它的全部 Pin，详见 `references/geometry.md`。
- **RAM** 只支持 `databus="bibus"`、`enables="byte"`、`line="single"`、
  `clearpin=false`、同步触发；其他组合会在校验时明确报错。

一个更完整的例子见 `examples/demo_alu.py`（组合逻辑）和 `examples/demo_seq.py`（时序 + Tunnel 时钟）。

## 2. 校验

```python
report = lc.validate_report(c)       # 结构化结果
problems = lc.validate(c)            # 兼容旧 API，打印并返回问题列表
print(report.problems, report.warnings)
```

检查项：

- 元件包围盒重叠（Pin 用缩小后的盒子，允许 10px 间距排列）；
- 端口位宽不一致；
- 声明端口没有落在任何线段上（悬空）；
- 线段共线重叠 / 端点压在别的线上；
- **导线从端口中间穿过**（Logisim 会把它连上，极难排查）；
- 元件属性/几何不支持（例如 RAM 用了 `line=dual`）时给出可读错误；
- 分线器位分配非法、0 位宽分支提醒；
- 同名 Tunnel 位宽不一致；
- **视觉提示（warnings）**：导线穿过元件主体、Tunnel 标签与导线同侧重合（Tunnel facing 与端口 facing 相反即可）；
- **电气连通性**：同一网络的所有端口必须真的连在一起；不同网络不能通过导线/端口暗中相连。
  同名 Tunnel 是用户显式命名，**不算**短路；不同局部网段用不同 `net()` 名字（`A_cmp`、`A_mul`…）
  是正常写法。

> 校验通过 ≠ 逻辑正确，但能挡掉绝大多数“打开就是红叉/一片 E”的问题。

## 3. 用 test-vector 真跑

### 3.1 命令行

```bash
# 在 assets/logisim-circuit 目录下
python -m lc.verify <电路名> <向量文件> <工程.circ>
```

`lc.run_test_vectors(circuit_name, tv_path, circ_path)` 返回 `VerifyResult`：

```python
r = lc.run_test_vectors("AluDemo", "examples/tv_alu.txt", "demo_alu.circ")
print(r)                 # 验证通过：8 个向量全部通过
if not r.ok:
    print(r.output)      # 原始 Logisim 输出
```

本库会自动找 `logisim-evolution-*-all.jar`；找不到时设置环境变量：

```bash
set LOGISIM_JAR=D:\anzhuangbao\logisim-evolution\app\logisim-evolution-5.0.0-all.jar
```

### 3.2 为什么需要 prefs 垫片、为什么不能 headless

- 某些 Windows/沙箱环境中 `HKCU\Software\JavaSoft\Prefs` 不可写，Logisim 启动时
  `AppPreferences` 会抛 `AccessDenied` 并弹窗。`tools/prefs.jar` 提供内存版
  `PreferencesFactory`，启动参数：

```
-Djava.util.prefs.PreferencesFactory=MemPrefsFactory
```

- **不要加** `-Djava.awt.headless=true`：5.0.0 的 test-vector 模式仍会构造菜单栏，
  直接 `HeadlessException`。
- Logisim 在向量失败/格式错误时**退出码仍然是 0**，所以 `lc.verify` 一定解析输出里的
  `Passed : N, Failed : M`（或中文「通过：N，失败：M」），不只看返回码。

### 3.3 向量文件格式

```
A[4] B[4] op[2] ALU[4] gt eq lt <set> <seq>
0x3 0x5 00 0x8 0 0 1 1 1
```

- 第一行表头：`引脚名[位宽]`，位宽 1 可省略；表头必须与电路里的 Pin `label` 完全一致。
- 值：`0x` 十六进制、`0o` 八进制、二进制、十进制、`<DC>`（任意）、`<float>`。
- **二进制必须正好是列宽位数**；十进制不能有前导零（`2` 在 `A[2]` 列会报 “Too many bits”，
  写成 `10` 或 `0x2`）。
- 组合逻辑默认每条前复位；时序逻辑用 `<set>` / `<seq>`：同一个 set 内按 seq 执行、状态保持，
  新 set 开始前复位。`<set>=0` 且 `<seq>=0`/省略表示组合测试。
- 时序测试中，时钟可以是普通输入引脚（每步先 tick，再设输入并传播），
  也可以是 `<clk>` 表头对应的未命名 Clock 元件。
- 5.0.0 实测：组合向量和顺序向量都是**同一行设置输入、检查输出**（没有旧版本所谓的一步延迟）。
  如果失败，先让 `lc.verify` 打印实际值，再改期望值；不要凭旧经验整体下移一行。

### 3.4 打开工程时如果弹「XML 格式错误」

说明生成的文件本身不合法（常见：漏了 `<circuit>` 开标签、属性里的 `<`/`&` 未转义）。
先用 Python 验证：

```python
import xml.etree.ElementTree as ET
ET.parse("demo_alu.circ")     # 抛异常就说明 XML 坏了
```

## 4. 出图

```bash
python -m lc.render demo_alu.circ out_png --scale 2
```

- 原理：`tools/render/RenderCirc.class` 用 Logisim 自己的 `Circuit.draw` 画到 PNG。
- 必须加 `-Djava.awt.headless=true`（渲染器不构造菜单栏），并且渲染器末尾
  `System.exit(0)`（否则 AWT 线程会让 JVM 不退出）。
- API：`lc.render_project("demo_alu.circ", "out_png", scale=2.0)`，返回 PNG 路径列表。
- 报告截图建议：打开工程 → 点戳工具给输入 → `Simulate → Tick Once` → `File → Export As Image`；
  无界面导出不会主动驱动引脚（引脚默认值/上电状态）。

## 5. 已跑通的例子

| 例子 | 内容 | 验证 |
|---|---|---|
| `examples/demo_decode.py` | 32 位指令译码，2 个 Splitter → 7 个字段 | 4/4 |
| `examples/demo_alu.py` | 4 位 ALU：加/减/乘/移位 + 比较 + 一热码 + 零扩展，Tunnel 分发总线 | 8/8 |
| `examples/demo_seq.py` | D 触发器 + 4 位计数器，同名 Tunnel 分发时钟，顺序向量 | 8/8 |
| `examples/demo_ram.py` | 4 字×8 位 RAM 写入/同步读，含 volatile 初值 U | 6/6 |
| `examples/demo_custom_appearance.py` | 黄色 `Adder8` 子电路黑盒（`<appear>` 自定义外观），父电路只看到方块 | 4/4 |

运行方式（在 `assets/logisim-circuit` 下）：

```bash
python examples/demo_decode.py
python examples/demo_alu.py
python examples/demo_seq.py
python examples/demo_ram.py
python examples/demo_custom_appearance.py
```

`demo_alu.py` / `demo_seq.py` 如果找得到 Logisim jar，会自动跑对应 `tv_*.txt`。

## 6. 回归测试

```bash
python -m unittest discover -s tests -v
```

覆盖所有元件的端口坐标快照、分线器默认分布、连通性/短路/穿端口校验、XML 合法性、
ROM contents 换行、place_columns 不重叠。
