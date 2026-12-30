# Round ADA 报告（queue H step 384）

无既有断言删除。

## 三面结论

1. **model 路径段首泰阮文（Tai Tham）**：合成探针无静默洞，sound pin——字母 Lo U+1A20..U+1A54、修饰字母 Lm U+1AA7、数字 Nd U+1A80..U+1A89/U+1A90..U+1A99、标点 Po U+1AA0..U+1AA6/U+1AA8..U+1AAD 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/修饰字母与两套数字零九及首末标点段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mc/Mn 段首照孤儿账、未分配 U+1A5F 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ACX 强化）——二十重复=19、空好交替十八对双序各 53、十九裸原子双序各 19、十八仅 face=125、一好加十二轮数值/引号/bogus=324、十八重复与 justify/hide 双畸形=23、缺尾=19、缺 hide/justify 各 18；leader/center/radial 20/54、21/120、21/127；非 Edge.Cuts 零计，gr_text/fp_text/property 十三重复各计十二。无判定改动。
3. **anchor circle×gr_arc SE 旋转**：一百二十八分之一圈精确 pin（ACV 六十四分之一圈强化，含 argmin 来源）——1.40625°…316.40625° 八旋转端帽/bbox 旋转矩阵像、帽舌/对角舌恒 0.5 且帽舌 argmin 属帽/扇元素、锚舌 argmin 恒元素 0、中心/扇区恒 −2、fill none 十九元素中心舌精确式、宽描边/零宽读数旋转不变、二十元素 type 序不变；文件解析 footprint 旋转 174.375° 零 unknown、二十元素、旋转帽舌精确。

## 网页席残差（ACV–ACZ DeepSeek NEEDS_WORK）

- kicad.py ACW 口径注释块重复实锤：Segment-leading Rejang caliber 块逐字出现两次，已删一份（全文件 caliber 块标题复核无其他重复）。
- 探针表重复行去重：ACY 零循环 33→27 行、计数循环 65→58 行（守卫 `_ran == 65` 同步收紧为 `== 58`）；ACZ 零循环 33→25 行、计数循环 67→58 行（守卫 `_ran >= 63` 同步为 `>= 56`，58 行含未分配两例可跳过）；ACV/ACW/ACX/ADA 探针表 AST 复核无重复行。去重只删逐字重复行，覆盖面不变。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 308 / check4 132 / kicad 508，函数合计 1280（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后（含残差后复核）同法 CLI demo fixture 紧凑排序序列化逐字一致（sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 2377dab` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADB 提案（step 385，实质面）

model 路径段首傣越文（Tai Viet）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
