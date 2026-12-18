# Acceptance Report — GeoTruth v1

日期：2026-12-18
范围：本次提交的验收表、README 验收摘要与三条可运行用例、演示视频脚本。未推送（`git push` 未执行）。

## 交付物

1. `docs/ACCEPTANCE.md` —— 目标/指标/当前实测/证据文件/状态的统一验收表。明示区分六类量：raw HARD、dispositioned HARD、confirmed short、WARN、注入召回和测试覆盖。
2. `README.md` —— 顶部保留 `## #嘉立创EDA AI生态热身赛` 标题；新增「当前验收摘要」，以及 3 条可在仓库根目录直接运行的用例（KiCad 事故板、六层 POUR fixture、T4 固定注入）。
3. `docs/VIDEO_SCRIPT.md` —— 约 9–10 分钟按场景/时间码给出的演示脚本，包含故障可视化与“已确认短路”口径边界；建议素材与剪辑约束已写入。
4. `ACCEPT_REPORT.md` —— 本提交报告。

## 数字与可复现性

- 七块真实 `.epru` 板复扫：22,457 个元素、9,779 条 finding、**raw HARD 2,775 = dispositioned HARD 2,775**；WARN 7,004（全部 `pour-clearance-assumed`）。
- **已裁决确认短路（confirmed short）= 0**。该 0 是「没有 finding 达到 confirmed 状态」，不是「没有几何候选」；2,775 条 finding 仍全部保留，按 `reports/hard8_analysis.json` 与 `reports/hard8_findings.csv` 的 disposition 归类。
- HARD 互斥分解：`foreign_net_hard` 189 + `multi_label_island_review` 2,088 + `multi_label_island__pour_outline_review` 498 = 2,775；原表没有 `unclassified` 或空标签。
- T4：固定合成注入集 25/25（`open_circuit`、`foreign_short`、`pin_swap`、`via_failure`、`package_drift` 各 5/5），对应 `reports/t4-20261217.json`；该集合不是真实事故板抽样。
- 测试：17 个 `tests/test_*.py` 脚本、130 个 `def test_*` 函数；在无 `pytest` 的 base 环境逐脚本执行，全部退出码 0。`python3 -m pytest` 仍保留为可选加速/复核命令，不把它写成当前环境默认前置。

## 验证记录

已执行：

```bash
for t in tests/test_*.py; do PYTHONPATH=src python3 "$t"; done
python3 -m geotruth.cli check3 tests/fixtures/kicad/sht40-bare-accident.kicad_pcb --min-spacing 6
python3 -m geotruth.cli check3 tests/fixtures/sixlayer/fixed-node-6l.epru
python3 -m json.tool reports/t4-20261217.json >/dev/null
```

结果：17/17 脚本 rc=0；事故板输出 2 条 HARD；六层 fixture 输出 68 元素、64 条 finding、raw/dispositioned HARD 为 0、64 条 WARN；T4 JSON 解析正常，`summary` 中五类均为 5/5。上述用例均只读已提交 fixture/结果，没有改写语料或历史指标。

## 明确未做

- 未把 `2,775` 降为 0；未调 `min_spacing`/`pour_clearance` 重取数；未删除 finding 或改 WARN 级别。
- 未把 `0` confirmed short 写成「没有短路」或「全部误报」。
- 未把 T4 的 25/25 写成真实事故召回率。
- 未执行任何 `git push` 或改写历史。

## 残余风险 / 读者边界

- `docs/metrics.md` 的 §7 裁决仍要求「确认短路为 0」也有逐条采证；本批只有没有 confirmed 记录，不能据此推断「确认短路已被证伪」。
- 六层 fixture 的 64 WARN 属于既有显式 anti-pad 假设；它不等于 0 finding。
- T2 成功件仍缺编辑器级干净真值；README 因此不用「零误报」表述。
