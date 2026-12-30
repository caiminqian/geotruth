# Round ACT 报告（step 377）

无既有断言删除。

## 三面结论

1. **model 路径段首奥尔奇基文**：合成探针无静默洞，sound pin。数字 Nd U+1C50..U+1C59、字母 Lo U+1C5A..U+1C77、修饰字母 Lm U+1C78..U+1C7D、标点 Po U+1C7E..U+1C7F 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/首末标点与数字零九及修饰字母段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；块内全分配（unicodedata 15.0.0 核实），无本族组合记号与未分配码点，通用组合记号段首照孤儿账（Unicode 分档同 ABU，零循环 `_zskipped<=5`/`_zran>=20`、计数循环 `_skipped==0`/`_ran>=40`，版本钉 unicodedata 15.0.0），ZWJ/ZWNJ 照 Cf、全角空格/NBSP 照空白、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照，奥尔奇基文段后保留基名 CON/aux 计一），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ACQ 强化）——单挂 right bottom mirror 零计，十六重复=15、空好交替十四对双序各 41、十五裸原子双序各 15、十五仅 bogus=29、十四双畸形=21、一好加八轮数值/引号/bogus/bogus=56、十四重复与 hide 双畸形=16、缺尾=15/14、缺 font=15；leader/center/radial 16/42、17/31、17/17；非 Edge.Cuts 零计，gr_text/fp_text/property 十重复各计九。断言消息带 want。无判定改动。
3. **anchor circle×gr_rect SE 旋转**：六十四分之一圈精确 pin（ACO 三十二分之一圈强化，含 argmin 来源）——2.8125°…317.8125° 八旋转四舌/锚顶/对角舌恒 0.5、南舌 argmin 恒元素 1/锚顶舌恒元素 0、SE 角探针恒 3√2−3、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、type 序与点数不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东舌精确。

## 网页席残差（ACO–ACQ Qwen NEEDS_WORK）

真洞修：image data 嵌套列表此前递归逐叶、约五百层 RecursionError 崩溃；现 `_data_bad` 迭代栈遍历、深度超 64 的子树降级计一（披露不静默、不崩溃），封顶内逐叶口径不变，深嵌套 pin（1/10/64/65/500/5000 层、深层三叶降级计一、合法块旁深嵌套计一）。README data 嵌套叶语义对齐深度封顶降级。巽他文空转守卫清：零循环 `_zskipped==0`/`_zran==22`、计数循环 `_ran==50` 精确计数（版本钉 unicodedata 15.0.0）。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 301 / check4 132 / kicad 492，函数合计 1257（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 7130B `410d2b199b91…`（check4 以 production fixture + demo PCB2 为输入的本轮同法口径，与历史报告 6167B 口径不同、改前改后同法一致），无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 029ca71` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACU 提案（step 378，实质面）

model 路径段首索拉什特拉文（Saurashtra）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
