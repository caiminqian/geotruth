# Round RU 报告（队列 H step 92）

基线 HEAD 0c9bab7（Round RT 报告）。代码提交 16794d3
（本报告单独提交，no push）。任务：VIA 中心一族整 via
跳过对齐 + check4 PAD/VIA 中心同族与 Gerber 英制坐标/
SR 步距判界口径评估收口。

## 1. 合成量化（改前实测）

- check3 VIA：双过孔合成（A 网 (1000,1000)、B 网原点，
  直径 40）A 中心畸形（junk/1e308）几何同合法零中心，
  造 1 条假 FOREIGN_NET_SHORT，干净输入 0 条；仅
  centerX 畸形搬到 (0,1000)。fixture 单 netted VIA
  中心畸形几何同合法零中心（原点附近无异网铜，未造
  finding，假几何本身已坐实）。
- check4 PAD/VIA：fixture 全 pad 中心畸形（junk/1e308）
  四焊盘两两重合于器件原点 x（计数 8）；VIA 中心畸形
  源过孔搬 (0,0)mm 参与对账（计数 2）。
- SR 步距：英制 I=1e9 原始单位界内，缩放后步距
  2.54e10mm 无界进展开偏移；I=39370078.74 inch 缩放
  ≈1e9mm。
- Gerber 英制坐标：几何本身未缩放（units 仅记录，
  aperture/SR 步距已缩放），坐标判界原始单位 1e9：
  英制 5e7（真值 1.27e9mm）放行且按 5e7mm 进几何。
  只改判界不改几何缩放会形成「拒真值超界、收几何
  误缩放」的半口径；全几何缩放（坐标/IJ/SR 基点/
  aperture 一并）是独立大改，本轮不半改，留 RV。

## 2. 改动

- check3：`_via_center` 改走 `_strict_coordinate` 共用核，
  已计数畸形/超界返回 None，loader 先全部求值再整 via
  跳过（id 随之不读、不计数），计数键
  `malformed_via_center_inputs` 逐坐标不变；None 未设
  仍回退 0.0 不计数，含界 1e9 合法。netName/直径门控
  读序不变。
- check4：新增 `_strict_coordinate` 共用核（与 check3
  同口径）；`_pad_center`/`_via_center` 畸形/超界返回
  None，loader 先全部求值（size/hole/num/layer 计数
  口径逐字不变）再整 pad 定义/整 via 跳过，同 id 既有
  合法 pad 定义不被畸形行覆盖；计数键不变，None 未设
  不变，holeDiameter 门控读序不变。
- check4 SR 步距：缩放后 mm 判界（与钻孔/aperture RT
  口径统一），|步距|>1e9mm 沿用既有畸形降级 None；
  含界合法。
- 既有 pin 语义更新并注明：check3 OJ 中心畸形几何
  （零中心→无 VIA）、RN centerX 超大 int（保留→跳过）；
  check4 OM 全字段畸形（零中心保留→无 pad）、OO 中心
  畸形（回退入模→跳过）、RF/RR `_pad_center` 直调
  （0.0→None）。新增 RU pin：check3 合成假 SHORT 消除/
  None 不变/helper 直调；check4 pad/via 跳过/None 不变/
  SR 英制与公制边界。

## 3. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify，
先 rm -rf /tmp/gtverify）20 脚本全 rc=0：check1 26、
check2 51、check3 60（+1）、check4 56（+1）、kicad 14、
report_html/inject/attribute PASS、coverage audit rc=0。

零案例改前抓基线、改后同法序列化（剥路径字段、
sort_keys）cmp 四文件逐字一致，无 malformed 键：
check1 16B 6e96a492bc9f…、check2 1241B c2e410a8ff8b…、
check3 322B b70c1afcdc8f…、check4 6304B 41adfdebcdf2…。
（序列化口径与 RT 报告不同，数不可跨轮比；同法
改前/改后逐字一致为准。）

## 4. 下轮提案（RV，队列 H step 93）

Gerber 英制全几何缩放评估+窄修：坐标/IJ/SR 基点在
units=inch 时统一 ×25.4 进 mm 几何（aperture/SR 步距
已缩放），坐标判界随之换算后 mm 口径；合成英制
Gerber 证明改前对账偏差量级，pin + 计数对账，
两提交，no push。若评估为大改超一轮，先落坐标/IJ
一片并在报告注明 SR 基点残留。
