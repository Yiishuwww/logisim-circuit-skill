# dsh-skill-logisim

让 AI 直接把「实验要求」画成可运行的 **Logisim Evolution (.circ)** 电路：元件不重叠、分线器方向合理、连线正交整齐，并且在交付前用 Logisim 自带的 test-vector 跑通。

> A DSH skill + Python toolkit for generating, validating and verifying Logisim Evolution circuits.

## 为什么需要它

`.circ` 就是 XML + 绝对网格坐标。手写坐标时，只要有一个**线头压在别人的线上**，整块电路就会静默短路；分线器位序写反、位宽不匹配、库索引错位，都会得到“能打开但结果全错”的文件。这个仓库把这一路的踩坑沉淀成了三样东西：

1. **核验过的端口坐标表**（`assets/logisim-circuit/references/geometry.md`）——Logisim Evolution 5.0.0 上逐个用仿真探针量出来的；
2. **布局 + 校验引擎**（`assets/logisim-circuit/lc/`）——列式摆放保证不重叠，校验器抓位宽冲突、意外短路、悬空端口；
3. **验证闭环**（`references/workflow.md`）——用 `-w` + test-vector 真跑一遍，通过才算完。

## 目录结构

```
lib/index.js                     # DSH 插件入口（注册 skill）
assets/logisim-circuit/
  SKILL.md                       # skill 正文（模型看到的内容）
  references/geometry.md         # 元件端口坐标表
  references/workflow.md         # 构建→校验→验证 流程
  references/pitfalls.md         # 10 个真实踩过的坑
  lc/                            # Python 画图引擎
  examples/demo_decode.py        # 可运行示例：指令译码电路
```

## 快速开始（什么都不用装）

```bash
cd assets/logisim-circuit
python examples/demo_decode.py
```

输出：

```
[Decode] 布局/连线校验通过（元件无重叠、无短路、位宽一致）
wrote demo_decode.circ
```

生成的 `.circ` 可以直接用 Logisim 打开；仓库里的示例在 logisim-evolution 5.0.0 上跑 test-vector 通过 4/4。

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

> 注意：bundle 安装这条路径**尚未在本仓库作者的环境中完整验证**（插件结构是照 `@deepseek-ai/dsh-skill-office` 复刻的）。工作区方式已验证可用。

## 画图能力现状

| 能力 | 状态 |
|---|---|
| 元件不重叠 | ✅ 列式布局 + 包围盒互检 |
| 分线器方向/位置 | ✅ 单端在 `loc`、分支朝右、`b0` 最上；按信号流向左→右布置 |
| 正交连线 | ✅ 显式网格线段（模式 A）；⚠️ 自动布线（模式 B）在密集扇出下仍会放弃 |
| 位宽 / 短路 / 悬空校验 | ✅ `lc.validate()` |
| Logisim 真跑验证 | ✅ test-vector + prefs 垫片（沙箱里也能跑） |

## 用 GitHub Desktop 发布

1. GitHub Desktop → **File → Add local repository…** → 选择本目录；
2. 如果提示“not a Git repository”，点 **create a repository**（默认即可）；
3. 右上角 **Publish repository** → 选择 Public/Private → 发布。

仓库已经 `git init` 并做过首次提交，所以第 2 步通常会被跳过，直接 Publish 即可。

## 路线图

- [ ] 自动布线换成通道布线 + 交叉最小化，支持密集扇出
- [ ] 用引擎重画「直接映射 Cache」「2 路组相联 + LRU」，作为复杂电路的压力测试
- [ ] 增加 `Register`、`Shifter`、`ROM` 的端口坐标
- [ ] 无界面导出 PNG（目前卡在驱动引脚会弹对话框）

## License

MIT
