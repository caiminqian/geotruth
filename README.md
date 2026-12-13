# 几何真源·几何级DFM核验引擎（GeoTruth）

仓库：https://github.com/caiminqian/geotruth

#嘉立创EDA AI生态热身赛

**不看网络名、不看符号名，只按坐标几何实况核验嘉立创EDA专业版工程。**

## 定位：把板厂 CAM 级核验，前置到设计源头

AI/Agent 画出的板子，网表可以自洽、DRC 可以全过，但几何层面仍可能存在短路、
引脚对调、"电源符号与引脚只是坐标重合、实际并未连通"、导出的生产包与源工程
不一致等问题。这类问题并非无人能查——板厂 CAM 工序中的网表比对
（Gerber 提网表 vs IPC-D-356，如 CAM350 Netlist Compare、Valor NPI 网表分析）
正是为此而设；但它发生在下游：收费、依赖人工工序、在下单之后。设计源头缺一道
廉价、秒级、可脚本化、可进 CI 的同等核验。GeoTruth 做的就是这件事：
**把下游检查前置到源头。**

方法上，同一工程取两条正交口径交叉裁决——网表语义口径（CLI 会话 Source API）
与坐标几何口径（.eprj3 源文件直解），结论不一致即判可疑，任一口径单独发现的
偏差须经另一口径复核后方可落结论。

**能力边界（如实标注）**：两条口径同源于一份工程，一致性核验只能发现
"实现与声明不符"，发现不了"声明本身错"（如原理图把 VCC/GND 接反，网表与几何
完全自洽）。GeoTruth 回答的是"这板是不是按它自己声明的连接造出来的"；
"声明对不对"由检查②（数据手册外部基准）与检查④（制造包外部基准）接管。

## 真实案例（立项动机）

一块 SHT40 温湿度传感器 FPC 扩展板曾被纯网表比对判为合格，事后从坐标几何
证实存在**几何短路 + 引脚对调**，裁决改为 FAIL 并拦下下单。名字是对的，几何是错的
——当时缺的正是源头的一道几何核验，这正是本工具存在的理由。

## 检查项

| # | 检查 | 说明 | 状态 |
|---|---|---|---|
| 1 | 网络名与几何连通一致性 | 标号/引脚附着、同名异岛、导线端点 near-miss、悬空导线 | **v1 已落地** |
| 2 | 引脚映射核验 | 符号引脚 ↔ 封装焊盘 ↔ 手册引脚定义三方比对，查 pin swap | **v1 已落地（2026-12-11）**：`check2.py` + 仓内策展表 `pin_refs.json`；LED 功能/编号对调、焊盘编号集合不一致、参考表缺失均可检出，覆盖与未覆盖边界见 `CHECK2_REPORT.md` |
| 3 | 几何短路与间距 | 异网元素坐标级间距与实际接触扫描 | **v1 已落地（2026-12-10）**：`.epcb2` 铜走线/过孔/焊盘还原 + 接触与间距判定，见 `check3.py`；当前语料为 1 块真实 2 层 Demo 板，后续扩六层板 |
| 4 | 生产包一致性对账 | Gerber/BOM/坐标文件与源工程对账（含几何偏差容差） | **v1 已落地（2026-12-11）**：`tests/fixtures/production/` 是当前 PCB2 的真实重新导出语料；位号集合、焊盘中心点、孔位逐项对账，覆盖边界见 `check4.py` 与 `CHECK4_REPORT.md` |

检查①五类发现中，near-miss 端点、同名多孤岛、跨口径裁决为本工具独有项；
其余与 ERC/DRC 部分重叠，作为兜底主动认领，不冒充首创。

## 对标与差异化

| 层 | 已有能力 | 与 GeoTruth 的差别 |
|---|---|---|
| 商业 CAM | Valor NPI、CAM350 Netlist Compare | 收费、在板厂侧、GUI 工序；GeoTruth 在设计者本地、下单前、秒级 |
| 免费在线 | ProtoExpress DFM（IPC-356+Gerber 比对） | 只到 Gerber 层，无源工程语义 |
| 开源工具 | OpenDFM、diffgerber 等 | Gerber 规则/差分，不做源工程口径交叉裁决 |
| EDA 内置 | 嘉立创EDA ERC/DRC、KiCad CLI ERC/DRC | 规则驱动，非跨口径一致性裁决 |

差异化只有三条，不 claim 能力首创：**输入口**是 .eprj3 源工程而非 Gerber；
**时点**在下单前、本地；**形态**是 CLI + 可进 CI + 可被 Agent 调用。

## 目标验收表

| 用例 | 样本 | 期望 |
|---|---|---|
| T1 | SHT40 扩展板（已知几何短路 + 引脚对调） | 两项故障全检出（另做一次不预知答案的盲测跑） |
| T2 | 好样本集（目标 ≥10 块，含单/双/四/六层、拼板） | 零误报 |
| T3 | 固定节点主板（嘉立创EDA 原生重绘中，六层） | 全量扫描出报告 |
| T4 | 脚本注入故障样本（目标 ≥5 类 × ≥5 例） | 检出率按预设阈值判定，阈值随测试集公开 |

## 安装与运行

环境：Python 3.10+；嘉立创EDA专业版桌面客户端 4.1.70+（CLI 路径需要）。

```bash
# 源文件直解路（无需启动 EDA）
PYTHONPATH=src python3 -m geotruth.cli scan path/to/Page.esch2
PYTHONPATH=src python3 -m geotruth.cli check1 path/to/Page.esch2
PYTHONPATH=src python3 -m geotruth.cli check2 path/to/Page.esch2 path/to/PCB2.epcb2
PYTHONPATH=src python3 -m geotruth.cli check3 path/to/PCB2.epcb2 [--min-spacing 6] [--pour-clearance 6]
PYTHONPATH=src python3 -m geotruth.cli check4 path/to/production_package path/to/PCB2.epcb2 [--tolerance 0.01]

# 测试
python -m pytest tests/ -q   # 或见 tests 内说明的纯 python 跑法
```

## 与嘉立创EDA CLI 的关系

- 客户端版本 4.1.126 实测：`lceda-pro doctor` → `connected: true`；
  无头会话经 `open --headless` 建立，Source API（放件/取引脚几何/网表回读）全线验证通过，
  最小闭环演示工程与报告随仓库 `docs/` 留档（开发记录）。

## 许可证

MIT
