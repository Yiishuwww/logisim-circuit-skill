# 端口坐标表（Logisim Evolution 5.0.0，已核验）

坐标都是**相对 `loc`** 的网格偏移；`width` 是端口位宽。生成 `.circ` 时写绝对坐标 `loc + 偏移`。

> 核验方式：用 `tools/render/DumpPorts.class` 加载 Logisim，读取每个元件的真实 End 坐标；
> 下表与 5.0.0 逐项一致。Logisim 升级后可以重新跑 `DumpPorts` 对表：
>
> ```bash
> java -Djava.awt.headless=true -cp "tools/render;<logisim.jar>" DumpPorts probe.circ
> ```
>
> `appearance` 不同会改变端口位置，本库统一生成 `appearance="logisim_evolution"`（Pin 用 `NewPins`）。

## Pin
- 端口 `p`：`loc` 本身，位宽 = `width`（默认 1）。
- 属性：`width`、`label`、`facing`（`west` 表示输出朝左）、`type`（`output` 时为输出引脚）、`radix`（16 显示十六进制）、`initial`（上电初值，十进制）。
- 注意：引脚只能靠**导线**连接，把引脚摆在端口上不会连接。
- 相邻输出引脚按 10px 间距竖直排列是常见画法；本库的校验把 Pin 的防重叠盒缩到端口附近。

## Splitter（分线器）
- 单端 `in`：`loc`，位宽 = `incoming`。
- 默认（`facing="east"`, `appear="left"`, `spacing=1`）：`b_k` 在 `(loc.x+20, loc.y-10×fanout+10×k)`，`b0` 最上方。
- `facing="west"`（合并器常用）：`b_k` 在 `(loc.x-20, loc.y+10×(k+1))`，**`b0` 变成最靠近 `loc` 的那条**。
- `spacing=s`：分支间距变成 `10×s`；`appear=right/center` 会改变分支整体偏移，本库按 Logisim 公式计算。
- `bit0..bit(incoming-1)` 的 XML 值是 **0 基**分支号；`val="none"` 表示该位丢弃。
- 未写 `bitK` 时，Logisim 默认按**连续块**分配（fanout=2 / incoming=8 → 前 4 位进 b0，后 4 位进 b1），不是轮流分配。
- 分支位宽 = 该分支收到的输入位数。双向可用：分支当输入、单端当输出就是合并器。

## Register（寄存器，Memory 库）
`appearance="logisim_evolution"` 时 `loc` 是 60×90 方框左上角：

| 端口 | 偏移 | 位宽 |
|---|---|---|
| Q | (60, 30) | width |
| D | (0, 30) | width |
| clk | (0, 70) | 1 |
| clr | (30, 90) | 1 |
| en | (0, 50) | 1 |

属性：`width`（默认 8）、`trigger`（rising/falling/high/low）、`label`、`appearance`。
`clr` 高有效、异步清零；`en=0` 时保持。

## D Flip-Flop（D 触发器）
`loc` 不是左上角；包围盒 x-10..x+50、y..y+60。

| 端口 | 偏移 | 位宽 |
|---|---|---|
| D | (-10, 10) | 1 |
| clk | (-10, 50) | 1 |
| Q | (50, 10) | 1 |
| Qn | (50, 50) | 1 |
| R | (20, 60) | 1 |
| S | (20, 0) | 1 |

属性：`trigger`（默认 rising）、`label`、`appearance`。

## Counter（计数器，Memory 库）
`appearance="logisim_evolution"` 时尺寸随位宽变化：

```
W = 150 + ((width - 8) / 5) * 10     # Java 整数除法，向零截断
H = 110 + 20 * ceil(width / bitsPerRow)
bitsPerRow = 1 (width<=8) / 4 (<=32) / 8
```

| 端口 | 偏移 | 位宽 |
|---|---|---|
| Q | (W+40, 110)（width=1 时为 120） | width |
| D | (0, 同 Q 的 y) | width |
| clk | (0, 80) | 1 |
| clr | (0, 20) | 1 |
| ld | (0, 30) | 1 |
| ud | (0, 50) | 1 |
| en | (0, 70) | 1 |
| carry | (W+40, 50) | 1 |

属性：`width`、`max`（默认为 `2^width-1`；**Logisim 不会随 width 自动改 max，本库会补**）、`ongoal`（wrap/stay/continue/load）、`trigger`、`label`、`appearance`。
行为：`ud=1` 加计数，`ud=0` 减计数；`en=0` 停止；`ld=1` 装载 D；`clr` 高有效异步清零。

## RAM（Memory 库）
本库只支持这一组属性（其余会报错）：`databus="bibus"`、`enables="byte"`、`line="single"`、
`clearpin=false`、同步触发（rising/falling）、`appearance="logisim_evolution"`。

| 端口 | 偏移 | 位宽 |
|---|---|---|
| A | (0, 10) | addrWidth |
| str | (0, 50) | 1 |
| OE | (0, 60) | 1 |
| clk | (0, 70) | 1 |
| Din | (0, 90) | dataWidth |
| Dout | (240, 90) | dataWidth |

包围盒高度 = `90 + 20×min(8, dataWidth)`；宽度 240。
`str` 是写使能；`OE` 是输出使能，不用时可以不接。
`type="nonvolatile"` 才会把 RAM 内容写进 `.circ`；易失 RAM 的内容不会保存。

## ROM（Memory 库）
`appearance="logisim_evolution"`，只支持 `line="single"`。

| 端口 | 偏移 | 位宽 |
|---|---|---|
| A | (0, 10) | addrWidth |
| Dout | (240, 60)（dataWidth=1 时为 70） | dataWidth |

包围盒：240×`60 + 20×min(8, dataWidth)`。
`contents` 属性格式（用 `lc.rom_contents([...], addrWidth, dataWidth)` 生成）：

```
addr/data: 2 8
11 22 33 44
```

换行在 XML 属性里要写成 `&#10;`；本库的 `emit` 已自动处理。

## Adder / Subtractor / Negator / Multiplier（Arithmetic 库）
| 元件 | 端口 |
|---|---|
| Adder | A(-40,-10) B(-40,10) S(0,0) Cin(-20,-20) Cout(-20,20) |
| Subtractor | A(-40,-10) B(-40,10) S(0,0) BorrowIn(-20,-20) BorrowOut(-20,20) |
| Negator | in(-40,0) out(0,0) |
| Multiplier | A(-40,-10) B(-40,10) S(0,0) Cin(-20,-20) Cout(-20,20) |

A/B/S 为 `width`；Adder/Subtractor 的进位/借位是 1 位，**Multiplier 的 Cin/Cout 是 `width` 位**。

## Comparator（比较器）
- A(-40,-10,width)、B(-40,10,width)、gt(0,-10)、eq(0,0)、lt(0,10)。
- 属性：`width`（默认 8）、`mode`（`twosComplement` 有符号 / `unsigned` 无符号）。
- 固定几何，没有 appearance 属性；包围盒 (-40,-20)..(0,20)。

## Shifter（移位器）
- `data`(-40,-10,width)、`shift`(-40,10,ceil(log2(width)))、`out`(0,0,width)。
- 属性：`width`、`shift`（`ll` 逻辑左、`lr` 逻辑右、`ar` 算术右、`rl` 循环左、`rr` 循环右）。
- 固定几何，包围盒 (-40,-20)..(0,20)。

## Bit Extender（位扩展）
- `out`(0,0,out_width)、`in`(-40,0,in_width)；`type="input"` 时另有 `ext`(-20,-20,1)。
- 属性名是 `in_width` / `out_width` / `type`（`zero`/`sign`/`one`/`input`）。

## Multiplexer
- `select=1`：`in0 (-30,-10)`、`in1 (-30,10)`、`sel (-20,20)`、`out (0,0)`。
- `select>=2`（wide，size=40）：`N = 2^select`，`in_i (-40, -5N+10i)`，`sel (-20, 5N)`，`out (0,0)`。
  - 例：`select=2` 的输入是 -20,-10,0,10；`select=5` 的输入从 **-160** 到 +150，`sel` 在 +160。
  - 包围盒：40×`10N+20`，即 y 从 `-5N-10` 到 `+5N+10`。
- 本库不建模 `enable` / `selloc=tr` / 非 east 朝向；这些情况会明确报错。

## Decoder
- `N = 2^select` 个输出，`out0..out(N-1)`；`sel` 在 `loc`；`en` 在 `loc` 左侧 10px（east）。
- east + `selloc=bl`：`out_i (20, -10N+10i)`；`selloc=tr`：`out_i (20, 10i)`。
- west：输出 x=-20，`en` 在 x=+10。
- N=2 时输出在 `(±10, -30/-10)`（bl）或 `(±10, 10/30)`（tr）。
- 属性：`select`（位数，默认 1）、`enable`（本库默认 true）、`facing`（east/west）、`selloc`（`bl`/`tr`；XML 属性名就是 `selloc`）。

## Priority Encoder
- `N = 2^select` 个输入 `in0..in(N-1)` 在 `(-40, -5N+10+10i)`（east）。
- `out(0,0,select)`、`enIn(-20, 5N+10)`、`enOut(-20, -5N)`、`gs(0,10)`。
- west：输入 x=+40，`enIn/enOut` x=+20。属性：`select`（默认 3）、`facing`。

## BitSelector
- `out(0,0,group)`；`data` 在 east 时 `(-30,0)`、west 时 `(30,0)`。
- `sel`：east 时 `(-10,10)`（bl）/`(-10,-10)`（tr）；west 时 `(10,-10)`（bl）/`(10,10)`（tr）。
- `sel` 位宽由 `width`/`group` 推导，不是用户属性。
- 属性：`width`（默认 8）、`group`（默认 1）、`facing`、`selloc`。

## 门
- 2 输入（AND/OR/XOR/NAND/NOR）：`in0 (-50,-20)`、`in1 (-50,20)`、`out (0,0)`。
- 3 输入：`in0/in1/in2` 在 `(-50,-20)`、`(-50,0)`、`(-50,20)`。
- NOT：`in (-30,0)`、`out (0,0)`。
- 本库只支持 2/3 输入。

## Constant
- 端口在 `loc`，位宽 = `width`；属性 `value` 为十进制整数（也接受 0x 字符串）。

## Clock
- 端口 `out` 在 `loc`，1 位；属性 `highDuration`、`lowDuration`、`phaseOffset`。

## Tunnel（网络标签）
- 端口 `p` 在 `loc`，位宽 = `width`。
- 属性：`label`、`width`、`facing`。**同名 label 的 Tunnel 在整张电路里自动相连**。
- 用 Tunnel 代替长线可以显著简化 Cache/寄存器堆这类多扇出电路。

## Text（图注）
- 元件库 `Base`（lib="9"），属性 `text`、`font`（如 `SansSerif plain 16`）。
- 文本里出现 `<`、`&` 必须 XML 转义；本库的 `xesc` 会处理。

## 库索引
`0=Wiring 1=Gates 2=Plexers 3=Arithmetic 5=Memory 9=Base`，
`<lib desc=... name="N"/>` 的 `N` 必须与元件里的 `lib="N"` 对应。
