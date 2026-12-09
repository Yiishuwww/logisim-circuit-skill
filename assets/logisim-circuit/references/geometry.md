# 端口坐标表（Logisim Evolution 5.0.0，已用仿真探针核验）

坐标都是**相对 `loc`** 的网格偏移；`width` 是端口位宽。生成 `.circ` 时写绝对坐标 `loc + 偏移`。

## Pin
- 端口：`loc` 本身，位宽 = `width`（默认 1）。
- 属性：`width`、`label`、`facing`（`west` 表示输出朝左）、`type`（`output` 时为输出引脚）、`radix`（16 显示十六进制）。
- 注意：引脚只能靠**导线**连接，把引脚摆在端口上不会连接。

## Splitter（分线器）
- 单端：`loc`，位宽 = `incoming`。
- 分支：`b_k` 在 `(loc.x + 20, loc.y - 10 × (fanout - k))`，`b0` 在最上方。
- 分支（`facing="west"`，把分线器/合并器反过来放）：`b_k` 在 `(loc.x - 20, loc.y + 10 × (k + 1))`，**`b0` 变成最靠近 `loc` 的那条**（位序与默认朝向不同，已用两组向量实测确认）。合并器这样放，分支朝左接来源、总线朝右接 ALU，走线不绕圈。
- 分支位宽 = `bit0..bit(incoming-1)` 里分配给该分支的位数；`val="none"` 表示该位丢弃。
- 双向可用：分支当输入、单端当输出，就是**合并器**（拼接）。

## RAM
| 端口 | 偏移 | 位宽 |
|---|---|---|
| A | (0, 10) | addrWidth |
| str | (0, 50) | 1 |
| clk | (0, 70) | 1 |
| Din | (0, 90) | dataWidth |
| Dout | (240, 90) | dataWidth |

属性：`addrWidth`、`dataWidth`、`type`（`nonvolatile` 才会把内容存进文件）、`databus`（`bibus` = 读写分离总线，强烈建议）。

## Adder（加法器）
| 端口 | 偏移 | 位宽 |
|---|---|---|
| A | (-40, -10) | width |
| B | (-40, 10) | width |
| S | (0, 0) | width |
| Cin | (-20, -20) | 1 |
| Cout | (-20, 20) | 1 |

注意：S 在 `loc` 上，不在右侧。

## Multiplexer
- `select=1`：`in0 (-30,-10)`、`in1 (-30,10)`、`sel (-20,20)`、`out (0,0)`。
- `select=2`：`in0..3` 在 `(-40, -20+10i)`，`sel (-20,20)`，`out (0,0)`。

## 门
- 2 输入（AND/OR/XOR/NAND/NOR）：`in0 (-50,-20)`、`in1 (-50,20)`、`out (0,0)`。
- 3 输入：`in0/in1/in2` 在 `(-50,-20)`、`(-50,0)`、`(-50,20)`。
- NOT：`in (-30,0)`、`out (0,0)`。

## Constant
- 端口在 `loc`，位宽 = `width`；属性 `value` 为十进制。

## Text（图注）
- 元件库 `Base`（本工程里 lib="9"），属性 `text`、`font`（如 `SansSerif plain 16`）。
- 文本里出现 `<`、`&` 必须 XML 转义。

## 库索引
`0=Wiring 1=Gates 2=Plexers 3=Arithmetic 5=Memory 9=Base`，`<lib desc=... name="N"/>` 的 `N` 必须与元件里的 `lib="N"` 对应。

## RAM 内容与初值
- 易失 RAM 的内容**不写进** `.circ`；需要打开就有数据，得用 `type="nonvolatile"` 并在 Logisim 里写入后保存（或右键 Load Image）。
- 输入引脚可以用 `initial` 属性（十进制）设置上电初值，文件里会保存。
