# 构建 → 校验 → 验证

## 1. 构建

```python
import lc
c = lc.Circuit("Cache", main=True)
c.add("Pin", "A", width=7, label="A")
c.add("RAM", "D", addrWidth=5, dataWidth=32, label="D", databus="bibus")
lc.place_columns(c, [["A"], ["D"]], x0=120, y0=140, gap=160)
c.wires = [("h", 140, 700, 150), ...]      # 显式网格线段
c.net("A", ("A", "p"), ("D", "A"))         # 仅用于校验位宽/悬空
```

- `place_columns(c, columns, x0, y0, col_gap, row_gap, stagger={列号: 像素})`：
  每列元件纵向排开，列宽取最宽元件；`stagger` 让同一列元件依次右移，避免竖线重叠。
- `c.texts.append((x, y, "图注"))` 放图注。
- `c.wires` 里 `("h", x1, x2, y)` 和 `("v", y1, y2, x)` 都是**闭区间端点**，坐标必须是 10 的整数倍，且每个端点要落在端口或另一条线的端点上。

## 2. 校验

```python
problems = lc.validate(c)     # 打印并返回问题列表
```

检查项：
- 元件包围盒重叠；
- 端口位宽不一致；
- 端口没有落在任何线段上（悬空）；
- 线段共线重叠、或端点落在其他线段内部（短路）。

> 校验通过 ≠ 逻辑正确，但能挡掉 90% 的“打开就是红叉/一片 E”的问题。

## 3. 验证（Logisim 自带的 test-vector）

### 3.1 为什么要 prefs 垫片
沙箱里 `HKCU\Software\JavaSoft\Prefs` 不可写，Logisim 启动时 `AppPreferences` 会直接抛 `AccessDenied`。用 `MemPrefsFactory`（内存版 Preferences）绕过：

```powershell
$cp = "tools\prefs.jar;$jar"
java -cp $cp "-Djava.util.prefs.PreferencesFactory=MemPrefsFactory" `
     com.cburch.logisim.Main -w <电路名> <向量文件> <工程.circ>
```

### 3.2 向量文件格式

```
A[7] B[32] S[32] <set> <seq>
0x20 0x00000005 0x00000025 1 1
```

- 第一行是表头：`引脚名[位宽]`，位宽 1 可省略；
- 值支持 `0x` 十六进制、二进制（位数必须等于位宽）、十进制；
- `<set>/<seq>` 用于时序电路：同一 `set` 内按 `seq` 顺序执行、状态保持；`seq=0` 表示组合逻辑（每条前复位）；
- **输出有一步延迟**：第 k 行的输出反映第 k-1 行的输入，写期望值时要把结果写在下一行。

### 3.3 判定
`java ... -w` 退出码 0 且输出 `通过：N，失败：0` 才算过。

## 4. 出图
- 报告截图：打开工程 → 点戳工具给输入 → `Simulate → Tick Once` → `File → Export As Image`。
- 逐电路导出（headless）可以用 `Circuit.draw(ComponentDrawContext)`，但驱动引脚时会卡在对话框，暂未纳入本 skill。

## 5. 已跑通的例子
`examples/demo_decode.py`：指令译码（32 位 → 7 路字段），布局 + 连线 + 校验 + 4 条机器码验证 4/4 通过。
