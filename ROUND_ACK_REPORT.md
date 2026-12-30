# Round ACK 报告（step 368）

提交：`1289e12`（代码+测试+README）+ `ca15e57`（ACH–ACJ 网页席 DeepSeek 残差）+ `6c0c5f7`（Kimi 残差）+ `05e5c32`（Qwen 残差）+ 本报告。基线 `dfa259e`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首巴姆穆文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+A6A0..U+A6E5）、字母数字 Nl（U+A6E6..U+A6EF）、组合记号 Mn（U+A6F0..U+A6F1）、标点 Po（U+A6F2..U+A6F7），块内未分配 U+A6F8..U+A6FF。合成探针无静默洞：字母/字母数字/标点段首合法零计（四码点巴姆穆词、内部段、单字基名 U+A6A0、字母数字 mo U+A6E6 段首、koghom U+A6EF 词尾、njaemli U+A6F2 段首、句号 U+A6F3/冒号 U+A6F4/逗号 U+A6F5/分号 U+A6F6/问号 U+A6F7 词尾、末字母 U+A6E5 词尾、本族组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；本族与通用组合记号段首入孤儿账、块内未分配入未分配账（Unicode 版本分档同 ABU，未来赋值跳过该例，`_skipped<=5`/`_ran>=40` 最低运行守卫；零循环另带 Cn 守卫，旧运行时合法字母为 Cn 时跳过该例而非假红，`_zskipped<=5`/`_zran>=20`（Qwen 残差收紧，原 25 恒真），版本钉 unicodedata 15.0.0 实测）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照，四码点词计一），重复 model 逐个判。无判定改动（仅口径注释），README 枚举补段首巴姆穆文、计数同步。新增 `test_ack_footprint_model_path_segment_leading_bamum`。
2. **dimension 内 gr_text effects 重复 justify：sound pin（ACH 强化）。** 单挂 right bottom mirror 零计，十三重复=12、空好交替十一对双序各 32、十二裸原子双序各 12、十二仅 bogus=23、十一双畸形=17、五轮数值/引号/bogus/bogus=35、十一重复与 hide 双畸形=13、缺尾=12/11、缺 font=12；leader/center/radial 同口径 13/33、14/25、14/14；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂七重复各计六、property 七重复入 footprint 账六。无判定改动。新增 `test_ack_board_edge_dimension_gr_text_effects_repeat_justify_arbitration`。
3. **anchor circle×gr_line SE 偏移舌形 gap 旋转变体精确 pin（ACF 八分之一圈强化至十六分之一圈）。** SE 对角线段 (12.5,-25)-(22.5,-15) 宽 2，旋转 11.25°/56.25°/101.25°/146.25°/191.25°/236.25°/281.25°/326.25° 两侧舌/端帽舌/锚四舌恒精确 0.5、线心/锚心恒 -2、逆序端帽互换、宽描边原端帽舌 -0.5、零宽只剩锚圆、type 序与端帽半径不变。文件解析 footprint 旋转 157.5° 同 mm 几何零 unknown、四元素、旋转端帽心精确、unknown 键不虚构。新增 check3 测试 1 个。
4. **ACH–ACJ 网页席 DeepSeek 残差：sound pin，无真洞。** image at nan/inf 坐标与角度探针：`_signed_mm` 已拒非有限值，坐标对计一、角度计一、组合 `(at nan inf nan)`/`(at nan 0 720)` 计二，±360 合法零计，非有限无静默。嵌套 `(data ("1234"))` 作嵌套列表 token 计一（平坦引号数字形 base64 `(data "1234")` 零计对照），嵌套裸数值同计一。`type(x) is str` 审计：`src/geotruth/kicad.py` 无精确类型检查（grep 零命中，全程 isinstance），`_QuotedStr` 子类 token 过全部 str 门。Unicode 旧运行时分档守卫口径见面 1（版本钉 unicodedata 15.0.0）。计数归属误读不改。新增 `test_ack_ach_acj_web_residual_image_nonfinite_quoted`。

5. **ACH–ACJ 网页席 Kimi 残差：指控不成立，pin 落地。** 称 ACJ Vai 分档守卫 `==Cn` 反了、未分配例被静默跳过；实测复现：`==Cn` 守卫在零循环（合法字母仅旧运行时为 Cn 时跳过），计数循环守卫为未分配元组上 `!=Cn`（未来赋值跳过），unicodedata 15.0.0 下两守卫均不跳过，合法 Vai 零计、未分配 U+A62C/U+A630/U+A63F 各计一。同类守卫对核 ACG/ACH/ACI/ACK 四族一致。新增 `test_ack_ach_acj_kimi_vai_guard_caliber_pin`。

6. **ACH–ACJ 网页席 Qwen 残差：真洞修。** 空转守卫 `_zskipped<=25`（25 例恒真）五族收紧至 `<=5`，ACH/ACI/ACJ 重复元组去重 11 行；data 引号垃圾 `(data "")`/`(data " ")`/`(data "!!!!")` 静默零计真洞修——data token 须为引号 base64 字母表非空串，空/空白/表外字符与裸原子逐个计；`(at bogus 0 360)`=1 与嵌套列表槽各计一 pin；ACK justify 断言消息补 want 同步。新增 `test_ack_ach_acj_qwen_residual_image_data_at`。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 292 / check4 132 / kicad 471，函数合计 1227（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定；残差批后 test_kicad 复跑 469 全绿、Kimi pin 单跑通过）。
- 零案例改前/改后（残差后复核）同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 05e5c32` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACL 提案（step 369，实质面）

model 路径段首巴姆穆补充文（Bamum Supplement）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
