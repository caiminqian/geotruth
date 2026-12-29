# Round TW 报告（queue H step 146，实质面）

基线 `e1a4bd2`，代码提交 `b048dd8`。合成证明先行，三面真洞 + TV 交叉验证窄残留一项，全部修 + pin。

## 1. Gerber %AB 块光圈 × %SR 嵌套实例 modal 作用域

- 模板内 SR 多实例此前整块降级 `unknown_aperture_shape`：flash/draw/region 几何全丢，模板 flash bbox 只剩中心点。现模板体解析专用标志 `_expand_step_repeat_operations` 在 SR 闭块时除端点/几何点/region 外一并按实例平移复制 flash/draw 操作，bounds 含全部实例几何（flash 宽 22、draw 宽 31、region 30×10 合成坐实）；SR 外模板操作不幻影复制；clear、SR 畸形/降级/未展开、未闭合仍降级。主层解析不复制操作，对账口径不变。
- SR 内 Dnn 选择/G02 插补不泄漏到块后模板操作（TR/TT 恢复路径在模板体内同 pin：块后 flash 按块前光圈判、块后直线段按直线入 bounds）。
- 主层 SR 内 `%FS` 改小数位/`%MO` 改单位此前泄漏块后，块后坐标按块内格式解码（10 倍/25.4 倍错位）零披露。现 FS/MO 与极性/光圈/插补同 pop 路径闭块恢复开块时值；块内定义光圈的单位快照不受恢复影响。

## 2. KiCad filled/outline 面积比不一致披露

- 点包含与层一致之外面积比此前零信号：outline 100mm² 只填 1mm²（外框内异网元素零 finding 且无披露）、声明两层只填一层、重复 filled 岛面积和超 outline 均静默。现逐 zone 按声明层算 filled 净面积（外环减洞环）与 outline 面积比，任一声明层比值 <0.5（含该层无 filled）或 >1 时逐 zone 计 `zone_fill_area_mismatch_count`。仅披露不改判定（障碍避让可使合法填充比偏低）；正常内缩填充（0.81）、带洞填充（净比 0.75）、无 filled 的 POUR 意图不计，与 `stale_zone_fill_count` 正交。

## 3. check3 相交（非嵌套）多环奇偶复核

- 部分重叠环包含深度分类不可靠（第二环既非洞亦非岛、按并集铜判），此前零披露。现逐对严格边交叉（边内点相交，均匀网格哈希候选不退化 O(n·m)）计动态键 `intersecting_polygon_ring_inputs` 并接 cli 输出；洞环跨外环边界同计。嵌套洞环、共享边环、并列岛不计；判定口径不变（重叠区同记录只报一条，TU 去重 pin 不变）。

## 4. TV 交叉验证窄残留

- SR 块内嵌套 G36 放弃旧 region、闭块新 region 仍跨界时，跨界过滤集只含开块/闭块两端 id，被放弃旧 region 的派生段（track 4 段/via 5 点）与环集仍幻影展开。现记录所有被放弃 region id 集合，SR 开块快照、闭块时块内新增放弃 id 并入过滤集，块内被放弃 dark region 环集同步标记不展开计未展开；新 region 在块内闭合时照常展开不受牵连（组合 pin）。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 68→69 / check4 107→108 / kicad 25→26，coverage audit rc=0。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 2159B `ec26bbc66d5d…`、check3 369B `18d10b724994…`、check4 5917B `31e82c8f309e…`，无 malformed/unclosed/discarded 键。

## 6. TX 提案（实质面）

Gerber %AB 模板内 %SR × G36/G37 跨界组合（模板 bounds 降级口径复核）+ KiCad zone filled 岛间重叠/自交环面积与判定复核 + check3 相交环并集口径与洞环跨界的 finding 归因复核，各补 pin；交叉验证窄残留追加。
