# 几何真源·几何级DFM核验引擎（GeoTruth）

仓库：https://github.com/caiminqian/geotruth

#嘉立创EDA AI生态热身赛

**不看网络名、不看符号名，只按坐标几何实况核验嘉立创EDA专业版工程。**

> **30 秒总账（15 块真实开源板，铜包络口径，Round MY 去重后全量复跑）**：
> raw HARD **23,349** 全部分类、无「其余」——异网间距 `foreign_net_hard` **2,333**
> （<4 mil **224** + 4–6 mil 设计规则带 **2,109**）、多标签铜岛复核 **19,149**、
> 多标签+POUR 未解析 **1,867**。异网类内 `FOREIGN_NET_SHORT = 0`（限定词必带：
> 全 finding 的 HARD 级 SHORT 为 **8,170**，全部来自多标签岛/POUR 未解析类）；
> 已裁决确认短路 **0**；注入故障 T4 **25/25**。阈值 6.0 mil 未按分布调参，
> 23,349 是候选几何负载、不是已确认缺陷数。细节见下文验收摘要与 `docs/ACCEPTANCE.md`。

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
| 3 | 几何短路与间距 | 异网元素坐标级间距与实际接触扫描 | **v1 已落地（2026-12-10）**：`.epcb2` 铜走线/过孔/焊盘还原 + 接触与间距判定，见 `check3.py`；语料已扩至 15 块真实板（2L×6 / 4L×5 / 6L×4），见验收摘要 |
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

## 当前验收摘要（2026-12-28，15 板铜包络口径）

以下数字是当前 checkout 的实际实测，不是目标值；对应细节见 `docs/ACCEPTANCE.md` 与 `ENVELOPE_REPORT.md`。

- **几何扫描**：真实板语料 15 块（2L×6 / 4L×5 / 6L×4）逐块复跑，51,776 个几何元素（Round MY 复跑口径；Round OA 元素级精确去重后 live 元素数低于此数，语料不在仓内、未重测，不作 live 元素数引用）、40,225 条 finding；LINE 走线按铜包络判定（中心线距扣 `LINE.width / 2`）。`raw HARD = dispositioned HARD = 23,349`（Round MY 去重后的 2026-12-26 全量复跑，见 `ROUND_MY_REPORT.md`；`reports/corpus15-20261219-copper-envelope.json` 是去重前 41,292 / 24,100 的历史快照。Round MY dedup 去掉 751 条重复 HARD，其中 gd32e230 记录四倍重复、bk7258 记录双倍重复；2026-12-19 的旧中心线口径为 10,811，保留为对照，两者是不同几何模型，不做缺陷率差值）。
- **异网间距与分带**：`foreign_net_hard` 2,333。按 clearance 分布：**<4 mil 224 条；4–6 mil 设计规则带 2,109 条**（其中 2,013 条落在 4.0–<6.0，另有 96 条存 3 位小数恰为 6.0；按设计规则带计入）。分带只是报告层；判定阈值仍为默认 **6.0 mil**，本轮未按分布调高或调低。
- **短路口径（必须带限定词）**：异网类 `foreign_net_hard` 内 `FOREIGN_NET_SHORT = 0`（最小 clearance 0.001 mil）；这不是「几何上没有铜包络接触」的全局断言。全 finding 的 `FOREIGN_NET_SHORT` 合计 25,046 条，其中 HARD 级 **8,170 条**、WARN 级 16,876 条；这 8,170 条 HARD 全部来自多标签岛/POUR 未解析类，不属于 `foreign_net_hard`。「异网 0」与「全类 8,170」是两件事，不可互相替代。
- **HARD 分类**：`foreign_net_hard` 2,333（10.0%）+ `multi_label_island_review` 19,149 + `multi_label_island__pour_outline_review` 1,867 = 23,349；另有 16,876 条 `pour-clearance-assumed` WARN，不计入 HARD 分母。四类账本互斥且可复算；已裁决确认短路仍为 **0**。
- **注入召回**：T4 固定合成集 **25/25（五类各 5/5）**；单类阈值 ≥80%、整体 ≥90% 均通过。该数字不外推为真实事故督检率。
- **测试**：20 个测试脚本、1156 个测试函数（分项可复算：check1 51 / check2 69 / check3 271 / check4 132 / kicad 421 / attribute 20 / report_html 26 / inject 16 / check4_coverage_audit 72 / check3_dedup 12 / disposition 16 / arc_polyline 5 / demo_fixture 2 / golden 4 / pad_geometry 3 / pad_hole_geometry 9 / pad_zero_copper 5 / pour_semantics 6 / sixlayer_v2 8 / transform_matrix 8，合计 1156，2026-12-30 逐脚本 plain runner 实测全绿（计数按 test_ 函数定义口径、与各脚本 __main__ 调用表一致；coverage audit 72 自 YJ 起带 __main__ 真跑、此前 plain 直跑为空转，pad_hole_geometry 9 自 ZA 起定义与调用表一致全跑、此前只跑 8 个））。
- **畸形输入披露**：四项检查与 placements/report 层已逐站点把畸形字段（坐标、id、netName、transform 等）从静默吞没/崩溃改为严格校验+计数披露，干净输入输出逐字节不变、无 malformed 键泄漏。KiCad 板框标注（dimension/gr_text/fp_text/gr_text_box/fp_text_box）与板框图形图元（gr_*/fp_*）缺 uuid/render_cache/effects font face 值域/dimension format prefix/suffix/override_value 与 gr_text/fp_text 文本值域/at/orientation 角度超一整圈/thickness/bold/italic/line_spacing/color 通道整数值域/justify/hide 等必备节点（render_cache 官方仅 outline 字体写出、justify 默认居中/hide 默认可见可省略、font 四槽非默认才写出，披露口径宽于写出条件；effects 必备性为板框标注与 footprint property 共享口径；空 font/空 justify 节点计一、空 hide 节点不计而缺 hide 计一）、板框图形直挂 width 与 stroke 并存（计一）、footprint model 路径私有区/未分配码点/孤儿组合记号/Windows 保留设备名/段尾随点/段尾随空格/段首空格/连字符/感叹号/加号/井号/at 符号/脱字符（快速替换 ^old^new 式段首）/等号（等号展开 =cmd 式段首）/左括号（子 shell 式段首，段内左括号合法）/分号（命令分隔式段首，段内分号合法）/&（后台执行式段首，段内 & 合法）/右括号（子 shell 闭合式段首，段内右括号合法，段首字符互斥、单段至多计一）/竖线（管道式段首，XS 非法字符账逐字计、段内竖线同计，不入段首合并账防双计）/右方括号（字符类闭合式段首，段内右方括号合法，段首竖线后右方括号只入非法字符账、右方括号后竖线两账叠加）/单引号（引号式段首，段内单引号合法，段首竖线后单引号只入非法字符账、单引号后竖线两账叠加）/右花括号（花括号闭合式段首，段内右花括号合法，段首竖线后右花括号只入非法字符账、右花括号后竖线两账叠加）/双引号（引号式段首，XS 非法字符账逐字计、段内双引号同计，不入段首合并账防双计）/逗号（列表分隔式段首，段内逗号合法，段首竖线/双引号后逗号只入非法字符账、逗号后竖线/双引号两账叠加）/冒号（协议/盘符式段首，余冒号账逐个计、段内冒号同计，不入段首合并账防双计）/小于号（重定向式段首，XS 非法字符账逐字计、段内小于号同计，不入段首合并账防双计）/大于号（重定向式段首，XS 非法字符账逐字计、段内大于号同计，不入段首合并账防双计）/问号（glob 单字符式段首，XS 非法字符账逐字计、段内问号同计，不入段首合并账防双计）/星号（glob 通配式段首，XS 非法字符账逐字计、段内星号同计，不入段首合并账防双计）/美元号（变量展开式段首，裸 $ 账逐个计、段内裸 $ 同计，不入段首合并账防双计，${NAME} 段首合法）/反斜杠（Windows 分隔式段首，纯反斜杠相对路径合法，首部绝对/UNC 与斜杠相邻混合+空段入账，不入段首合并账防双计）/斜杠（POSIX 分隔式段首，纯斜杠相对路径合法，首部绝对/UNC 与内部空段入账，不入段首合并账防双计）/点（隐藏段式段首，隐藏段合法，纯点段只入内部点段/上跳/尾随点账，不入段首合并账防双计）/下划线（标识符式段首，段首下划线合法零计，不入段首合并账防双计）/数字（版本式段首，段首数字合法零计，不入段首合并账防双计）/字母（标识符式段首，段首字母合法零计，不入段首合并账防双计）/汉字（CJK 标识符式段首，段首汉字合法零计，不入段首合并账防双计）/假名（假名标识符式段首，段首假名合法零计，不入段首合并账防双计）/谚文（谚文标识符式段首，段首谚文合法零计，不入段首合并账防双计）/西里尔（西里尔标识符式段首，段首西里尔合法零计，不入段首合并账防双计）/希腊（希腊标识符式段首，段首希腊合法零计，不入段首合并账防双计）/希伯来（希伯来标识符式段首，段首希伯来合法零计，不入段首合并账防双计）/阿拉伯（阿拉伯标识符式段首，段首阿拉伯合法零计，不入段首合并账防双计）/天城文（天城文标识符式段首，段首天城文合法零计，不入段首合并账防双计）/泰文（泰文标识符式段首，段首泰文合法零计，不入段首合并账防双计）/老挝文（老挝文标识符式段首，段首老挝文合法零计，不入段首合并账防双计）/缅甸文（缅甸文标识符式段首，段首缅甸文合法零计，不入段首合并账防双计）/高棉文（高棉文标识符式段首，段首高棉文合法零计，不入段首合并账防双计）/蒙古文（蒙古文标识符式段首，段首蒙古文合法零计，不入段首合并账防双计）/藏文（藏文标识符式段首，段首藏文合法零计，不入段首合并账防双计）/僧伽罗文（僧伽罗文标识符式段首，段首僧伽罗文合法零计，不入段首合并账防双计）/马拉雅拉姆文（马拉雅拉姆文标识符式段首，段首马拉雅拉姆文合法零计，不入段首合并账防双计）/泰米尔文（泰米尔文标识符式段首，段首泰米尔文合法零计，不入段首合并账防双计）/泰卢固文（泰卢固文标识符式段首，段首泰卢固文合法零计，不入段首合并账防双计）/卡纳达文（卡纳达文标识符式段首，段首卡纳达文合法零计，不入段首合并账防双计）/古吉拉特文（古吉拉特文标识符式段首，段首古吉拉特文合法零计，不入段首合并账防双计）/旁遮普文（旁遮普文标识符式段首，段首旁遮普文合法零计，不入段首合并账防双计）/孟加拉文（孟加拉文标识符式段首，段首孟加拉文合法零计，不入段首合并账防双计）/奥里亚文（奥里亚文标识符式段首，段首奥里亚文合法零计，不入段首合并账防双计）/阿萨姆文（阿萨姆文标识符式段首，段首阿萨姆文合法零计，不入段首合并账防双计）/马尔代夫文（马尔代夫文标识符式段首，段首马尔代夫文合法零计，不入段首合并账防双计）/叙利亚文（叙利亚文标识符式段首，段首叙利亚文合法零计，不入段首合并账防双计）/撒马利亚文（撒马利亚文标识符式段首，段首撒马利亚文合法零计，不入段首合并账防双计）/曼达文（曼达文标识符式段首，段首曼达文合法零计，不入段首合并账防双计）/帝国阿拉米文（帝国阿拉米文标识符式段首，段首帝国阿拉米文合法零计，不入段首合并账防双计）/帕尔米拉文（帕尔米拉文标识符式段首，段首帕尔米拉文合法零计，不入段首合并账防双计）/纳巴泰文（纳巴泰文标识符式段首，段首纳巴泰文合法零计，不入段首合并账防双计）/哈特拉文（哈特拉文标识符式段首，段首哈特拉文合法零计，不入段首合并账防双计）/古北阿拉伯文（古北阿拉伯文标识符式段首，段首古北阿拉伯文合法零计，不入段首合并账防双计）/古南阿拉伯文（古南阿拉伯文标识符式段首，段首古南阿拉伯文合法零计，不入段首合并账防双计）/摩尼文（摩尼文标识符式段首，段首摩尼文合法零计，不入段首合并账防双计）/阿维斯陀文（阿维斯陀文标识符式段首，段首阿维斯陀文合法零计，不入段首合并账防双计）/铭文巴列维文（铭文巴列维文标识符式段首，段首铭文巴列维文合法零计，不入段首合并账防双计）/铭文帕提亚文（铭文帕提亚文标识符式段首，段首铭文帕提亚文合法零计，不入段首合并账防双计）/古意大利文（古意大利文标识符式段首，段首古意大利文合法零计，不入段首合并账防双计）/古匈牙利文（古匈牙利文标识符式段首，段首古匈牙利文合法零计，不入段首合并账防双计）/古波斯楔形文（古波斯楔形文标识符式段首，段首古波斯楔形文合法零计，不入段首合并账防双计）/乌加里特文（乌加里特文标识符式段首，段首乌加里特文合法零计，不入段首合并账防双计）/吕基亚文（吕基亚文标识符式段首，段首吕基亚文合法零计，不入段首合并账防双计）/吕底亚文（吕底亚文标识符式段首，段首吕底亚文合法零计，不入段首合并账防双计）/卡里亚文（卡里亚文标识符式段首，段首卡里亚文合法零计，不入段首合并账防双计）/腓尼基文（腓尼基文标识符式段首，段首腓尼基文合法零计，不入段首合并账防双计）/佉卢文（佉卢文标识符式段首，段首佉卢文字母/数字/标点合法零计、本族组合记号段首照孤儿账计一，不入段首合并账防双计）/婆罗米文（婆罗米文标识符式段首，段首婆罗米文字母/数字/标点合法零计、本族组合记号段首照孤儿账计一，不入段首合并账防双计）/悉昙文（悉昙文标识符式段首，段首悉昙文字母/标点合法零计、本族组合记号段首照孤儿账计一，不入段首合并账防双计）/格兰塔文（格兰塔文标识符式段首，段首格兰塔文字母合法零计、本族组合记号段首照孤儿账计一，不入段首合并账防双计）/沙拉达文（沙拉达文标识符式段首，段首沙拉达文字母/数字/标点合法零计、本族组合记号段首照孤儿账计一，不入段首合并账防双计）/glob 括号字符类（逐类计）/花括号展开（逐组计，字母/整数范围可选带符号步长、混合端点不计）/命令替换反引号（逐对计，$(...) 由裸 $ 账计）/进程替换 <(...)/>(...)（< 与 > 非法字符账逐字计）/ANSI-C 引号 $'...'（裸 $ 账计一、中间段 $'dir'/a.step 同计一、闭合引号在扩展名后另计扩展名账）/本地化翻译引号 $"..."（裸 $ 账计一、双引号非法字符逐字计、闭合引号在扩展名后另计扩展名账）/算术展开 $((...))（裸 $ 账逐个计一、括号字面合法）/旧式算术 $[...]（裸 $ 一与字符类一叠加共二）/历史展开段内 !!/历史替换段内 !^（同一非重叠扫描逐处计，a!!^ 只计一处、段首连串只入段首账、!$ 由段首/裸 $ 账计）/非法字符/段长总长超限（总长按 UTF-16 码元计）/UNC 与设备路径前缀（盘符前缀剥离后逐段判定）/Windows 环境变量 %VAR% 前后邻接拼接（前点豁免只限段首隐藏段）/内部点段/8.3 短文件名波浪号/混合分隔符/波浪号家目录展开形态等形态偏差同入披露计数（unknown 账），非 finding、不改判定。未分配码点按运行时 Unicode 版本判定，旧运行时计披露、新运行时合法零计，跨版本差异只入披露账。

局限同样写在这里：十五块板出现的 HARD 是候选几何负载，不是已确认制造缺陷；包络口径相对中心线口径抬高的 finding 属几何模型变化，不是阈值调优；公开板缺少编辑器/DRC 独立真值，因此不报告「零误报」；T1 的几何短路已检出，但「引脚对调」与盲测不属于本次几何判定范围。旧中心线口径的 10,811 / 501 / 0 与本次 23,349 / 2,333 的 foreign SHORT=0 不是同一把尺子，不能当作缺陷率增长或下降。

## 安装与运行

环境：Python 3.10+；嘉立创EDA专业版桌面客户端 4.1.70+（CLI 路径需要）。

```bash
# 源文件直解路（无需启动 EDA）
PYTHONPATH=src python3 -m geotruth.cli scan path/to/Page.esch2
PYTHONPATH=src python3 -m geotruth.cli check1 path/to/Page.esch2
PYTHONPATH=src python3 -m geotruth.cli check1 path/to/sheet.kicad_sch
PYTHONPATH=src python3 -m geotruth.cli check2 path/to/Page.esch2 path/to/PCB2.epcb2
PYTHONPATH=src python3 -m geotruth.cli check2 path/to/Page.esch2 path/to/board.kicad_pcb
PYTHONPATH=src python3 -m geotruth.cli check2 path/to/sheet.kicad_sch path/to/board.kicad_pcb
PYTHONPATH=src python3 -m geotruth.cli check3 path/to/PCB2.epcb2 [--min-spacing 6] [--pour-clearance 6]
PYTHONPATH=src python3 -m geotruth.cli check3 path/to/board.kicad_pcb [--min-spacing 6] [--pour-clearance 6]
PYTHONPATH=src python3 -m geotruth.cli scan path/to/board.kicad_pcb
PYTHONPATH=src python3 -m geotruth.cli report path/to/board.kicad_pcb -o out.html
PYTHONPATH=src python3 -m geotruth.cli check4 path/to/production_package path/to/PCB2.epcb2 [--tolerance 0.01]
PYTHONPATH=src python3 -m geotruth.cli check4 path/to/production_package path/to/board.kicad_pcb [--tolerance 0.01]

# 测试
python -m pytest tests/ -q   # 或见 tests 内说明的纯 python 跑法
```

## 可运行验收用例

以下三条都可在仓库根目录直接执行；预期值来自当前 fixture，不是从文档反推。

**用例 1：KiCad 事故板的几何短路**

```bash
PYTHONPATH=src python3 -m geotruth.cli check3 tests/fixtures/kicad/sht40-bare-accident.kicad_pcb --min-spacing 6
```

期望：命令退出码 0，输出 JSON 中出现 2 条 HARD finding；至少包含 `FOREIGN_NET_SHORT` 与 `SPACING_VIOLATION`，说明事故版的线网穿插与低于 6 mil 的间距都被复核。这只验证几何结论，不是对「引脚对调」的断言。

**用例 2：六层 fixture 的 POUR 保护假设**

```bash
PYTHONPATH=src python3 -m geotruth.cli check3 tests/fixtures/sixlayer/fixed-node-6l.epru
```

期望：退出码 0；默认参数下 `elements=68`，`findings=64`，严格按 `raw_hard=0`、`dispositioned_hard=0` 计；64 条 finding 的 `level` 为 `WARN`，并带 `pour-clearance-assumed`。这是完整包络 keepout 假设下的显式降级，不是「零发现」。把 GND 走线改到真实 3 mil 平行段的变异则会回到 HARD 语义（见 `CHECK3_V2_REPORT.md` 与 `tests/test_pour_semantics.py`）。

**用例 3：注入故障召回（固定 25 例）**

```bash
PYTHONPATH=src python3 tools/run_t4.py --out /tmp/geotruth-t4-verify.json
```

期望：运行完毕后结果 JSON 的 `summary.open_circuit.detected=5`、`summary.foreign_short.detected=5`、`summary.pin_swap.detected=5`、`summary.via_failure.detected=5`、`summary.package_drift.detected=5`，整体 `summary.overall.injected=25`、`summary.overall.detected=25`、`summary.pass=true`；五类单独写明均为 5/5，不用「约 100%」代替原始计数。该批次是确定性合成注入，不代表真实事故板召回率，也不替代 `T2_REPORT.md` 的负样本不可用性说明。输出写到 `/tmp`，避免覆盖仓库中的证据稿。

## 与嘉立创EDA CLI 的关系

- 客户端版本 4.1.126 实测：`lceda-pro doctor` → `connected: true`；
  无头会话经 `open --headless` 建立，Source API（放件/取引脚几何/网表回读）全线验证通过，
  最小闭环演示工程与报告随仓库 `docs/` 留档（开发记录）。

## 许可证

MIT
