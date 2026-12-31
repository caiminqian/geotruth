# Round ADH 报告（queue H step 391）

无既有断言删除。

## 三面结论

1. **model 路径段首切罗基文（Cherokee）**：合成探针无静默洞，sound pin——大写字母 Lu U+13A0..U+13F5、小写字母 Ll U+13F8..U+13FD 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族组合记号/数字/标点，未分配 U+13F6..U+13F7/U+13FE..U+13FF 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫精确计数、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ADE 强化）——单挂 right bottom mirror 零计，二十一重复=20、空好交替十九对双序各 56、二十裸原子双序各 20、二十仅 bogus=39、十九双畸形=29、一好加十三轮数值/引号/bogus/bogus=91、十九重复与 hide 双畸形=21、缺尾=20/19、缺 font=20；leader/center/radial 21/57、22/41、22/22；非 Edge.Cuts 零计，gr_text/fp_text/property 十五重复各计十四。无判定改动。
3. **anchor circle×gr_poly SE 旋转**：五百一十二分之一圈精确 pin（ADC 二百五十六分之一圈强化，含 argmin 来源）——0.3515625°…315.3515625° 八旋转四舌/锚顶/锚西舌恒 0.5、角舌恒 sqrt(2)−0.5、南舌 argmin 属多边形/边圆元素、锚顶舌 argmin 恒元素 0、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、十元素 type 序不变；文件解析 footprint 旋转 174.375° 零 unknown、十元素、旋转南/东/锚顶舌精确且 argmin 来源在位。
4. **ADA–ADF 网页席玻尔残差**：ADA/ADF 文件分支弧端帽半径补钉——非锚圆（端帽）radius 恒 1.0 断言各一处，实测通过。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 315 / check4 132 / kicad 522，函数合计 1301（分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 9341d9d` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADI 提案（step 392，实质面）

model 路径段首统一加拿大土著语音节文（Unified Canadian Aboriginal Syllabics）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_rect SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
