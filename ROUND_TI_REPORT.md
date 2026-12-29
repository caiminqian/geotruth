# Round TI 报告（queue H step 132，实质面）

基线 `64b0e76`，代码+测试提交 `5c4a787`，本报告随后提交。no push，
stage 按文件名，无关报告改动（EQ/ES/EX/FL/HS/IA/JE 等）未碰。

## 1. 源工程容器面（.eprj3/.esch2/.epcb2，parse.py）

合成证明改前坐实：

- 深嵌套 JSON（2 万层）`RecursionError`、超长整数（5001 位）
  `ValueError`（int 位数上限）裸崩全部入口（check1/2/3/4/scan）。
- UTF-8 BOM 让首条记录静默丢失；UTF-16（带/不带 BOM）整文件
  静默零记录。
- 截断尾行、无 `||` 垃圾行、非 dict head/body 静默丢弃无披露
  （截断文件静默少报）；重复 JSON 键静默后值覆盖；NaN/Infinity
  常量静默进下游。
- 整文件 `read_text` + `splitlines` 双份内存。

现：流式逐行读；编码嗅探救援（UTF-8 BOM / UTF-16 BOM / 无 BOM
NUL 奇偶）；畸形行跳过计数 `malformed_record_lines`，重复键计数
`malformed_record_duplicate_keys`（保留后值），非有限常量计数
`malformed_record_nonfinite_constants`（保留值，下游严格判定
照旧）。stats 接线 check1/check2（双加载器）/check3/check4
（coverage 动态键）/extract/cli scan·check1·check3，非零才带
动态键。注：check2 同一文件作两参数时记录行计数双计（两加载器
各读一遍，与既有字段分工计数口径不同，已知边界）。

## 2. check3 几何退化面

合成证明改前坐实：

- 零长 LINE width>0 整条静默丢弃：铜点与异网 VIA 重叠不报
  SHORT（近零长 0.001 却报，口径断裂）。现零长且 width>0 按
  直径=width 圆铜点入模（kind=LINE），width<=0/未设仍无铜
  丢弃；layerId/width/id 随之被取用计数（旧 pin 期望同步
  更新：退化 LINE 下游字段现计数、几何签名元素数 5→12）。
- 共线 POUR（零面积）按零宽线参与判定可假报 SHORT；<3 点
  多边形静默丢弃。现整条不进几何并计数
  `malformed_degenerate_polygon_inputs`（cli 动态键）。
  自交 bowtie 叶内判铜、凹口不判，此前已正确，pin 住。
- 空多边形 `_element_bbox`/`_polygon_circle_distance`/
  `Polygon.center` 的 `min()`/除零裸崩；现守卫（点盒/原点/
  inf，与既有空多边形距离 inf 口径一致）。共线重叠、微间隙
  共线、单点多边形此前已正确。

## 3. report_html 注入面复核

kind/message/detail 网络名/路径/title/source_path 全字段转义，
属性引号、`javascript:` 伪协议、`</title>`/`<img onerror>`
均不原样进 HTML，唯一 `<script>` 为内嵌交互脚本。此前已
正确，新增全字段 pin（旧 pin 只覆盖 message/net）。

## 4. TH 交叉残留三项

- 只含底铜/钻孔 zip 与散装顶层并存：散装胜出但 zip 内容此前
  静默丢弃。`_pick_zip` 现返回丢弃计数，有内容（铜皮候选/
  钻孔成员）未选中 zip 计 `package_notes`
  `discarded_package_zip_count` 披露；无内容 zip 不计数。
  多 zip 未选中者同口径。
- `silk_g1.g2`：敏感子串现先于 `.g<数字>` 分支排除（无 Layer
  头不再按内层铜皮入账）；Layer 头明确铜皮仍优先
  （`mask_g2.g2` + Inner1 仍铜皮）。
- 千分位首段位数放宽：`1000,000`/`1000,500` 现拒绝降级
  None，与 `1,000` 口径一致；`1000,5` 逗号小数保留。

## 5. 测试与零案例

20 脚本 plain runner 全 rc=0（TMPDIR 指向 workspace tmp_verify，
先清 /tmp/gtverify）：check1 **28** / check2 52 / check3 **61** /
check4 95 / kicad 16 / report_html·inject·attribute PASS /
coverage audit rc=0。新增 pin：check1 容器、check3 退化几何、
report_html 注入全字段各一；TH 残留并入 TH pin。旧 pin 期望
更新均为新披露/新几何口径（非有限常量计数、零长铜点入模），
逐处注释注明。

零案例：git archive 基线与改后同法序列化（sort_keys、剥基线
路径）cmp 四文件逐字一致，无 malformed/unclosed/discarded 键：
check1 63B `8ffff7024869…`、check2 1204B `3b81d328b513…`、
check3 341B `0c751436cbef…`、check4 6605B `5a5ba035175d…`
（本轮口径，不可跨轮比字节数）。

## 6. TJ 提案

check1 原理图几何面新鲜横扫（退化线段/共线重叠/镜像旋转组合
连通判定）+ check2 符号-封装映射面畸形横扫（重复位号/同名
多封装/引脚号形态）+ attribute 归因面畸形横扫（超时/空结果/
模型输出形态）。
