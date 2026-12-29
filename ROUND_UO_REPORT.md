# Round UO 报告（queue H step 164，实质面）

基线 `f9f4f09`，代码提交 `6ea1c95`。合成证明先行，三面复核 + UN 交叉验证 LOW 残留追加。

## 1. Gerber 前向宏 draw/region 几何与 %SR 实例展开时序组合复核

- 模板内组合全口径正确 pin 锁定：draw/region 前向引用后首定义 2、重定义 8，SR 内/外皆按首定义快照判（draw 宽 12/32，region 轮廓与光圈无关宽 10/30）；draw 先于 %ADD 定义时序歧义整块降级 unknown，region 先于定义轮廓照常判。主层 region SR 环集平移复制与前向宏选择时序无关；嵌套 SR 畸形计数不展开。
- 真洞在 SR 展开上限：region 整环只计 1 个对象，2 万点环 x 256 实例展开 512 万环点绕过 8192 上限（实测 3.27s、5,120,256 环点）。现 region 按环点数计入展开上限，超限整块降级披露（`step_repeat_expansion_downgraded_blocks`）、基础 region 保留实例不展开；小环同实例数照常展开。

## 2. KiCad zone priority 降级与 keepout/fill 声明组合仲裁复核

- 语义探针全正确 pin 锁定：keepout 区不产铜、异网 POUR 落入 copperpour 限制区 HARD（priority 不同不裁决 keepout）；fill no 不产铜无 finding、残留 filled 计 stale；filled 高优先级对低外框 WARN、低 filled 对高外框 HARD。
- 真洞在披露：priority detail 漏 min_thickness 声明，KEEPOUT detail 无两区 priority/fill 声明，HARD 易误读为裁决漏判。现 priority 降级逐侧披露 `min_thickness_mm_a/b`（未声明不虚构键），KEEPOUT detail 披露 `zone_priority_a`/`keepout_zone_priority`/`keepout_zone_fill`，priority 不同时文案明示不裁决 keepout 限制；判定不变。

## 3. check3 环形圆与椭圆洞环元素舌形 gap 近半取样边界复核

- 探针全口径正确 pin 锁定：椭圆洞环/椭圆盘舌形旋转 0-165° 元素 gap 恒负半环宽、无旋转跳变（与 POUR margin 同取样口径、UN 近半加密）；恰半半平面元素同负半环宽；同心洞环整环落洞内正间隙、洞边压环带负半环宽、舌尖切外边约 0。

## 4. UN 交叉验证 LOW 残留

- pending 登记排除宏已定义不可判形态：登记条件显式确认 shape 宏未定义，曝光关/未知图元宏 flash 不登记死条目，后续重定义不回填，unknown 降级与中心点 bbox 口径 pin 锁定。
- zone 映射复用结构化引用：connect 余量重判与 priority 声明披露共用单一序号索引 `_zone_from_primitive` 解析 primitive_id，不再各建映射。
- 测试临时文件单文件清理：UM/UN/UO 用例 check 辅助解析后 `_cleanup_temp_file` 只删本文件并摘登记，断言不入登记表。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0：check1 36、check2 60、check3 86→87、check4 125→126、kicad 43→44，含 coverage audit。
- 零案例改前抓基线、改后同法 cli 四项 sort_keys JSON 序列化 cmp 逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 6ea1c95` 解包等长路径复跑全套 20 脚本全 rc=0。

## 6. UP 提案（实质面）

1. Gerber %SR 展开上限与 draw/flash/region 混合对象计数边界复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 hatch/island_removal 声明组合仲裁复核。
3. check3 环形圆与椭圆外框元素舌形 gap 取样边界复核。
