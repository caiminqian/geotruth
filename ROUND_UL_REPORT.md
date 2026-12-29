# Round UL 报告（queue H step 161，实质面）

基线 `23544f5`，代码提交 `ab915fe`。合成证明先行，三面复核 + UK 交叉验证 LOW 残留追加。

## 1. Gerber %AB 模板内 %SR 定义作用域与 bounds 缓存失效组合复核

- 真洞一（时序假绿）：模板体子解析的 flash/draw 操作只记编号、展开按终表解析——模板内（含 %SR 内）同号缩小重定义后，先行 flash 按新尺寸判 bounds 宽 21 对真 25.5 偏小假绿；引用父层光圈（D11=9）后模板内 %SR 同号定义遮蔽、先行引用后定义（无父层按后定义猜 1.0）同理，draw 形态同。
- 现逐编号追踪注册计数与定义前使用，展开见被引用编号重定义/先引用后定义（且模板内有定义）即整块降级 `unknown_aperture_shape` 不猜几何。父层光圈未在模板内定义者回退口径不变（UJ），模板内单次定义后引用照常判。
- 真洞二（宏前向分裂）：模板内 %ADD 前向引用宏、其后 %AM 定义（含 %SR 内）此前回退只认定义时父层快照整块降级，与主层 UA flash 回退宏表分裂；主层尺寸判定传空表、无 flash 先行填充 bounds 缓存时同光圈判 unknown。现子解析宏终表随 layer 保存，模板展开与尺寸判定同回退；已有 ADD 快照仍优先、宏重定义不回溯。TN 旧降级期望随口径更新。
- %SR 内顶层重定义被引用光圈/模板本身的 bounds 缓存失效、其后 flash 按新几何判 bbox，口径不变 pin；模板内 %AM 不泄漏父层、%SR 内定义后模板内块外引用照常判。

## 2. KiCad netclass clearance 与 pad clearance 组合冲突披露复核

- 真洞：POUR 内异网焊盘余量重判不看 pad 级 clearance 与 diff_pair_gap——pad 声明 0.5mm、余量 15.7mil 此前 WARN 假绿（无 connect/netclass 时整段不入）；pad+netclass 0.2mm、pad+connect 0.05mm、差分对 gap 0.5mm 同假绿。
- 现余量要求取 connect（仅 PAD）/全局假设与 netclass、pad、diff_pair_gap 之大：余量不足恢复 HARD，pad 小声明余量达标维持 WARN；声明逐项 detail 披露（`pad_clearance`/`diff_pair_gap`/`netclass_clearance`/`connect_pads_clearance`），message 标占优声明。
- 间距对 netclass 与 pad 声明并存此前 detail 只剩 threshold，现两声明值逐项披露（占优方互换同理），阈值取大口径不变。

## 3. check3 环形圆与弧采样元素凹舌 margin 取样边界复核

- 合成探针全口径正确，pin 锁定：弧采样凹舌（舌尖入钻孔，步长 5/15/45°、旋转 0–90°）恒负半环宽；恰半扇形弧采样外边元素侧恒负半环宽、POUR 侧 margin 恒 None；弧采样洞环 r=19 POUR margin 恒 1、元素侧整环包住；弧采样段链舌形穿环带判负、孔内弧段间隙按内边计，粗细采样同判。
- 粗采样外框 n-gon 弦切环带 margin 偏负为源几何本身（弦在真弧内），保守方向，不修。

## 4. UK 交叉验证 LOW 残留

- 测试临时文件清理：test_kicad 各 write/check 辅助 delete=False 建临时 .kicad_pcb 从不删除，现统一登记路径、atexit 清理，pin 锁定登记与删除。
- netclass 占优无 connect 时 detail 披露全局假设值：余量重判 detail 新增 `global_pour_clearance`（无 connect 时被取代的全局假设），netclass/pad/diff 占优同披露。
- 72 点取样短路优化：环带取样抽 `_annulus_sample_inside` 共用，计数已过半或剩余全内亦不过半时提前结束，过半决策与全量一致 pin。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0：check1 36、check2 60、check3 84（+1）、check4 123（+1）、kicad 41（+1），含 coverage audit。
- 零案例改前抓基线、改后同法 cli 四项 sort_keys JSON 序列化 cmp 逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 7526B `5462fb5fe220`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive ab915fe` 解包等长路径复跑全套 20 脚本全 rc=0。

## 6. UM 提案（实质面）

1. Gerber %SR 内新定义光圈/模板块外持久作用域与时序降级边界复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority WARN 降级与 pad/netclass clearance 组合仲裁复核。
3. check3 环形圆与椭圆采样元素凹舌 margin 取样边界复核。
