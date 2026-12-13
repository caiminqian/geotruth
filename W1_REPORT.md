# W1 完成报告（2026-12-12）

## 范围

按 `docs/ROADMAP.md` W1 清单完成：统计口径定稿、语料 manifest 骨架建立、Demo 语料
黄金测试冻结，并在本地提交。本轮未修改任何检查算法，未执行下载，也未推送。

## 完成项

1. **统计口径 `docs/metrics.md`**
   - 定义 HARD / WARN / INFO 三级及其统计用途；只有 HARD finding 可以进入误报率。
   - 距离型规则按 `d` 与规则值 `R` 划分：`d < R` 为 HARD（含接触/重叠），`R ≤ d < 1.25R`
     为可选的 WARN 提示，`d ≥ 1.25R` 不产生告警；绝对数量类缺陷不按倍数降级。
   - 假阳性采用「干净样本板中至少一条 HARD」定义，按板计数，并要求在 `F/n` 之外同时
     给出 Wilson 单侧 95% 上界；`3/n` 仅作为零事件规则的近似附注，不写成「零失败率」。
   - 检出率分别设单类 ≥80%、总体 ≥90%；每类小样本必须报原始分数，禁止事后挑阈值或
     替换样本。
   - 明确真实板与合成板分开统计；生成器/种子与 test-set 说明同批留档。
   - 正式报告冻结 `checker_commit`、规范化参数哈希、`corpus/manifest.csv` 哈希，并在
     报告内列出参数值而不只留指纹。

2. **语料目录 `corpus/`**
   - `corpus/manifest.csv` 定义七列：`board_id`、`layer_count`、`source_url`、
     `protocol`、`sha256`、`fetched_at`、`synthetic`；W1 只冻结表头，不预填尚未取得
     来源、授权和哈希的行。
   - `corpus/README.md` 说明字段语义、UTF-8/CSV 约束以及下载后校验和用完删除的操作
     流程。
   - 明确只保存 manifest：不提交开源工程原件、EDA 导出工程包或 Gerber 压缩包。写明
     理由是许可/再分发范围、项目外链的 EDA 库、仓库体积，以及 SHA-256 已足以提供
     字节级复现；另附来源失效和哈希不符时的停止规则，避免悄悄替换样本。

3. **冻结测试 `tests/test_golden.py`**
   - 检查①：Demo 原理图零 finding。
   - 检查②：baseline 匹配 2 个物理器件（D1/R1），error/info/no-reference 均为 0，
     覆盖计数为 5、2、3、0、2、2；逐器件 `symbol_pins/pcb_pads` 均为 2。
   - 检查③：12 个几何元素（LINE 7、VIA 1、PAD 4）；默认阈值下零 finding；将
     `--min-spacing` 抬到 10 mil 时恰好一条 `SPACING_VIOLATION`，实测间距 9.569 mil。
   - 检查④：生产包对账零 finding；源 PCB 4 个焊盘、1 个孔；Gerber 顶层
     2 条 pad stroke（4 个端点）、1 个 via 点、9 条走线段；BOM/PnP 各 2 行；钻孔
     1 个 0.508 mm 的孔。

## 验证

```bash
python3 -m pytest tests/ -q
```

在当前沙箱验证为 **31 passed**（改动前的 27 个既有测试 + 新增 4 个 golden 断言）。
测试使用现有 fixture，不修改 `tests/fixtures/`。

## 本轮边界

- `corpus/manifest.csv` 有意处于零数据行状态；没有为了凑表而登记缺少来源、哈希或许可的
  板。W2 起逐个录入，任何新行都需先完成 README 中的合规核查。
- `metrics.md` 是统计口径，不是实现中的告警分类器：本次没有在检查代码里增加新的
  WARN finding，以免改变 golden 计数；现有 HARD/INFO finding 的分级在文档中保持
  与当前输出兼容。
- 本地提交完成后未执行 `git push`；报告与提交在同一次提交中，不拆分。
