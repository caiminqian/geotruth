# HTML 报告模块（report_html）

单文件、自包含、可离线打开的 PCB 检查报告。与 T4 注入线并行开发，
未触碰 check1–4 / inject 的判定逻辑（cli.py 仅追加 report 子命令）。

## 用法

```bash
# 对 PCB 源文件内部跑 check3 并渲染 HTML（阈值参数与 check3 相同）
PYTHONPATH=src python3 -m geotruth.cli report <file.epcb2|file.epru> -o out.html \
    [--min-spacing N] [--pour-clearance N]
```

stdout 打印 JSON 摘要（file / output / bytes / findings / hard / warn / info），
可进 CI。`-o` 亦可写作 `--output` / `--output=PATH`；输出目录不存在时自动创建。
写入失败返回 1，参数不合法返回 2（与既有子命令口径一致）。

Python API：

```python
from geotruth.report_html import build_report, generate_report, render_html, collect_board

result, html_text = build_report("board.epcb2")     # result 与 cli.check3 输出同构
html_text = generate_report("board.epcb2")          # 只要 HTML
html_text = render_html(check1_or_2_or_4_result)    # 任意 check 的 findings JSON（无板图亦可）
```

## 页面内容

1. **顶部结论卡**：HARD / WARN / INFO 计数 + 合计；结论横幅分三档
   （有 HARD → 缺陷断言须修复；仅 WARN → 待人工复核；零发现 →
   “本次检查范围内未见异常”，**不写“整板干净”**，口径如实）。
2. **SVG 板图**：
   - 焊盘 / 走线 / 过孔 / 铺铜按层着色：Top 红 `#d62728`、Bottom 蓝
     `#1f77b4`、In1–In4 绿 / 橙 / 紫 / 青，贯穿多层（MULTI 焊盘 / 过孔）
     金色 `#b8860b`；POUR 半透明填充（0.22）不遮挡下层；
   - 板框优先取 PCB 块 `layerId=11`（OUTLINE）的 POLY；缺失时回退
     元素 + finding 包围盒外扩 6%（Demo 板无板框记录，走回退路）；
   - 图例可点击开关层；级别 chips 同步过滤表格行与 SVG 标记；
   - **finding 红圈**画在 finding 记录的 (x, y) 锚点，可点击；check3 的
     `detail.center_b`（异网元素中心）与锚点不同时另画虚线小红圈——
     六层板的 POUR–PAD 重叠锚点都在铺铜中心（3 个点堆 64 条），
     虚线圈把可操作位置（焊盘）分散展开，两者点击都定位同一表格行；
   - 走线宽度取源 LINE 记录 `width` 字段（check3 的 Segment 不保留宽度，
     本模块按 primitive_id 回查原始记录）；孔洞不画出，与 check3
     “孔洞不从外轮廓挖掉”的保守口径一致，不虚构孔径。
3. **findings 表格**：# / 级别 / 类型 / 网络 / 坐标 (mil) / 说明；
   点击行高亮对应 SVG 标记（脉冲 + 投影），点击标记反向高亮并滚动到行。

## 级别归一（check1/2/3/4 词汇 → HARD/WARN/INFO）

优先级：顶层 `level` > `detail.level` > `severity` > `detail.severity`；
映射 error/fatal/critical→HARD、warning→WARN、info/note/notice→INFO；
皆无（check1 / check4 的 Finding）默认 HARD，未知词保守归 HARD。
check3 的 `PourFinding.level`（HARD/WARN）原样保留。

## 坐标与方向口径

- 单位为源文件画布单位 mil（六层 fixture 的 CANVAS 虽声明 `unit=mm`，
  数值实为 mil，见 check3.py 模块 docstring 的实测层表）；
- EDA 画布 Y 轴向上，SVG 屏幕 Y 轴向下，渲染统一 y → −y 翻转；
- 层号提取与 check3 同口径：LAYER 的层号在 head id 的 JSON 列表末位
  （六层文件 body 无 layerId；Demo 导出变体 body 带 layerId，作回退）。

## 确定性与零外部资源

- 同一输入（含同一 file 路径字符串）**逐字节**输出相同：无时间戳、
  无随机数、层图例按层号数值排序、坐标统一 `%.3f`；
- 内嵌 CSS/JS，无 `<link>`、无外部 `<script src>`、无图片/字体/
  `@import`/`url()`，连 SVG xmlns 都不写（HTML5 内联 SVG 不需要，
  避免任何 http 字符串）；全部动态文本经 `html.escape`，finding
  message 里的 `<script>` 会被转义（有测试覆盖）。

## 样例与无头校验（2026-12-14 复核）

| 样例 | 板 | 大小 | SHA-256 | findings |
|---|---|---:|---|---|
| `reports/sample-demo.html` | `tests/fixtures/pcb_wired/PCB2.epcb2`（CLI Demo 最小闭环，2 层） | 10,234 B | `9bf5b2649e84630e707b8173fe7ab8046c4bd67de2e461c0189b69c1ceb07719` | 0（HARD 0 / WARN 0 / INFO 0） |
| `reports/sample-sixlayer.html` | `tests/fixtures/sixlayer/fixed-node-6l.epru`（六层固定节点主板） | 78,204 B | `54a65ae120aa7d783a2440d9ff6d1588c8c42445aad373c87248a288edee413e` | 64（全 WARN，POUR keepout 假定） |

生成命令即上文 CLI（仓库根、相对路径）。无头校验全过：

- HTMLParser 标签配对：0 错、0 未闭合；`<!DOCTYPE html>` 开头、
  `</html>` 收尾；html/head/body/svg/table/style/script 各恰 1 个；
- 外部资源扫描：`http://`、`https://`、`<link`、`@import`、`url(`、
  `src=`、`xmlns`、`<iframe`、`<img` 全部 0 命中；
- 内嵌 JS 经 `node --check` 语法校验通过（两份样例）；
- 关键元素计数：Demo 7 条走线 / 4 矩形焊盘 / 1 过孔；六层 64 表格行、
  64 锚点红圈 + 64 虚线圈、板框 + 4 POUR、层图例 5 项（Top / In1 /
  In2 / In4 / MULTI——In3.Cu 与 Bottom 在本布局阶段 fixture 无几何，
  图例只列有元素的层，属预期）；
- 确定性：同输入两次生成逐字节相同，且与提交样例逐字节一致（有测试）。

## 测试

`tests/test_report_html.py`（19 例）：生成确定性（Demo / 六层 / 变阈值 /
提交样例可复现）、关键元素与计数、标记–行 data-idx 关联、级别归一词汇表、
无板几何的通用 findings 渲染、HTML 转义（注入 message）、空 findings、
板几何收集（板框 / 铜层集 / 层名 / 走线宽度）、CLI report（写文件 +
摘要 JSON / 六层摘要 / 坏参数 rc 2 / 缺文件 rc 1 / usage 含 report）。

全套：`PYTHONPATH=... python3 -m pytest tests/ -q` → **59 passed**
（40 既有 + 19 新增，既有测试零回归）。

## 已知边界（如实标注）

- 板图只渲染 check3 纳入判定的网络化元素 + 板框；丝印 / 阻焊 / 器件
  外框不画（与判定口径一致，不冒充完整 CAM 视图）；
- 过孔 / 焊盘孔洞不画；ARC/CARC 曲线路径不采样（沿用 check3 口径）；
- 六层样例的 64 条 WARN 是“声明 POUR 包络与异网焊盘包络相交”的几何
  事实 + keepout 假定，不是最终铜皮短路断言（页脚与横幅均注明）；
- 锚点堆叠（多条 finding 共享铺铜中心）靠虚线 center_b 圈与表格导航
  化解，不虚构分散坐标；
- 报告不含时间戳（确定性优先）；溯源靠 file 字段与阈值参数。

## 文件清单

- `src/geotruth/report_html.py`（新增，渲染模块）
- `src/geotruth/cli.py`（追加 report 子命令与 usage，未动既有分支）
- `tests/test_report_html.py`（新增）
- `reports/sample-demo.html`、`reports/sample-sixlayer.html`（样例）
- `HTML_REPORT.md`（本文）
