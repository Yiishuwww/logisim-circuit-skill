# dsh-skill-logisim

让 AI 直接把「实验要求」画成可运行的 **Logisim Evolution (.circ)** 电路：元件不重叠、分线器方向合理、连线正交整齐，交付前用 Logisim 自带的 test-vector 真跑一遍，并能无界面导出 PNG。

> A DSH skill + Python toolkit for generating, validating, verifying and rendering Logisim Evolution circuits.

## 为什么需要它

`.circ` 就是 XML + 绝对网格坐标。手写坐标时，只要有一个**线头压在别人的线上**，整块电路就会静默短路；分线器位序写反、位宽不匹配、库索引错位，都会得到“能打开但结果全错”的文件。这个仓库把这一路的踩坑沉淀成了四样东西：

1. **核验过的端口坐标表**（`assets/logisim-circuit/references/geometry.md`）——Logisim Evolution 5.0.0 上逐个用 Java 探针读取真实 End 坐标，不是猜的；
2. **布局 + 校验引擎**（`assets/logisim-circuit/lc/`）——列式摆放保证不重叠；校验器抓位宽冲突、意外短路、悬空端口、**导线穿过端口**，以及真正的**电气连通性**（同一网络必须连在一起、不同网络不能暗中相连）；
3. **验证闭环**（`lc.run_test_vectors` / `python -m lc.verify`）——用 `-w` + test-vector 真跑。注意 Logisim 失败时退出码仍是 0，所以必须解析 `Passed/Failed` 输出；
4. **无界面出图**（`lc.render` / `python -m lc.render`）——用 Logisim 自己的绘制器导出 PNG，报告里可直接插图。

## 支持元件（均为 5.0.0 实测坐标）

| 库 | 元件 |
|---|---|
| Wiring | Pin、Splitter（east/west、spacing/appear）、Clock、Constant、**Tunnel**、**Bit Extender** |
| Gates | AND/OR/XOR/NAND/NOR（2/3 输入）、NOT |
| Plexers | Multiplexer、**Decoder**、**Priority Encoder**、**BitSelector** |
| Arithmetic | Adder、**Subtractor**、**Negator**、**Multiplier**、**Comparator**、**Shifter** |
| Memory | RAM、**ROM**、**Register**、**D Flip-Flop**、**Counter** |
| Base | Text |

## 目录结构

```
lib/index.js                     # DSH 插件入口（注册 skill）
assets/logisim-circuit/
  SKILL.md                       # skill 正文（模型看到的内容）
  references/geometry.md         # 元件端口坐标表（含新元件）
  references/workflow.md         # 构建→校验→验证→出图 流程
  references/pitfalls.md         # 30 个真实踩过的坑
  lc/                            # Python 引擎
    core.py                      #   几何 / 布局 / 自动布线 / 子电路黑盒
    appearance.py                #   自定义外观 <appear>（彩色方块/文字/端口）
    emit.py                      #   .circ 输出 / 连通性校验
    verify.py                    #   test-vector 真跑
    render.py                    #   headless PNG 导出
  tools/prefs.jar                # 内存 Preferences 垫片
  tools/render/RenderCirc.*      # headless 渲染器（Java）
  tools/render/DumpPorts.*       # 端口坐标探针（核验几何用）
  examples/demo_decode.py        # 指令译码
  examples/demo_alu.py           # 4 位 ALU（新元件综合示例）
  examples/demo_seq.py           # 触发器 + 计数器（Tunnel 时钟）
  examples/demo_ram.py           # RAM 同步读写
  examples/demo_custom_appearance.py  # 自定义外观 + 子电路黑盒
  examples/tv_*.txt              # 对应测试向量
  tests/test_lc.py               # 纯 Python 回归测试
```

## 快速开始（什么都不用装）

```bash
cd assets/logisim-circuit

python examples/demo_decode.py     # 校验 + 生成 + 4/4 向量验证
python examples/demo_alu.py        # 校验 + 生成 + 8/8 向量验证
python examples/demo_seq.py        # 时序示例，8/8 顺序向量验证
python examples/demo_ram.py        # RAM 读写示例，6/6 顺序向量验证
python examples/demo_custom_appearance.py   # 自定义外观/子电路，4/4 验证 + PNG
```

生成的 `.circ` 可以直接用 Logisim 打开。五个示例分别在 logisim-evolution 5.0.0 上跑 test-vector 通过 4/4、8/8、8/8、6/6、4/4。

## 验证与出图

```bash
# 1) 用 test-vector 真跑
python -m lc.verify AluDemo examples/tv_alu.txt demo_alu.circ

# 2) 导出 PNG（无界面）
python -m lc.render demo_alu.circ out_png --scale 2
```

或使用 API：

```python
import lc
r = lc.run_test_vectors("AluDemo", "examples/tv_alu.txt", "demo_alu.circ")
print(r.ok, r.passed, r.failed)
lc.render_project("demo_alu.circ", "out_png", scale=2.0)
```

Logisim jar 的查找顺序：参数 `jar=` > 环境变量 `LOGISIM_JAR` / `LOGISIM_HOME` > 常见安装位置。找不到时：

```bash
set LOGISIM_JAR=D:\anzhuangbao\logisim-evolution\app\logisim-evolution-5.0.0-all.jar
```

几个必须记住的实测结论：

- test-vector 模式**不能**加 `-Djava.awt.headless=true`（会 `HeadlessException`），但必须带 `tools/prefs.jar` 和 `-Djava.util.prefs.PreferencesFactory=MemPrefsFactory`；
- 向量失败/格式错误时 Logisim **退出码仍是 0**，`lc.run_test_vectors` 会解析 `Passed : N, Failed : M`；
- 二进制值必须正好是列宽位数，十进制不能有前导零（`A[2]` 列写 `2` 会报 “Too many bits”，用 `10` 或 `0x2`）；
- PNG 导出反而必须 headless，并且渲染器要显式 `System.exit(0)`，否则 JVM 会被 AWT 线程挂住。

## 作为 DSH skill 使用

### 方式一：工作区技能（零安装）

把 `assets/logisim-circuit` 复制到你的工作区，任务里让 agent 读 `SKILL.md` 即可。

### 方式二：装成 bundle

```bash
# 在 profile 目录里安装本包（本地路径或发布后的包名）
plugin_manager install_bundle <本仓库路径>
```

或手动在 profile 的 `package.json` 里加依赖，并在 `cordis.patch.yml` 追加：

```yaml
- id: skill-logisim
  name: "dsh-skill-logisim"
```

> 注意：bundle 安装这条路径**尚未在本仓库作者的环境中完整验证**（插件结构是照 `@deepseek-ai/dsh-skill` 复刻的）。工作区方式已验证可用。

## 画图能力现状

| 能力 | 状态 |
|---|---|
| 元件不重叠 | ✅ 列式布局 + 包围盒互检（Pin 允许 10px 间距） |
| 分线器方向/位置 | ✅ east/west、spacing 1–9、appear left/right/center/legacy；位序按实测 |
| 正交连线 | ✅ 显式网格线段；⚠️ 自动布线（`lc.route`）在密集扇出下仍会放弃 |
| 位宽 / 短路 / 悬空 / 穿端口校验 | ✅ `lc.validate()` |
| 电气连通性 | ✅ 同一网络必须连通；不同网络不能暗中相连 |
| 自定义外观 / 子电路黑盒 | ✅ `<appear>` 彩色方块/文字/端口 + `<comp name="子电路">`；`lc.Appearance` / `lc.box_appearance` |
| Tunnel / 同名网标 | ✅ 端口、宽度、连通性、短路语义 |
| Logisim 真跑验证 | ✅ test-vector + prefs 垫片，自动解析结果 |
| 无界面 PNG | ✅ `lc.render_project` / `python -m lc.render` |
| 驱动引脚后截图 | ⚠️ 需 GUI 或后续把 RenderShot 并入 |

## 回归测试

```bash
cd assets/logisim-circuit
python -m unittest discover -s tests -v
```

## 用 GitHub Desktop 发布

1. GitHub Desktop → **File → Add local repository…** → 选择本目录；
2. 如果提示“not a Git repository”，点 **create a repository**（默认即可）；
3. 右上角 **Publish repository** → 选择 Public/Private → 发布。

仓库已经 `git init` 并做过首次提交，所以第 2 步通常会被跳过，直接 Publish 即可。

## 路线图

- [x] 补 Register、D Flip-Flop、Counter、Comparator、Shifter、ROM、Decoder 等常用元件
- [x] test-vector 验证自动化（`lc.run_test_vectors`）
- [x] 无界面导出 PNG（`lc.render`）
- [x] 真正的电气连通性校验（含 Tunnel）
- [x] 子电路黑盒 + 自定义外观（`<appear>` 彩色方块/文字/端口）
- [ ] 自动布线换成通道布线 + 交叉最小化，支持密集扇出
- [ ] 支持 RAM 的 line/byte-enable 变体、Shift Register
- [ ] 驱动引脚后的无界面截图（RenderShot）
- [ ] 用引擎重画「直接映射 Cache」「2 路组相联 + LRU」作为复杂电路压力测试

## License

MIT
