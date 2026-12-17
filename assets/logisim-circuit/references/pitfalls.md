# 真实踩过的坑（每条都导致过“能打开但结果全错”）

## 1. 端点压在别人的线上 = 短路
Tag 总线从拆分器往上走时，正好经过 Index 支路的**端口**，于是两条网络被连在一起，整块电路输出全 `E`。
规则：**线段端点不能落在任何其他线段的内部**；两条线十字交叉（都不在端点）是安全的。

## 2. 分线器位序写反
`bit0..bit31` 是“第 i 位去哪个分支”。把 `bits` 写成 `[0,0,1,1,1,2,2]` 和 `[0,0,0,1,1]` 的时候，很容易把 Offset 和 Index 对调；结果地址拆错，命中永远不成立。
自检：把地址 0x00/0x01/0x02 喂进去，看合成的阵列地址是否 0000/0001/0010。

## 3. RAM 的双向数据总线会和输入引脚打架
默认 `databus=bidir` 时，RAM 读数据也驱动同一根 D 总线；如果同时接了写入引脚，网络变成 `E`。
解决：属性加 `databus="bibus"`（读写分离），Din 在左、Dout 在右。

## 4. 总线画到一半没接上
时钟总线画到 y=1200，但 V1 阵列的 clk 在 y=1310，导致这个阵列永远不写。
自检：校验器的“端口悬空”能直接指出坐标。

## 5. 与门输入端坐标差 10
2 输入门的输入在 `loc.y ± 20`；写成 ±10 时引脚悬空、输出恒 `E`，而且不会报错。

## 6. 图注里的 `<`
`PC + 4 + (imm << 2)` 里的 `<` 会破坏 XML，文件直接打不开。所有属性值都要转义 `& < > "`。

## 7. 同一 x 的多根竖线重叠
一个网络里多个端口同 x 时，各画一根竖线会共线重叠（校验器报“线段重叠”）。合并成一根从最低端口到通道的竖线即可。

## 8. 测试向量的“一步延迟”是旧版本经验（5.0.0 已不适用）
旧笔记说第 k 行输出反映第 k-1 行输入，于是把期望值往下挪一行。5.0.0 实测（组合译码、ALU、寄存器、计数器顺序向量）都是**同一行设置输入并检查输出**。如果失败，先看 `VerifyResult.output` 里的实际值，不要盲目加偏移。真正需要注意的是顺序向量的语义：每个 set 第一步复位，后续步先 tick 再设输入。

## 9. 引脚不能靠“贴着”元件连接
把引脚放在端口坐标上不会连接，必须有导线。

## 10. 库索引错位
`<comp lib="5" ...>` 必须对应 `<lib desc="#Memory" name="5"/>`；索引对不上时文件能打开但元件全丢。

## 11. 线从端口中间穿过（校验器以前漏掉的一类）
4 位加法器里，Cin 的竖线沿 x=390 往下走，正好穿过 Adder 的 **Cout 端口**（390,190）。只要加法产生进位，Cin 和 Cout 就被短接，S/Cout 全变 E；不产生进位时却完全正常，非常难查。
lc.validate() 现在会报「线穿过端口（疑似短路）: ADD.Cout 在 (390,190)」。走线时让每根竖线避开其他元件的端口 x。

## 12. 自动布线在“多列 + 扇出”上会整体失败
4 位加/减法器（6 列、20 条网络）用 lc.route() 时，8 条网络布不出来、19 处检查不过——它目前只适合单个信号源到少数几个引脚的简单扇出。复杂电路请用**显式线段 + 网络标签**（见 workflow.md），校验器兜底。

## 13. 合并器默认朝向会让线绕大圈
把多根 1 位拼回总线时，默认（分支朝右）会把总线口留在左边、分支在右边，每条来源线都得绕回来，图上一团乱。加 `facing="west"` 反过来放即可。注意反过来后 **b0 变成最靠近 loc 的那条**（不是最远），位序要按 geometry.md 重排。

## 14. Counter 的 UD/EN 极性和直觉相反
`ud=0` 是**减计数**（0 再减 1 回绕到 max），`ud=1` 才是加计数；`en=0` 停止计数。第一次搭计数器时只接了 clk，结果输出一直在 15/14 跳，看起来像坏了。
另外 `.circ` 里的 `max` **不会随 width 自动变大**：width=16 而 max 仍为 255 时，计数器会在 255 回绕。本库的 `Circuit.add` 会自动补 `max=2^width-1`，手写 `.circ` 时要自己写。

## 15. Multiplier 的 Cin/Cout 是数据位宽
Adder/Subtractor 的进位/借位是 1 位，但 Multiplier 的 `Cin`/`Cout` 是 `width` 位。把 1 位常量接到 `Cin` 会报位宽冲突；要接 4 位/8 位的 0。
ROM 的 `Dout` y 坐标也随 `dataWidth` 变（1 位时下移 10px），别套用固定表。

## 16. RAM 的 OE 端口藏在 y+60
`databus="bibus"` 时 RAM 端口依次是 A(10)、str(50)、**OE(60)**、clk(70)、Din(90)、Dout(240,90)。老版本坐标表漏了 OE，横线沿 y=60 穿过时会把输出使能短到别的网络。本库已把 OE 纳入端口表，并且“线穿过端口”校验会报出来。

## 17. Decoder 的 sel 和 en 在同一水平线上
默认 east 布局：`sel` 在 `loc`，`en` 在 `loc` 左侧 10px，两个端口同一 y。从左边同时接两根水平线必然重叠/穿过 en。
解决：sel 从上方或下方竖直进线，en 从另一侧绕，别让两段共线。本库的连通性校验会直接报“网络短接”或“线穿过端口”。

## 18. Splitter 默认不是轮流分位
没写 `bitK` 时，Logisim 默认把输入位按**连续块**分给分支（fanout=2、incoming=8 → 4/4），不是 0/1/0/1 轮流。旧版 lc 的默认 `min(i, fanout-1)` 是错的，会得到 1/7。
XML 里 `bitK` 的值是 **0 基**（0 表示 b0）；`none` 表示丢弃。`fanout` 大于实际用到的分支时会产生 0 位宽分支，校验器会提醒。

## 19. Tunnel 同名是全局相连，不是“局部别名”
同名 `label` 的 Tunnel 在整张电路里就是同一网络。两个局部网段用不同 `net()` 名字、但接同名 Tunnel，是正常写法，校验器**不会**误报短路；如果确实想让它们独立，改 label。
反过来，Tunnel 的 `width` 必须一致：1 位时钟和 4 位总线不能用同一个 label。

## 20. test-vector 失败时退出码仍是 0
Logisim 5.0.0 在向量失败、向量格式错误、甚至电路名找不到时都返回 0，只看 `$?` 会以为通过。必须解析输出里的 `Passed : N, Failed : M`（中文「通过：N，失败：M」）。`lc.run_test_vectors` 已经这样做。

## 21. test-vector 不能 headless
`-Djava.awt.headless=true` 会让 test-vector 模式在 `MenuFile.<init>` 抛 `HeadlessException`。必须用有显示环境的 Java 运行（Windows 正常桌面即可；Linux 无显示器用 `xvfb-run`）。
相反，**PNG 导出**可以 headless，但渲染器要显式 `System.exit(0)`，否则 AWT 事件线程会让 JVM 挂住。

## 22. ROM contents 的换行必须是 `&#10;`
`contents` 属性的格式是两行：`addr/data: A D` + 十六进制字。XML 属性里的普通换行会被解析器规范成空格，Logisim 的 `parse` 找不到第一行换行就得到空内容。本库的 `xesc` 会把换行写成 `&#10;`，直接用 `lc.rom_contents(...)` 最稳。

## 23. appearance 不是随便写的
Register/Counter/DFF/RAM/ROM 的端口坐标取决于 `appearance="logisim_evolution"`；写成 `classic` 或省略而机器默认是 classic 时，端口位置完全不同，生成的文件“能打开但线全悬空”。本库对这几个元件强制/校验 evolution 外观。
Pin 的 `appearance="NewPins"` 是 Pin 专用值，别写到别的元件上（会被忽略，但容易误导）。

## 24. 引脚可以 10px 间距排列
Decoder/ROM 输出常常 10px 一根。引脚图形本身高 20px，按包围盒严格互检会误报“元件重叠”。本库把 Pin 的防重叠盒缩到端口附近，允许这种常规画法；其他元件仍严格检查。

## 25. RAM 是同步读，volatile 初值是 U
默认 `trigger="rising"`、`asyncread=false`：地址变化后 `Dout` 要到下一个上升沿才更新。顺序向量里换地址后不能立刻期望新数据；例如 addr0 读 0x55、addr1 读 0xAA，切回 addr0 的那一步 `Dout` 仍是 0xAA，再给一个上升沿才变回 0x55。
另外 volatile RAM 上电内容是 `U`（未知），不是 0。第一步输出写 `<DC>`，需要确定初值就用 `type="nonvolatile"` 并在 Logisim 里写入后保存。

## 26. 32:1 MUX 的输入从 -160 开始，不是 -20
宽 MUX（`size=40`）的输入端口按 `-5N + 10i` 排，N=2^select。很多实现只验证过 2:1/4:1，会把所有 select 都写成从 -20 开始；到 8:1 以上就整体偏移。
`select=5`（32 选 1）时：输入 y = -160..150，`sel` 在 +160，包围盒 40×340。旧版 lc 的 MUX 几何在这个规模上是错的，v0.2.2 已修正。
另外，32:1 MUX 本身就是一块很高的元件，输入脚 10px 间距是正常画法，看起来“密”不等于“重叠”。


## 27. 同文件子电路实例没有 lib 属性
子电路在父电路里的 XML 是 `<comp loc="(x,y)" name="AdderBlock"/>`，**不带 `lib`**（`lib` 只用于标准库/外部库）。写成 `<comp lib="0" name="AdderBlock">` 会让 Logisim 去 Wiring 库里找一个不存在的元件。子电路名要在同一工程的 `<circuit name="...">` 里存在。

## 28. `<circ-port>` 的 pin 和 dir 必须和子电路 Pin 严格匹配
`<circ-port pin="100,100" dir="in" x="0" y="20"/>` 里的 `pin` 必须是子电路那个 Pin 元件的真实 `loc`（不是任意坐标），`dir` 必须与 Pin 的 type 一致（input→in，output→out）。写错任何一个，Logisim 不报错但会**静默丢掉端口**，父电路连线就悬空。本库的 `subcircuit_port_defs` 会检查不存在/重复/方向错/漏暴露的 Pin。

## 29. 自定义外观要同时写 appearance="custom" 和坐标相对 anchor
只写 `<appear>` 但电路属性仍是 `appearance="logisim_evolution"` 时，`<appear>` 会被忽略。另外父实例的端口偏移是 `circ-port 坐标 - circ-anchor 坐标`；anchor 不是 (0,0) 时不要直接拿端口坐标当偏移。anchor 和端口坐标必须在 10 网格上。

## 30. 自定义外观里的 `<line>` 会让 Logisim 5.0.0 绘制时 NPE
Logisim 5.0.0 的 `Line.paint` 在 `gesture == null`（自定义外观绘制）时会抛 `NullPointerException`；画方块边框/分隔线请用 `<polyline>` 或细 `<rect>`。本库的 `Appearance.line()` 会自动输出等价的 `<polyline>`。

## 31. Tunnel 默认朝向让标签压在连线上
Tunnel 默认 `facing="west"`，标签从 loc 向**右**伸。给元件左侧输入端口做 stub 时（Tunnel 在左、线向右进元件），线正好从标签框里穿过去，看起来就是“元件和连线重合”。
规则：**Tunnel 朝向取端口 facing 的反方向**——端口 facing=west（线在左边）用 `facing="east"`；端口 facing=east（线在右边）用默认 `facing="west"`；南北同理（south 端口用 north，north 端口用 south）。`lc.validate_report` 现在会对水平连线给出 “Tunnel 标签与导线同侧重合” 提示。

## 32. 导线穿过元件主体是“视觉重合”，校验器现在会提示
Logisim 的导线从元件主体中间穿过时不会短路（只有穿过端口才会），但图会很难看。`lc.validate_report` 的 warnings 现在会提示 “导线穿过元件主体”。解决：走元件之间的通道（`place_columns` 的 `col_gap`/`row_gap` 留出通道）、用 Tunnel 缩短长线、或把内部电路封进子电路。注意：端口本身在包围盒内缩 10px 的元件（门、Decoder、宽 MUX、子电路描边）会从端口向外 1~10px 穿过自己的包围盒，本库已忽略“端点在本元件端口上”的线段，不会误报。
