# 原创英语3D动画项目 — 接手入口（2026-12-13）

本节为最新交接状态，优先于下方历史记录。接手账号应使用自己当前有效且有仓库写权限的 GitHub 授权；原研发账户 trade3403。不要复制旧连接 ID、凭据或登录会话。公开研发仓库 trade3403/3dvideo（旧仓库仅历史查询），唯一研发分支 experiment/3d-cpu-render；不得修改 main、trade3403/english 或其他项目。

## 第二阶段 / 第三十四轮：外侧手指自然放松候选（2026-12-14）
- 第三十三轮 Run 49170205276，preflight、4分片、assemble全部 success；artifact 16700356667 / 709483 bytes / SHA256 ae800de8b550fd681d10da8b3ad1b37c1118d95efcb52a051520b98c0918ce82。已实际下载、核验ZIP及MP4 SHA256 4c82fd74a822958fa6980b0ad3a29d15931ecac0ddfa17c5089e4b2843ad60f0、FFprobe H264/AAC 960×540/24fps/185帧/7.708333秒、音轨7.708秒，完整音视频解码通过；报告369采样无重载差异、9组跨人0、185实际相机逐帧一致、五段切换1/19/79/109/162；分片累计1469.9344秒、跨度442.9654秒，无同轮串行对照。实际查看2fps抽帧拼图，单人近景未见肩部残影，多镜头减少单调感，手指及站姿仍僵硬、皮肤与头发偏CG；未听审、逐帧视觉或音素级同步验收。
- 新增 scripts/mpfb_hand_relax.py 及 workflow，固定clean场景及第三十三轮ZIP哈希，先审计MPFB实际指骨命名与父子链，限Alex右/Emma左外侧手、2–5指非拇指，使用原始静态指骨段间弯曲方向求局部轴，复制action仅给近端/中段指骨逐整数帧增加4/6度放松候选；若命名、层级、静态弯曲不足直接失败，保留审计，不猜轴。369采样复现原身体/口腔报告，候选再369采样要求9组跨人0、逐点口腔接触不变、非目标指骨权重区域/口腔/表情漂移<1e-5、有效手指位移.0005–.04场景单位。对求值网格三顶点同一主导指骨权重的三角面分组，5指10组BVH交叉累计及峰不增，记录衣发接触，113近景另一人三角AABB再验证。输出1/93/170/185帧前后8图及hand-candidate.blend。骨命名与自然弯曲幅度属实验假设，未本地运行Blender；指间子集排除指蹼/掌部，非完整自碰撞检测或解剖学IK，未修改拇指、内侧手、其他动作、镜头或时长。复用缓存，单次push，待CI和视觉选型。
 
## 第二阶段 / 第三十三轮：完整多镜头有声预览（2026-12-14）
- 第三十二轮 Run 49167459691/job 151250223559 success，Blender/MPFB缓存双命中。artifact 16697709351 / 52790324 bytes / SHA256 8fdce4c24140538b79ea9cf646c506608a18bb8ba3c408cf7753763fa58880b6；实际下载核验ZIP、报告diagnostic_pass true，clean-coverage.blend SHA256 f6134ba4c77e4646c0202377428f549b75b4d97dcf0bc12441c428583cf3a6cf；查看35/65/130/150帧全部8张前后对照，原肩边干扰在4张新版图中消失。两人首个95% scale候选通过（Alex .85441686、Emma .98929836），22%胸部范围，原最大潜在三角面AABB交叉200/1116、60/53帧均有，后113近景帧全部0；185相机/头构图及重载检查、7帧网格/表达式精确匹配。Emma新版头顶留白较大，人物仍偏CG、视线较正面；不是完整艺术验收或像素分割。
- 新增 scripts/mpfb_multicam_preflight.py、mpfb_multicam_shard.py、mpfb_multicam_verify.py 及 .github/workflows/mpfb-multicam-preview.yml。固定clean ZIP及blend哈希，另固定第二十九轮报告ZIP，重载场景复用369采样身体/口腔接触严格逐点复现门禁，检查185相机选择和近景变换与clean报告一致；沿用五段镜头1/19/79/109/162帧切换、113近景帧零潜在侵入报告。通过后4分片按原960×540/24fps/Cycles CPU16 samples渲染185帧，每帧记录实际相机和view，复用原音频、字幕、FFmpeg合成与全解码；合成后逐帧对照preflight实际相机记录并验证5段切换边界，输出MP4/SRT/相机报告/表达式与门禁报告。此次选择全部重渲染以避免混用不同轮次渲染配置，未修改旧工作流/人物/材质/动作或时长，沿用缓存和历史只读音频。相机元数据不等于逐像素遮挡验证，尚未听审、视觉或音素级验收。待实际CI，单次push。
 
## 第二阶段 / 第三十二轮：单人镜头边缘干扰消除（2026-12-14）
- 第三十一轮 Run 49164559476/job 151240945324 全部 success，缓存双命中。artifact 16697685962 / 51517022 bytes / SHA256 62d52161a969335c527d97f37a71b406cf3b9c5537387e358acc932b2e5c9441；实际下载ZIP、核验、报告diagnostic_pass true，coverage-candidate.blend SHA256 4312665c3575427ae74cc4c787a58374e99c3f144bce90e37b7e77609cb4134f。185帧相机/焦点头部投影检查及重载185次均通过，7帧16角色网格及表达式完全一致；原双人相机scale 1.6622647，Alex .8993861、Emma 1.0413666。实际查看全部6张关键图：Alex近景右侧有Emma肩边，Emma近景左侧有Alex肩和手臂；头部点比例Alex另一头0、Emma .00040855，说明只检测头部不能排除衣物边缘。未全视频/音频验收。
- 新增 scripts/mpfb_clean_coverage.py 及 workflow，固定上轮ZIP和blend哈希。只调整两个近景正交相机的画框中心及scale，保持双人镜头、五段时间轴、所有角色可见性、模型、材质、动作；对113近景整数帧的另一人物所有可见前缀网格原生三角面计算投影AABB，保守排除画框可能交叉。优先保留较宽胸部构图，在有限胸部高度和缩放候选中求可行水平中心，要求焦点头部约5%安全边距及零另一人投影三角面AABB交叉；无可行解则保留诊断并失败，不隐藏人物或放宽门禁。185帧相机/头部检测、113帧独立重新求值验证零侵入、7帧角色网格及表情哈希不变、重载185次相机及近景变换复核。输出35/65/130/150帧前后共8图与clean-coverage.blend。构图参数为实验选择，AABB是保守几何检测，非像素分割/运动模糊验证；尚未本地运行Blender，不承诺实际选型或自然度。待CI通过并审片，再做完整多镜头视频；不重复完整渲染。仅一次push复用缓存。
 
## 第二阶段 / 第三十一轮：对白镜头覆盖及构图门禁（2026-12-14）
- 第三十轮 Run 49161633911，preflight、4分片和assemble均 success；artifact 16696054515 / 406623 bytes / SHA256 0ea1874c4157ab18355d01f9e5b14fbb1f78533afeaae201fb99a01ecf7f9fe0。实际下载ZIP及核验MP4 SHA256 e06b5b629f52fd5cedb68679d8bfefd48b34b9375c69a6afbe313e0c941e6faf；FFprobe H264/AAC 960×540/24fps/185帧/7.708333秒、音轨7.708秒，全解码通过。实际查看2fps抽帧拼图，原灯光/材质/前臂/头部动作已整合，仍正面双人固定镜头、手指略僵硬、皮肤发型CG感明显；未听审或逐帧视觉验收。369重载采样无差异，9组跨人0，自身56273/98916/70390/123813，口腔Alex[0,80338,0]/Emma[1525,75391,0]，峰不变。分片累计1659.8205秒、跨度518.0097秒；不同轮场景和Runner不可直接推导加速比。
- 新增 scripts/mpfb_camera_coverage.py 及 workflow，固定整合场景和已生成预览ZIP哈希；从SRT解析Alex 13–78、Emma 103–161帧，规划1–18双人、19–78 Alex近景、79–108双人、109–161 Emma近景、162–185双人。保留原正交相机和人物/灯光/材质/动作，用整个近景窗口的头与胸部求值范围建立两个固定相机，轻微留视线空间；以Blender camera marker自动切换，185帧检查焦点头部投影安全范围及实际相机，报告另一人头顶点在画框内比例（非遮挡检测）；7帧16可见网格坐标哈希及表达式严格不变，保存后重载再验证185次相机切换。输出6张关键图和coverage-candidate.blend。镜头设计与构图阈值是候选，未验证实际镜头自然度、音画、手指或互视，不保证近景中无另一人边缘；本轮不重新渲染完整视频，不扩大时长。复用原缓存，单次push，待CI。
 
## 第二阶段 / 第三十轮：整合灯光材质及交流动作完整有声样片（2026-12-14）
- 第二十九轮复修 Run 49158692094/job 151222209183 全部 success，缓存双命中。首个Alex 87.5%/Emma 100%候选通过所有门禁，实际最大头转7.000012°/8.000738°，369采样9组跨人0，表情/手臂漂移0，口腔跟随5.192302e-7；Alex口腔累计[0,80338,0]不变，Emma[1527,75391,0]→[1525,75391,0]，峰均不变，两人增加采样均0。自身衣发总56273/98916/70390/123813，较姿态基线增加4/30/869/2，不宣称无自穿模。artifact 16694948397 / 52099531 bytes / SHA256 2dc13c5077e2566edf35fbe137cf8f5bcbd2748ce771677c2b026fac6b1d5862，实际下载校验ZIP，报告369采样通过，blend SHA256 96815355fbda2b0af9ffe635bcabf21226976bdabda1ae04c15dee6a7cdd4850，查看全部6张关键帧：头部轻微相向，仍较正面且站姿僵硬、皮肤偏CG；暂选候选为整合审片基线，非最终验收。
- 新增 scripts/mpfb_integrated_preflight.py 与 .github/workflows/mpfb-integrated-preview.yml。固定上轮ZIP及blend哈希，重载保存场景后逐369采样严格复现13组身体衣发及两人各3类口腔交叉计数，拓扑一致、9组跨人0，任何计数不一致保留诊断并阻止渲染；不改变网格材质动作。通过后复用第二十五轮四分片渲染及原音频/时间轴SHA核验、185帧/24fps/960×540/Cycles CPU16 samples、H264/AAC/SRT、嘴型说话者峰/帧数/音视频时长/全解码检查；上传新MP4及重载门禁报告。仅同一7.708秒夹具，不扩展时长；保持旧工作流不变，沿用历史只读音频输入。下一轮需实际审片及听审，未验证自然度或音素级同步，不声称连续碰撞安全。复用缓存，单次push，待CI。
 
## 第二阶段 / 第二十九轮修复：有界头部朝向幅度搜索（2026-12-14）
- Run 49155975616/job 151213480435 completed/failure。语法、缓存双命中及固定ZIP通过；实际posture-candidate.blend SHA256 3c99a477f790b5575dfc0c5359ed4a6a931e91ce94cf239f54c58f3a30b7291c。369采样9组跨人0，表情/手臂漂移0，口腔刚性跟随误差4.92442e-7；头转Alex 7.999857°、Emma 8.000738°。Alex三类口腔累计[0,80338,0]→[0,80344,0]，峰[0,389,0]不变，2采样增加，触发原累计不增加断言；Emma累计[1527,75391,0]→[1525,75391,0]且峰不变。自身衣发累计56269/98886/69521/123811→56271/98915/70390/123813，未作穿透深度验收。失败报告artifact 16693726843 / 8137 bytes / SHA256 16ffc4540f124e62b035f0786c6c30a43b1cfa5833797bc82ba3bb6671c8c920；无新渲染或候选blend。交叉数量变化可能涉及浮点/BVH边界，但原因未证实，不放宽门禁。
- 修复 scripts/mpfb_interaction.py：Emma保持原2–8度朝向，Alex按87.5%、75%、62.5%、50%、37.5%、25%下降测试。每轮从原始action副本及原始头四元数重新生成，不累积动作；全部369采样重新执行跨人零交叉、表达式/口腔跟随/手臂矩阵误差<1e-5、两人头部有效旋转1–8.1度、两人口腔3类累计及峰均不增的原门禁。保留每轮指标，清理未通过的action副本；选择首个全门禁通过的幅度，若全失败则CI失败，不降阈值或取消动作。通过才渲染6帧及保存候选；未修改原模型、材质、工作流。幅度搜索是实验策略，尚无成功候选，未本地执行Blender。复用原缓存及输入，单次push。
 
## 第二阶段 / 第二十九轮：听者朝向及口腔跟随回归（2026-12-14）
- 第二十八轮修复 Run 49153003593/job 151203971918 success，缓存双命中；artifact 16692671755 / 52091848 bytes / SHA256 6949cbeebd3aa40354954ee5a8166996e6f0c37aa800375dca2ce5a85dfd0811。实际下载ZIP核验、报告diagnostic_pass true/369采样并查看1/35/65/130/170/185帧拼图；前臂姿态略变化，仍面向镜头、交流感不足、皮肤/发型偏CG。实际骨路径Alex upperarm01.R→upperarm02.R→lowerarm01.R，Emma对应.L；369采样9组跨人0，自身四组总56269/98886/69521/123811不变，脸/头矩阵/口腔/表情漂移0，身体最大变化Alex .0542956769、Emma .0479007947。暂选姿态候选，未完整视频/听审验收。
- 新增 scripts/mpfb_interaction.py 和 workflow，固定上轮ZIP哈希，原姿态逐369采样复现13组接触；以镜头水平朝向及两头骨位置确定相向yaw符号，在原头骨四元数上增加2度静态、听者窗口最多8度平滑朝向，保留原点头、转头、手臂及表达式；不是眼球追踪或真实互视。复制action，仅逐帧写head旋转，重新369采样要求9组跨人交叉0、牙舌相对头矩阵刚性跟随/表达式/手臂矩阵漂移<1e-5、有效头部旋转1–8.1度、口腔3类BVH累计及峰不增加；自身衣发变化和逐采样口腔增加单独报告。输出6张同帧关键图及interaction-candidate.blend。幅度和对话窗口属实验选择，严格回归可能失败，不提前承诺自然度、连续碰撞或视觉通过。复用缓存，未修改皮肤/衣发、脊柱、腿、手指，不渲染完整视频。待CI。
 
## 第二阶段 / 第二十八轮修复：MPFB 分段上臂骨骼层级（2026-12-14）
- Run 49150277156/job 151195378398 completed/failure；语法、Blender/MPFB缓存及两ZIP校验通过，实际 material-candidate.blend SHA256 85ae971c53c92f061398c37999dfe3a5a5ee70c948bc39d84deca9b3f3e50ae2。第85行骨选择断言失败：Alex upperarm01.R 直接子骨只有 upperarm02.R，前臂候选为空；Emma及369采样尚未执行，无新动作或渲染。失败报告 artifact 16691332988 / 296 bytes / SHA256 dff6733bcf951d85e0cb111eded00b70a612c8e12bf642334f1b8f667e1c0bb8。
- 修复 scripts/mpfb_posture.py：只沿同侧upperarm分段子链查找首个lowerarm/forearm骨，遇前臂即停止，不遍历腕手或其他分支；严格要求唯一候选、变形骨且无约束，保存完整遍历路径和候选审计并打印选中路径。保留原4–7度动作、369采样基准及回归、9组跨人零交叉和口腔/表情保护标准，不修改模型、骨架、原材质或工作流。尚未确认后续骨骼命名或新动作效果，待CI。复用原缓存及输入，仅一次push。
 
## 第二阶段 / 第二十八轮：外侧前臂自然姿态候选（2026-12-14）
- 第二十七轮 Run 49147471141/job 151186391055 success，缓存双命中；artifact 16690720023 / 50452677 bytes / SHA256 c2bc4fdf22872f01923fa8330b7b2418702288333d09a22fe12ab6600436c79a。实际下载ZIP、核验哈希并查看全部6张双人/近景对照，4个材质复制成功，皮肤色乘.88/specular .5→.4，头发specular .5→.375，粗糙度原.7因此未变，实际原材质Normal未连接、Subsurface为0；没有新增法线或SSS。13/60/140帧网格/表情漂移0。视觉变化轻微，仍有偏白平滑皮肤、头发硬边/块状轮廓及僵硬站姿。暂选新版材质为研发基线，非最终视觉验收。
- 新增 scripts/mpfb_posture.py 及 workflow：固定material及第二十五轮半帧报告ZIP哈希，先逐点复现369采样13组接触；以相机横轴和人物位置选择外侧上臂，审计唯一lowerarm/forearm直接子骨及无约束，按前臂方向叉乘相机向前方向得到局部轴，复制action并逐整数帧仅写两外侧前臂四元数，4度静态前屈+3度对话窗sin²强调，四元数符号连续。再次369采样要求9组跨人交叉为0、脸部/头矩阵/口腔/表情漂移<1e-5、实际身体位移>.001且<.10场景单位；自身衣发接触变化单独报告，不宣称无自穿模。输出1/35/65/130/170/185帧及posture-candidate.blend。骨命名/轴向与姿态为待验证假设，若不支持则保留审计并失败，不强改骨架。仅外侧前臂试验，未动脊柱/腿/手指或扩大视频；非IK、自然度或连续碰撞验收。待CI和关键帧审片，复用缓存。
 
## 第二阶段 / 第二十七轮：官方皮肤与头发材质有界优化（2026-12-14）
- 第二十六轮 Run 49144599833/job 151177190114 全部 success，缓存双命中；artifact 16688967132 / 51919311 bytes / SHA256 ffec754737d856a97151da42ff1e222093d9450f78a33f82a2158cde1b3946af。实际下载、校验ZIP、解包查看全部6张13/60/140帧对照图；右侧studio深灰蓝背景分离轮廓，光照层次略改善，脸偏白且皮肤平滑，头发顶部高光偏硬，双人仍僵硬。选择studio为临时研发基线，非最终视觉验收。三帧网格/表情/相机漂移均0，原版平均22.7812秒、新版22.6463秒，仅三帧单机样本，不声称性能提升；全图平均亮度约.429→.341，不等于皮肤亮度或真实感评分。
- 新增 scripts/mpfb_material_lookdev.py 和 .github/workflows/mpfb-material-lookdev.yml：固定studio ZIP哈希，先审计两人身体及两发型实际材质slot、使用多边形数、可达Principled节点；皮肤优先skin命名或唯一使用材质，歧义/不支持的嵌套shader直接失败并保留审计。复制材质并仅用目标对象slot覆盖，保持原贴图、Alpha、Normal、Subsurface输入及非目标材质不变。皮肤中性色乘.88、粗糙度下限.48、specular乘.8；头发粗糙度下限.55、specular乘.75；有链接时在原节点后接Math/MixRGB，不覆盖原贴图。固定原灯光，双人140帧及两人13帧近景各做前后对照共6张，三帧网格和表情漂移<1e-5，恢复原镜头后保存material-candidate.blend。参数为未验证的视觉候选，不新造毛孔、发丝，不保证真实感/动画/碰撞验收；待CI及实际图像选型。仅一次push、原缓存，不重新整段渲染。
 
## 第二阶段 / 第二十六轮：固定镜头的棚拍光照及背景对照（2026-12-14）
- 第二十五轮 Run 49141714490：preflight、四分片、assemble全部 success。artifact 16687313893 / 310966 bytes / SHA256 deaf01146b8b02539de6ebd334be61d50e99ab8b00590efef554cfb29a32ca16；已实际下载、核验ZIP及MP4 SHA256 52fcf62ff79f011bfab24a33ab614e7eb2c409987f055ac5d45127aab926ae4c、FFprobe及全音视频解码；H264/AAC 960×540/24fps/185帧/7.708333s，音轨7.708s。实际查看2fps抽帧拼图，双人可见，口型变化和轻微头/臂运动可见，仍僵硬、皮肤偏平、灰色背景单调、灯光缺乏层次；未听审音频、未逐帧视觉或音素同步验收。半帧369采样9组跨人BVH均0；整数自身四组28218/49577/34855/62068，半帧28051/49309/34666/61743。Alex/Emma说话jaw峰.499/.5524，非说话.03。分片累计1258.8323秒，渲染跨度410.4726秒，无同轮串行对照；不报实测加速比。
- 新增 scripts/mpfb_studio_lookdev.py 和 workflow，固定修正场景及已验收数值预览ZIP，使用Blender原生Cycles area lights、Light Path world shader，按实际角色高度和镜头坐标建立三点棚拍光及深灰蓝相机背景，保留中性环境光；不改人物材质、骨骼、形态键、动作或镜头。13/60/140帧同1280×720/24 samples/固定seed baseline与studio各3张；记录全图亮度分位数及实际耗时，并要求原可见角色网格、表情及相机矩阵漂移<1e-5。仅保存一个studio候选blend，灯光参数为待审片实验选择，尚未验证画质提升、皮肤/头发真实感或生产验收；通过后视觉选型再调人物材质及姿态，不重复整段渲染，不提前扩展30秒。复用缓存，待CI结果。
 
## 第二阶段 / 第二十五轮：半帧接触门禁及修正后完整有声预览（2026-12-14）
- 第二十四轮 Run 49138863308/job 151158863763 全部 success；缓存双命中；artifact 16686986309 / 49365251 bytes / SHA256 15855433f86d244bfd59c5d6c3b80a67ef131060455d997d9b9ea6149fa21442。实际日志首个87.5%幅度候选即通过，9°→7.875°，185整数帧9组跨人三角面配对全部0（身体1260→0，Alex衣-Emma身体40→0）；Alex自身衣49576→49577，其他三组不变。脸部/表情/口腔/头矩阵/Emma及窗口外几何漂移全0，Alex身体变化.0113913038825。实际生成24/25/65帧和arm-clearance.blend，未独立下载视觉验收，不声称子帧或真实无穿模。
- 第二十五轮选择先完成当前7.708秒整体动作审片夹具，而非继续叠加关节动作。新增 scripts/mpfb_motion_preflight.py 及 .github/workflows/mpfb-motion-preview.yml：固定上轮ZIP哈希，先验证185整数帧逐帧复现13组接触，另检测184半帧，要求9组跨人累计为0且拓扑不变，失败保留报告并阻止昂贵渲染。门禁通过才复用原mpfb_preview_shard.py和mpfb_preview_assemble.py，四分片185帧/24fps/960x540/Cycles CPU16 samples，复用缓存，沿用历史只读音频及时间轴哈希，合成H264/AAC、独立SRT、完整帧覆盖/说话者jaw/时长/FFmpeg解码检查。输出MP4及半帧报告；旧工作流与旧仓库不修改。没有同配置串行对照，不报实测加速比；半帧抽样非连续碰撞检测，不能证明包含、自体碰撞或音素级同步。尚未执行实际CI或视觉听审。通过后实际审片再选动作/外观重点；暂不扩大30秒。此次仅触发一个新工作流，不重复渲染旧版本。
 
## 第二阶段 / 第二十四轮：有界手臂幅度修正与跨人接触回归（2026-12-14）
- 第二十三轮 Run 49136110506/job 151150127685 全部 success；缓存双命中；artifact 16685422071 / 4468532 bytes / SHA256 53e17fd9e1f7b0cae0d2128bffdb686705024473458b03d185a6f012eab549b0。实际读取日志，四组衣发总量全部复现；动作前→后 Alex发28218→28218、衣49590→49576，Emma发34997→34855、衣63636→62068。跨人身体0→1260三角面配对/716多边形配对/9帧，Alex衣-Emma身体0→40/24/3帧，其余7组0。峰新增分别f25/f24；最近身体顶点距离f24 .0003661378869 scene units。关键帧23/24/25/130已生成，未独立下载或视觉复核本轮产物。CI成功不表示无碰撞。
- 新增 scripts/mpfb_arm_clearance.py 与 workflow，固定head-gesture和matched报告ZIP及blend哈希，逐帧复现13组既有接触，确认跨人接触仅在Alex首个动作窗口(7,43)内才继续。基于已读原upperarm01.L局部Z轴9度sin²首脉冲，按87.5%→0%八级寻找最高采样无9组跨人BVH交叉且保护脸部漂移<1e-5的幅度；仅修改8–42帧该骨四元数键，复制原action，保留第二脉冲和Emma动作。选中后重新求值185帧，严格要求9组累计为零、头骨矩阵/面部/口腔附件/原表情/Emma几何/窗口外几何误差<1e-5，并有实际身体改变>.001；衣发自身接触变化逐帧报告，不作为无穿模验收。生成24/25/65帧及arm-clearance.blend。幅度方案为工程假设，可能无合格值或为零（删除首脉冲），不是自然度或子帧/穿透深度验收；未运行本地Blender，待实际CI。仅一次push复用缓存，不修改源模型或位置。
 
## 第二阶段 / 第二十三轮：匹配帧动作接触对照及双人距离（2026-12-13）
- 第二十二轮复修 Run 49133095127/job 151140555519 全部 success，缓存双命中；artifact 16684202308 / 5539854 bytes / SHA256 3ea59a5f1e6722c9c10dd690e75033a0b5ff7c4d5b1aae41d5f94c497e399119。实际下载ZIP、核验SHA256、解包并查看1/3/10/23/185帧拼图。人物可见，抽查无大面积衣物破裂，但皮肤发型质感和站姿仍僵硬，23帧内侧手部靠近，需双人接触检查；未全帧审片或听音。实际日志 Alex发/衣累计28218/49576、峰160(f23)/270(f3)、持续多边形48/73，Emma发/衣累计34855/62068、峰195(f10)/344(f3)、持续41/76。四资产185帧均有接触；服装三角化变化58/67帧，头发0；严格网格拓扑验证通过。交叉不等于穿透深度。
- 新增 scripts/mpfb_matched_contact.py 与 .github/workflows/mpfb-matched-contact.yml：固定动作前oral-integrated及动作后head-gesture和上轮报告ZIP哈希；逐帧对照185帧表达式、六个网格拓扑与首帧几何误差<1e-5。4组人物自身衣发-身体及9组跨人物身体/衣发BVH接触，按稳定多边形配对统计新增/消失及世界坐标区域，记录双人体最近顶点距离（KDTree，非真实表面间隙/有符号穿透）；报告上轮接触总量复现差异，抽查第23帧、最小顶点距及最大新增/跨人接触帧，最多4张CPU关键帧。仅检测，不强行改服装、角色位置或动作；若新增接触或手部交叉再选择有界局部修复，否则推进身体动作及外观。尚未验证实际CI，不声称无穿模、自然动作或成片验收。保留原有缓存，不重复渲染完整视频。

## 第二阶段 / 第二十二轮复修：求值对象变量覆盖（2026-12-13）
- Run 49130246953/job 151131401043 completed/failure；语法、缓存双命中、固定场景哈希核验均成功。实际 Blender 在 geom(o,True) 的 finally 抛出 AttributeError: 'numpy.ndarray' object has no attribute 'to_mesh_clear'。上轮新增网格边数组覆盖了求值对象 e；首次资产基准提取失败，尚未验证原三角化假设。失败占位报告 artifact 16682607877 / 222 bytes / SHA256 f6acc5702790a97a70f0c80d99b8ef493dadec6ff1f8bcba84dc8c6ac20e3660，不是有效动态检测报告。
- 仅修复 geom：分别命名 evaluated、mesh、mesh_edges；finally 始终对原求值对象释放临时网格，并断言边数组为非空 Nx2。保留原185帧、拓扑、BVH、边长与渲染检查，未修改模型、权重或动作。复用同一工作流和缓存；推送后查询CI，未视觉验收，不提前进入下一轮。

## 第二阶段 / 第二十二轮修复：区分网格拓扑与逐帧三角化（2026-12-13）
- Run 49129699194/job 151129647593 completed/failure；Python编译、Blender及MPFB缓存双命中、固定ZIP核验成功，实际 head-gesture.blend SHA256 2794e1f4c707e93bea8e4e5d1d8982397ef0e0db3b986bd582f34b490f36fa39。脚本第46行 `np.array_equal(t,rt) and p.shape==ref.shape` 断言失败，未输出报告或图片；具体对象、帧及是否真实拓扑变化尚未知。
- 修复 scripts/mpfb_garment_hair_review.py：严格验证求值顶点数量、多边形有序顶点连接、实际网格边；允许逐帧原生三角化改变并单独计数，BVH使用当帧三角面，持续接触改用稳定多边形ID及(多边形,三角顶点集合)身份；边长比改用实际网格边而非三角化对角线。若真实拓扑不一致仍失败，写出对象/帧/差异，分角色保存报告。三角化变化是待CI验证的假设，非已证实根因；接触数量可能受三角化影响，未改源模型、权重或动作。复用原工作流和缓存，仅一次修复push；未独立视觉验收。待CI结果，不提前进入下一轮。
- 原创内容保留所有权利，仅供版权所有者自行研发和训练，不对外授权。

## 第二阶段 / 第二十二轮：动态服装与头发接触诊断（2026-12-13）
- Run 49127591532 completed/success，artifact 16682500232 / 49905820 bytes / SHA256 e23beb6350b715df3f6c458a7d4235cbef0351cc984d30c8b2f932de041940dd。实际日志 Alex 33岛骨架迁移误差5.8843405e-6，牙齿/舌头跟随误差5.92655e-6/3.69837e-7，Emma 4.77898e-7/4.77858e-7；两角色表情漂移0。Alex三类累计[0,40249,0]→[0,40239,0]，峰[0,369,0]不变，2帧局部增加；Emma[766,37777,0]→[766,37776,0]，峰[57,386,0]不变，0帧增加。未独立视觉验收。
- 新增 scripts/mpfb_garment_hair_review.py 及 workflow，固定head-gesture ZIP哈希，复用官方资产 Alex short01/male_casualsuit01、Emma long01/female_casualsuit01。185帧共740次资产-身体BVH比较，统计总/峰值、峰值帧、持续交叉三角面、边长比及最大位移；输出原首尾及各资产峰值帧渲染与详细JSON。仅检测，不改模型、动作或权重。首帧不是同姿态无动作对照；BVH交叉不是有符号穿透深度，不能据此宣称新增穿模或无穿模。后续根据报告和视觉复核决定是否需要服装局部修复，再转向更自然的身体动作及人物真实感。CI待查询。
 
## 第二阶段 / 第二十一轮修复：Alex刚性牙齿独立骨架跟随（2026-12-13）
- Run 49125478992/job 151116135906 failure；语法、缓存及head-local输入核验成功。Alex牙齿跟随误差 .0070094497，舌头误差3.69837e-7，原表情漂移0，身体运动.01030487；身体牙齿累计0→409、峰0→29，牙舌40249→42809、峰369→377，36帧交叉增加。Emma未验收。实际读取 mpfb_oral_rigid.py 确认独立33岛骨架以世界坐标烘焙，未随人物head骨。
- 修复 mpfb_head_gesture.py：对Alex独立牙齿网格及33岛骨架建立共同头骨父级中间对象，逐帧烘焙原头骨逆矩阵补偿，保持原网格和33岛动作不变；先验证185帧未增加头部动作时迁移误差<1e-5，再执行原4/3度头部动作及完整跟随、表情、BVH累计/峰值回归。不放宽阈值。共同变换旨在避免骨架/网格双重变换，实际Blender求值和接触仍待CI；非生产控制器，未视觉验收。重新push测试。
 
## 第二阶段 / 第二十一轮：双人点头转头与口腔跟随回归（2026-12-13）
- Run 49123416441/job 151109645848 全部 success；artifact 16679877393 / 46025316 bytes / SHA256 4d0b9ec932b2b4c2ca16a19af799038401fa97799aa9888ba8819aab7760104e。实际 HEAD_LOCAL_SUMMARY 三对象世界迁移误差5.163505e-6/2.404729e-7/2.407356e-7，表情漂移0；临时5度压力跟随误差2.443125e-7/1.586593e-7/1.649677e-7，实际运动.00761169/.00708318/.00822012，恢复通过。未独立视觉审片，不代表头部动作碰撞验收。
- 新增 scripts/mpfb_head_gesture.py 与 workflow，固定head-local ZIP哈希，保留原手臂动作，复制骨骼动作并增加4度局部X轴点头及3度局部Z轴转动sin²包络（手工测试窗口，轴向实际视觉待验证）。185帧比较两角色原表情、实际身体运动、全部可见牙齿/舌头跟随头骨矩阵误差<1e-5（包含Alex刚性牙齿）；BVH检查身体-牙齿、牙齿-舌头、身体-舌头的累计及峰值不增，记录逐帧恶化数量（不要求每帧均不增）。先写诊断再断言以保留失败报告；通过后6张关键帧和head-gesture.blend。交叉计数非穿透深度，严格阈值可能因浮点边界失败，不能放宽后直接宣称无穿模；未验收服装、视觉、音素同步或生产rig。待CI结果，失败先定位，仍处于第二主要阶段。

## 第二阶段 / 第二十轮：口腔烘焙附件迁移至头骨局部空间（2026-12-13）
- Run 49121281584/job 151102934658 success；artifact 16678992758 / 49810586 bytes / SHA256 228b5775af6a73c6977ed2850cf9dbb12281d16f2d1c21efc05a57273585f107。实际日志两角色保护区域/源表情漂移0，身体最大位移 .091038645/.084651526，原宽泛头肩区域漂移 .000777124/.000402482，原区域未通过旧阈值；新检测定义不同，不能视为全部头肩无漂移或已验证嘴唇接触。未实际下载或视觉审片。
- 新增 scripts/mpfb_head_local.py 与 workflow，锁定gesture artifact ZIP；将两角色舌头及Emma牙齿三个185帧世界空间烘焙对象转换为对应head/head01骨尾局部坐标，建立骨骼父级并逐帧检查原世界位置、父级矩阵和表情误差<1e-5；临时5度头骨旋转，验证附件确实随头变换且恢复，无新头部动作写入。输出 head-local.blend；保留其余口腔、手臂动画。Blender骨父级矩阵假设需CI验证，不是通用口腔控制器，未验证头部运动中的真实碰撞、视觉、子帧或Alex刚性牙齿跟随；通过后再做双人点头/转头候选及整体几何检查。新CI待查询。
 
## 第二阶段 / 第十九轮复修：区分头部与肩颈检测区域（2026-12-13）
- Run 49119220707/job 151096431206 failure；实际权重日志两角色各180顶点、最大移除权重.7228554；Alex头部漂移反而由.000777124升至.002227172，原表情0、身体位移.091038645。权重删除方案无效，撤回，不保留修改。Emma未验收。
- 在原始未改权重场景中重试，依据实际求值head/head01骨骼起点高度单独定义保护区域；原.145身高宽泛区域仍逐帧报告、记录最差顶点世界坐标和头骨基准高度。新区域必须包含>100顶点，保持1e-5数值阈值；这是更换检测区域而非证明原宽泛区域通过，尚需确认实际骨名、保护区域覆盖嘴唇及视觉，不能声称已修复真实头部漂移。保留原表情和手臂动作测试。失败继续定位，不盲改权重。
 
## 第二阶段 / 第十九轮修复：头部权重隔离（2026-12-13）
- Run 49118769671/job 151095012213 completed/failure；Python语法、缓存、口腔场景校验均 success。Blender 在 Alex 断言失败：head drift .0007771241198172415 >1e-5，原表情漂移0，身体最大位移 .09103864525220857；Emma尚未验收。不是环境故障。头部漂移成因尚未证实，优先检验上臂子树权重泄漏假设。
- 修复 scripts/mpfb_gesture_candidate.py：仅在源网格头部保守区域检查实际变形骨骼权重，移除上臂子树权重并按剩余变形权重比例重新分配，保留原总权重；使用源坐标而非错配的 evaluated 顶点索引。原始基准仍为未修改场景，头部及表情严格1e-5阈值不放宽；若无泄漏或修复引入中性几何漂移仍会失败。增加权重清单、实际移除数和逐帧失败指标输出，保留失败产物。此为待验证假设，不宣称修复成功；不修改头/根节点或口腔烘焙。重新push测试后核对CI。 
   
## 第二阶段 / 第十九轮：双人交流手臂动作（2026-12-13）
- 第十八轮 Run 49117199696/job 151090077991 全部 success，artifact 16677174503 / 49832632 bytes / SHA256 9df3e1ce035293f17f68f164bfe74c632aab9ccfc487eeba812f909fb95aa0f2；日志确认 oral-integrated.blend 保存及上传，前轮断言通过。视觉及音素级验收未完成，不宣称无穿模。停止牙齿参数搜索，进入剩余七阶段中的第二阶段。
- 新增 scripts/mpfb_gesture_candidate.py 和 workflow，核验综合场景ZIP，复核上游报告。复用已确认的 upperarm01.L 骨骼及既有局部Z轴压力测试方向；对两角色分别加入有界9度、sin²包络的上臂交流动作（手工测试窗口，不是音素或语义驱动），复制原动作而非修改原数据。185帧记录原姿态、表情和网格，要求头部顶点漂移与原表情漂移<1e-5，身体实际位移>.001；六张关键帧和候选blend。暂不移动头、脊柱或根节点，因为舌头及Emma牙齿是世界空间烘焙，需要先迁移到头部局部坐标。未测试服装穿模、手势自然度、手指或完整走路；待CI，失败先修复。后续验证手势并做头部局部附件迁移，再扩大动作。不得提前标为第二阶段完成。

## 第十八轮：口腔校正候选集成（2026-12-13）
- Run 49115169060/job 151083693226 全部 success；artifact 16677005996 / 1654 bytes / SHA256 faa011e480513927ad97dca8be92d2e40731a0bce720b3dbd9586baba61a2581。实际日志 EMMA_DYNAMIC_CONTACT：身体牙齿1938→766（降60.47%），牙舌41971→37777，峰57/386，恶化帧0，159帧有效，最大邻帧步长.000141421356；仅数值实验。
- 新增 scripts/mpfb_oral_integrated.py 与 workflow：固定舌头场景ZIP及blend哈希、动态报告ZIP哈希；复现Emma 33岛及原交叉基准，应用已验证的185帧位移计划，只调整岛0，复制网格UV/材质并烘焙形态键，原牙齿仅隐藏。逐帧检查两类交叉不超过原帧、目标几何/原表情/未调整岛/岛内边长绝对误差<1e-5，累计交叉允许1%浮点差异；渲染关键帧前后和双人图，输出 oral-integrated.blend 及报告。未独立审片，未验收子帧、牙齿间碰撞、牙弓、发音或生产控制器。停止扩大牙齿参数搜索；候选通过及视觉复核后优先身体动作和整体人物真实感，仍非最终成片。新CI待查询。
 
## 第十七轮：Emma逐帧约束动态牙齿校正实验（2026-12-13）
- Run 49113150478/job 151077325931 success；artifact 16675228611 / 3199 bytes / SHA256 1ce3d5533cfa790c31cf95a27961c021570396f5cd5290ca825279c70bc76111。实际日志66组，最佳 X=-.001/Z=+.001：身体牙齿总1938→106、峰59→26，牙舌总41971→41163、峰386→353；23帧至少一项恶化，strict_candidate=null。未独立下载JSON或视觉复核，不直接采用静态候选。
- 新增 scripts/mpfb_emma_tooth_dynamic.py 及 workflow，复用已验证舌头候选和33岛定位，沿最佳组合方向取11级振幅，185帧共2035个状态，逐帧要求两类交叉均不超过原帧基准；动态规划最小化身体交叉+0.01牙舌交叉+0.25级别变化惩罚，首尾零，邻帧最多变化一级（约0.0001414场景单位）。零状态始终可行，不强行改动；单独报告是否改善。仅评估临时顶点数组，不写入模型。无子帧/加速度/牙弓/牙齿互撞及视觉验收；参数为工程实验选择，非解剖结论。待CI实际结果再决定应用或转向其他缺陷，不直接扩展30秒。

## 第十六轮：Emma牙齿组合位移细化（2026-12-13）
- Run 49111474869/job 151072014209 success，artifact 16675390755 / 2308 bytes / SHA256 3c0a92470fca505a9d9d4d90404c3ef122d9c0f7c3f4d84c1e633a9db68b8930。实际日志确认上轮ZIP核验成功、tongue-clearance.blend SHA256 5dc6d4e396fa846296bda9edf49307f213b5315549bcded74ac54e8368ddb0c3；实际舌头校正牙舌总量40239/41971，峰值369/386，身体-舌头0，几何误差6.1075e-8/6.1351e-8，源动画漂移0，位移.00726609/.00717648。未独立视觉复核。
- Emma身体-牙齿交叉仅岛0（1852顶点），基准总1938、峰59；单轴合格最佳 X=-.001，身体总1692峰57、牙舌34658峰332，但22帧至少一项恶化。Z=+.001 身体119峰26、牙舌40640峰392（高于基准386）；Z=+.002 身体111峰9、牙舌48112峰391。因此不直接采用单轴候选。
- 新增 scripts/mpfb_emma_tooth_combined.py 与 workflow，复用相同已验证场景、185帧BVH及33岛定位，在X=-.001/-.0005/0/.0005、Y=-.0005/0/.0005/.001、Z=.0005/.001/.0015/.002的64组组合及基准、前轮单轴候选（共66组，12210次帧方案评估）中筛选，位移范数<=.003；仍要求身体总量下降、两类交叉峰值不增、牙舌总量不增，并另报告所有帧两项都不恶化的严格候选（可能为空）。不修改模型，未测试牙齿间碰撞、牙弓或视觉，非解剖验收。优先严格候选；若不存在，须评估局部接触及实际图像，不强行采用。新CI待确认。
 
## 第十五轮：Emma牙齿连通岛交叉定位与位移实验（2026-12-13）
- Run 49109269989/job 151065029400 全部 success；artifact 16674331463 / 47146217 bytes / SHA256 4f7975cdb1fc543e1b32f08fdf813f30c5f659a5199c75d56a5132fa031f1a1b。日志确认 tongue-clearance.blend 保存并上传；前轮设定的185帧断言均通过。已请求实际下载，本地解包工具不可用，未独立读取JSON、计算blend哈希或查看图片，不能视作视觉验收。
- 新增 scripts/mpfb_emma_tooth_sweep.py 和 .github/workflows/mpfb-emma-tooth-sweep.yml：使用同仓库 artifact API 下载并严格核验已知ZIP SHA256，输出场景实际哈希，复核前轮报告指标，针对 Emma 33个刚性牙齿连通岛统计185帧身体-牙齿交叉，必须复现59峰值及185/185帧；对受影响岛整体测试18组世界X/Y/Z方向正负.001/.002/.003场景单位位移，保留各岛刚性，对照身体-牙齿与牙齿-舌头交叉总量和峰值，报告每帧恶化数量；无合格候选则返回null。该实验不保存或修改场景，不保证牙弓排列、牙齿间碰撞或穿透深度，未验收视觉、发音或通用控制器。后续根据结果决定局部校正，不提前扩展30秒。
 
## 第十四轮：舌头校正候选场景（2026-12-13）
- 49107370424/job 151058967082 全部 success；artifact 16673547063 / 25600 bytes / SHA256 69a237756807113afdd2107216aa0fdb4661fe753f5d29149d783f5bb5435da5，实际读取 TONGUE_SWEEP_SUMMARY 日志，未下载JSON。9组参数均完整执行，Alex/Emma最优数值候选均85%中心缩放、世界+Y .004偏移；累计牙舌交叉147807→40239 / 158798→41971，峰值860→369 / 880→386，身体-舌头0，最大位移 .0072661/.0071765 scene units。仍有交叉，不等于消除穿模。
- 新增 scripts/mpfb_tongue_candidate.py 与 workflow，基于固定 lip-corrective.blend，复制舌头网格/UV/材质，保留原对象仅隐藏，逐帧相对形态键烘焙目标世界坐标，检查185帧实际求值与实验目标误差<1e-5、原表情漂移<1e-5、最大位移<=.008、身体-舌头0；交叉总量允许1%浮点边界差异、峰值允许5对差异，仍远低于原基准。生成两人张嘴峰值前后图和双人图及候选blend。该实现仅185整数帧有界验证，非通用头部局部坐标控制器，不保证子帧插值、发音、接触或视觉；Emma身体-牙齿交叉未修改。需CI和视觉检查后才决定采用，不提前扩展长片。

## 第十三轮：舌头几何间隙参数实验（2026-12-13）
- Run 49105580760/job 151053312370 全部 success；缓存双命中、Git lock 校验通过。artifact 16671869334 / 6675 bytes / SHA256 ff51252ab436e07017a1bc851db985e628ea92f1cd0cf500bac954a88ec4bc19。实际日志 ORAL_CONTACT_SUMMARY：Alex牙舌最大860对/frame60、Emma880对/frame140，均185/185帧有交叉；Alex身体-牙齿0，Emma最大59对/frame129且185/185帧有交叉；两人身体-舌头均0。交叉面配对计数不等于穿透深度、接触可能正常；尚未下载本轮JSON，日志已核实。
- 新增 scripts/mpfb_tongue_clearance.py 和 .github/workflows/mpfb-tongue-clearance.yml，锁定同一 lip-corrective.blend，复用 BVHTree；185帧比较9组假设舌头中心缩放和世界+Y后移（0/2/4mm，比例85–100%），复现原始860/880峰值才允许继续；选择条件为不新增身体-舌头交叉、最大位移<=.008 scene units、峰值不增加且总牙舌交叉减少。仅评估临时顶点数组，不保存模型或修改源动作。+Y 后移是依据原场景正面朝-Y的假设，尚未验证头部局部坐标，毫米值假定米制；参数是实验选择而非解剖验收。Emma身体-牙齿交叉单独待处理。若无合格候选，不强行选择；后续需局部空间校正、视觉与口型验证。
 
## 第十二轮：双人预览验收与口腔表面交叉诊断（2026-12-13）
- Run 49104209317 四分片与合成全部 success，artifact 16671833494 / 190216 bytes / SHA256 c6f311bcb3acbe6dd80d7573b45d555a282bcdf6dafae942a2b7e66ddab6c4eb，已实际下载、校验、ffprobe及全视频FFmpeg解码，MP4 SHA256 7597b6e35c02421a9571d7cccabb8e8455f474b83906eca6f9f5de999e337b90。960x540 H264/AAC，185帧24fps，视频7.708333s、音轨7.708s，Alex/Emma说话jaw峰值 .499/.5524、另一角色 .03。四分片渲染总1569.46s、并行跨度485.47s，无串行对照。实际查看2fps抽帧拼图，双人清晰、口型变化可见、身体动作很少、背景简单、皮肤塑料感；未听审音频或验证音素同步。非成片验收。
- Run 49104150588 success；artifact 16672216862 SHA256 06b4ac5e88ef438fc56686f573988837396f3673b20e96d3656742961a322064，实际下载校验报告，10/20/30/40%残余形变两角色均通过185帧几何和驱动检查，源动作漂移0。未进行该组图片视觉选型，不选定生产比例。
- 新增 scripts/mpfb_oral_contact.py 与 workflow，复用已验证 lip-corrective.blend，使用 Blender mathutils BVHTree 对185帧每个角色 body/teeth_rigid/tongue01 的三角面交叉进行逐帧检测，记录交叉面数、峰值帧及表情，未修改模型。BVH overlap 不是有符号穿透深度，接触可能正常，body含内部口腔面，不能据此声称无穿模；诊断通过仅指执行完整。下一步依据报告定位实际交叉，再做局部修复和视觉复核；暂不扩大到30秒。
- 功能 CL 0768fd7ff4c7c46126c243f2c9ca668fcd2b5e92 已提交；push CI [49105580760](https://github.com/trade3403/3dvideo/actions/runs/49105580760)，job 151053312370 已完成 success，结果见第十三轮；不重复触发。
 
## 第十一轮：新版双人185帧有声预览（2026-12-13）
- 实际下载并核验闭唇修复 artifact 16671527628、场景 SHA256 a547bcd831595a5bf0bf6cc320e3961ddc7d4aa7217a4fdaab41593c4abce261。双人图可见发际线清理、闭唇噘嘴减轻，仍略有唇缝、姿势僵硬、皮肤质感不足；仅允许有界动态预览，非最终视觉或碰撞验收。历史音频从旧仓库 run 49055455321/artifact 16651672406 实际下载，ZIP SHA256 de74b14dfea2f72d45a54caac0b413e99e66a9c680364bb8cf4ba39600d839ec；WAV 24000Hz mono 185000 samples，7.708333s；WAV SHA256 fbbf86f4c2c4e3809222ffa41793dda5af7117841482eed656c1dbc52e37a995；timeline SHA256 33d2c21b6d1d2af16aa0d40681d77b9ff055243c4bf5a1d5f3768b3dc0593352。旧仓库只读。
- 新增 mpfb-dual-preview.yml、mpfb_preview_shard.py、mpfb_preview_assemble.py：4 Runner 分片1–47/48–93/94–139/140–185，960x540 CPU Cycles 16 samples denoise，复用缓存和固定新blend；185帧唯一完整检查、逐帧表情、说话者jaw峰值及另一角色安静阈值、原音频合成H264/AAC、ffprobe帧数/帧率/时长、完整解码，字幕SRT另存。无实测串行对照，不声称加速比。仅用于现有研发测试夹具，不新增原创剧本或资产发布。尚未验证音素级同步/闭唇接触/碰撞/生产rig。提交后查询实际CI，不提前宣布成片。
 
- 并发分支更新已保留；闭唇比例 sweep Run 49104057321 下载凭据错误，CL 89a85342 已修复并触发 49104150588。当前预览使用已验证的 lip-corrective 候选，仅作动态诊断，不等待比例 sweep 的视觉结果。采用最新分支 HEAD 的非强制更新，避免覆盖并发研发。 功能 CL 2312afa1fcafce92772cc3ff5693387559a829c4 已推送；实际 CI [49104209317](https://github.com/trade3403/3dvideo/actions/runs/49104209317)，最近查询已排队/启动，未验收成片。下一轮查分片、合成及实际播放；失败先修复。

## 第十轮：下颌联动闭唇校正（2026-12-13）
- 49102975062、49103031825 全部 success；最新 artifact 16671139579，SHA256 f6cc536baf849a5b7707649c64757926a1d3e89c4e6adaf809df8bc1da67b2c6。实际日志报告两人1972顶点受影响，最大位移 .0359284，最差帧49/114，mouthClose=1、jawOpen=.02；诊断非修复。前轮重复触发因查询延迟，两个均成功，不再重复。
- 从成功 job 151045265513 日志取得官网校验清单实际哈希 8019580ee1b7262e505f4196a00237ccf743c88d205b38d34201510676e60b09，写入 Git lock，缓存仍校验，不再依赖官网实时访问。此修改也可能触发既有刚性牙齿回归。
- 新增 scripts/mpfb_lip_corrective.py 及 workflow，使用原 mouthClose delta 的负向补偿驱动，jaw .02 到 .35 smoothstep 门控（实验参数，非解剖验收），不改原键或动作；185帧比较原始/临时 mute/校正几何。CL 911723d66dc1037e2a5a745d847fb0403d63871a 的 Run 49103403175/job 151046428002 success；artifact 16671527628（49,846,939 bytes，SHA256 baeb18e415cbd1107b2094650f8ee609cbf1c38a4c4f4eb55469dca98e10ac2e），lip-corrective.blend SHA256 a547bcd831595a5bf0bf6cc320e3961ddc7d4aa7217a4fdaab41593c4abce261。report diagnostic_pass=true，Alex/Emma 最大几何误差3.0828e-7/2.9644e-7，驱动误差1.6489e-8/2.7636e-8，源动画漂移0，driver有效，mouthClose=0时几何漂移0。实际查看PNG：闭嘴时原本明显噘唇问题已消除，嘴唇更自然但仍略微分开；张嘴帧自然。此结果是候选，不等于闭唇接触或视觉最终验收。
- checksum lock CL 同时触发 Run 49103403149/job 151046428216 刚性牙齿回归，success；artifact 16671259928（52,815,591 bytes，SHA256 5903a515dd931cc427fec3aa4363fb9003fd406dcafc15f5db002a8732e5aa50），oral-rigid.blend SHA256 0ae7e350e71f23a99bffb56c87bd4b3519fe8b77db7b15d41c7fd69c1ef8fd80。Alex/Emma各33组件、185帧；最大边长相对误差0.0004454/0.0005064，最大拟合位置误差2.9842e-7/3.0703e-7，源动画漂移0。日志明确 BLENDER_CHECKSUM_SOURCE=git-lock、BLENDER_VERIFIED_SHA256=8019580ee1b7262e505f4196a00237ccf743c88d205b38d34201510676e60b09，Blender与MPFB两项缓存均命中，未再访问校验清单网站。
- 未校正舌头/牙齿烘焙与眉睫的关联形变，未检查牙齿/舌头/嘴唇碰撞及闭唇接触，也未做音频同步验收。下一步微调闭唇门控/补充局部闭唇目标，确保安静帧真实闭合且发音时不噘唇；随后跑185帧碰撞、眉睫/牙齿/舌头联动、双人音视频同步与实际播放审片。视觉、碰撞和 production rig 尚未最终验收，暂不进入8–10分钟长片渲染。
- 新增 scripts/mpfb_lip_floor_sweep.py 与 .github/workflows/mpfb-lip-floor-sweep.yml：基于 Run 49103403149 的 SHA256 锁定口腔候选，测试保留原 mouthClose 10/20/30/40%闭唇形变的残余比例，检查185帧几何预测、驱动误差及原动画不变，并渲染双人闭嘴对照。只在临时场景创建/删除 corrective key，不写入生产模型。目标是避免当前门控在低jaw时完全抵消 mouthClose 后嘴唇仍略微分开的情况。 初次 Run 49104057321 因 workflow 中 github.token 表达式误带反斜杠，跨 run artifact 下载返回 Bad credentials；缓存和 Blender 环境准备均 success，脚本未执行。现已修正 token 插值，重新 push 测试。
- 本次复查：49103403175/job 151046428002 与 49103403149/job 151046428216 均 in_progress；共享缓存环境及前序模型下载已 success，闭唇脚本 py_compile success，牙齿素材/语法校验 success；两项均进入 Blender 测试，产物尚未上传。保持当前功能CL，不重复触发、不提前验收。
 
## 第九轮：双 CI 通过及闭嘴唇形诊断（2026-12-13）
- Run 49101933606/job 151041819048 success；Blender缓存 action、下载前轮场景、语法检查、185帧刚性牙齿拟合及产物上传全部 success。artifact 16670892465（52,815,656 bytes，SHA256 29de40880f7cdbed7ae0d2484d6de530a5697b11578ad2745cbe8aa6fd2d0207），oral-rigid.blend SHA256 37eff54610f2d67b25109aa1e2f87136b1845cea132ecdc92184845228f64048。report diagnostic_pass=true；Alex/Emma各33个牙齿连通组件、185帧烘焙；最大边长相对误差0.0004454/0.0005064，最大拟合位置误差2.9842e-7/3.0703e-7，源动画漂移0，均通过既定阈值。
- Run 49101880143/job 151041647600 success；眉睫驱动、发际线清理及185帧回归全部 success。artifact 16671550507（47,832,504 bytes，SHA256 ccbfbc88c7d38c7d94d250645483d2d6f0465cbbd59ce5548bb23d7134e42cbf），face-follow.blend SHA256 1ff8f9d5d3214f27812f56383c22d48be2d610a0523e3491756e92cc17ee36e5。两角色眉毛/睫毛driver最大误差<=7.4506e-9，无invalid drivers，源动画漂移0；Alex/Emma眨眼睫毛世界位移0.0155207/0.0146485。实际查看PNG，发际线旧附件清理有效，闭眼睫毛跟随可见。
- 实际查看 oral-rigid artifact 图：牙齿刚性拟合数值通过，但 quiet-mouthClose-muted 图的唇形明显比 mouthClose active/rigid 图自然；说明残余缺陷在原始身体网格 !ex-mouthClose 嘴唇形变，而非牙齿几何。rigid report visual_acceptance=false、collision_test=false、production_rig=false；不能宣称人物视觉验收或制作级控制器完成。
- 新增 scripts/mpfb_lip_diagnostic.py 与 .github/workflows/mpfb-lip-diagnostic.yml：基于已校验 oral-rigid.blend（SHA256见上）对Alex/Emma全185帧逐帧比较 mouthClose active 与临时 muted 的 evaluated world vertices，统计受影响顶点、下脸分带、最大/p95位移和最差帧，渲染闭嘴A/B及jaw peak对照；只临时切换 mute，finally恢复，不改shape key值、动作或原始资产。该诊断不做自动形变修复，不放宽验收阈值。
- lip diagnostic 首次提交 CL bb59b5614a92934ccddab1514b1222c641543597 的 run 49102697583 在下载上游 artifact 时失败，日志为 Bad credentials；原因是 workflow 中 github.token 表达式被多写了反斜杠，未执行 Blender。脚本预检的 JSON 括号遗漏已由 CL f865ac624204888d4f058990ac3ae5b470b70df9 修正；随后 CL 0ff1514e3795bfd8fb96a80b2fbfd1978072c00c 修复跨 run artifact token 插值。run 49102833549 已成功恢复两项缓存、跨 run 下载并核验 oral-rigid.blend SHA256、py_compile；Blender 执行时发现原始 body mesh 有19158顶点，而 evaluated mesh 经 modifiers 后为10086顶点，诊断数组按原始拓扑初始化导致广播错误。CL 164f3002b7a995909c042f9e08911fdf2718c8b9 已将 evaluated A/B 顶点索引与原始 shape-key 顶点索引分开统计，保留局部形变来源映射；不改动画和场景。该修复需要重新触发 CI，已更新 workflow 触发新 push 测试。后续按受影响顶点定位并设计局部校正候选，进行185帧驱动/碰撞及视觉回归。视觉、碰撞和 production rig 尚未验收，暂不进入最终长片渲染。

## 第八轮：缓存校验网络故障修复（2026-12-13）
- 重新查询全部当前 CI：49100004789 / 49100362964 / 49100726538 success；最新刚性牙齿 49101435573/job 151040216705 completed/failure。Blender 缓存真实命中，374117786 bytes，restore 子步骤1820ms；后续 download.blender.org 的 blender-5.0.1.sha256 请求 HTTP 403/curl exit22，导致 MPFB缓存/模型下载/口腔测试均 skipped，产物列表为空。并非牙齿算法失败，未修改牙齿脚本。
- 修复 shared cached-mpfb/action.yml：支持 Git 内固定 checksum 文件；当前尚未取得可信的实际哈希（官方目录确认清单存在，直接读取失败），不能虚构或用缓存文件自算哈希当信任依据。未锁定时按官网、官方镜像 mirror.blender.org、南京大学及浙江大学公开镜像顺序读取有效清单，验证文件名/64位哈希；全部失败则拒绝执行。已有缓存仍须 sha256sum 校验；需要重建时尝试多个下载源、逐次校验；记录 BLENDER_CHECKSUM_SOURCE、BLENDER_VERIFIED_SHA256，后续从成功日志固定可信发布哈希进Git，之后热缓存无需访问清单。未改变缓存key、现有验收标准或素材锁定。修改当前刚性牙齿 workflow 触发路径，但共享 action 本身也匹配面部 workflow 触发条件，因此两个工作流均被触发。
- 第一次网络回退 CL 6f12d4fdb05cecd590ac37d1f4d1a72adcd7d05e 触发 49101804114（刚性牙齿）及 49101804164（眉睫），均 completed/failure；job 151041397478/151041397531，日志 action.yml line84 col2 YAML block mapping 解析失败，未执行缓存或渲染。原因：替换字符串中正则末尾美元符与单引号构成 JS 特殊替换序列，误插原文后缀，重复 action 步骤。本次直接按行修复，保留单份步骤，修正正则，提交后核对实际文件。YAML 修复 CL 1dfc9ae67caa0009690bb7f76a7d43f250ab0eef 已提交，重新读取文件完全一致，121行、无重复步骤；push 触发眉睫 Run 49101880143/job 151041647600，in_progress（缓存步骤）。刚性牙齿 workflow 原触发路径不含 action.yml，本次补齐共享 action 触发路径以实际重测刚性牙齿，触发 CL 3d01689ba3673532e0cc4bc29785d3e4ec49e13d 已提交。最新实际 CI 状态：49101880143 / job 151041647600 in_progress；49101933606 / job 151041819048 in_progress。不重复触发运行中任务；尚未取得 Blender 发布哈希，未验证口腔模型。

## 第七轮：刚性牙齿及闭嘴异常定位（2026-12-13）
- Run 49100726538/job 151037992384 全部 success；Blender及MPFB素材缓存命中。artifact 16669704453 / 47865347 bytes / SHA256 c061999dad3213a3b82561a7f2db3553a3eb599068e104bb327e7320ebd79e71，实际下载校验并查看张嘴前后/闭嘴近景，oral-lookdev.blend SHA256 04b0fe906a586a2eed58a9aef024593693491cde278f312e4e12917d2ca4bc32。
- 每人3868牙齿顶点、226舌头顶点，均有权重；最大驱动误差7.4505806e-9，无原动画/眉睫漂移。张嘴可见牙齿，闭嘴嘴唇明显扭曲；牙齿边长最大比 Alex6.46394/Emma7.30887，p95 1.34490/1.40357；舌头p95约1.0003/1.0004。视觉未验收，不能直接称成功成片。
- 新增 scripts/mpfb_oral_rigid.py 和 .github/workflows/mpfb-oral-rigid.yml，复用已验证缓存及固定前轮blend。使用 NumPy SVD Kabsch 对牙齿连通岛刚性拟合、独立骨骼单权重、185帧逐帧烘焙，保留UV及材质；原牙齿仅隐藏。检查全程边长相对误差<=.005、拟合位置误差<=1e-4 scene units、源表情漂移<=1e-5；保留实际校正量。闭嘴原始/口腔附件隐藏/mouthClose muted对照，临时操作恢复，不改原始表情动画。该烘焙是有界候选，不是长片通用颌骨控制器，未验证穿模、上下牙弓相对排列或视觉。功能 CL 1f3c8393257b59a9748bd4d81af6b96cf36f0ee1 已提交；push CI [49101435573](https://github.com/trade3403/3dvideo/actions/runs/49101435573)，job 151040216705 已完成 failure（缓存校验清单 HTTP403，口腔脚本未执行），见第八轮；不重复触发原失败 CL。

## 第六轮：口腔牙齿及舌头候选（2026-12-13）
- 缓存复用 CI 49100362964 success；眉睫修复 CI 49100004789 success。实际下载 artifact 16670148580 并核验 ZIP，face-follow.blend SHA256 e68567800914028fbfa690cfd59943f4010311572ec8951cef0a199b6220220c；实际查看双角色清理后及眨眼图：额头条纹消失，闭眼睫毛跟随改善；口腔细节不足，皮肤、发型及眼神仍待优化。
- 新增 scripts/mpfb_oral_lookdev.py 与 .github/workflows/mpfb-oral-lookdev.yml，复用 cached-mpfb 和已验证的表情拟合/增益编码驱动，选用官方 teeth_base / tongue01（CC0）。锁定前一轮 blend，检查骨骼权重、表情跟随、185帧原动作和眉睫无漂移、口部资产空间尺寸、张闭嘴边长比例、贴图打包，渲染双角色张嘴前后和闭嘴近景。功能 CL e3c086e83388caf80ac0166ad6bfb827cb45b554 已提交；push CI [49100726538](https://github.com/trade3403/3dvideo/actions/runs/49100726538)，job 151037992384，已完成 success，第七轮分析见上文。边长比例不等于无穿模，未验收模型；成功后实际查看图再决定四分片双人视频，失败先修复，不重复触发。

## 第五轮：微小驱动值修复与 CI 缓存（2026-12-13）
- Run 49098158715/job 151029858475 failure，回归诊断精确定位 Alex frame35、Emma frame119 的 !ex-mouthClose：源 .00009999999747、目标0，原始与 evaluated 结果相同；slider [0,1]，无无效驱动，源动画漂移0；睫毛误差0。原阈值1e-5，非滑块越界。失败产物 16669209617 / 8211091 bytes / SHA256 96e8838c9ba69fc1ffe312043b606d4afadbd4450d6adfcf72d2bac76cd1f284，日志已读取，未声称下载或视觉复核。
- 尝试等比例放大附件形态键驱动（通常8倍），反向缩小形变位移，保证原理论几何效果；验证位移编码误差<1e-6、185帧解码后的驱动误差仍<1e-5（不放宽原阈值）、源动画不变、driver有效性和眨眼位移。Blender 极小值抑制的具体内部机制未确认，修复需实际CI验证。
- 按用户同意，新增可复用 .github/actions/cached-mpfb/action.yml：Actions Cache 分别保存 Blender 5.0.1 官方 Linux x64 tar.xz 和固定 SHA 的 MPFB 源码/CC0素材包。每次从官方 SHA256 清单验证 Blender 压缩包（清单未固定哈希），解压到临时目录并 smoke test bpy/numpy；MPFB 复核 git commit、fsck、reset、clean，素材锁定 SHA256。仅缓存公开上游输入，不缓存凭据、私人剧本或训练数据。restore/save 分离，素材验证通过即保存，不依赖下游渲染成功。当前仅接入活跃 mpfb-face-follow.yml；其他历史工作流暂不批量修改。首轮冷缓存需要下载，后续命中仍有缓存传输及解压时间；实际节省需后续同配置测量。缓存保留设置无管理员权限，未更改。
- 修复及缓存 CL 4d87ea5df72f6257fdcfd2637182c62d2fc59a63 已提交，push CI [49100004789](https://github.com/trade3403/3dvideo/actions/runs/49100004789)，job 151035708627，已完成 success；Blender 5.0.1 portable archive 与 MPFB固定源码/CC0包两项首次 cache miss 后均成功保存，日志分别明确 Cache saved with key。两套眉毛最大解码误差 7.4505806e-9，Alex睫毛0、Emma睫毛1.8626451e-9，源动画漂移0、无无效driver，眨眼位移 .0155207153/.0146484805 scene units，diagnostic_pass=true。产物 16670148580 / 47832559 bytes / SHA256 138d8df4a3f2b5ab9c5e61366dc259d9a4e1d1582979029bc321a99f33f08e58，日志及元数据已核验，尚未下载本次产物及视觉验收。新增 .github/workflows/mpfb-cache-smoke.yml 仅复用同一缓存 action、校验版本和素材哈希，不重复渲染；缓存丢失允许自动重建，是否命中以实际两个 cache-hit 日志为准，未实测加速。后续检查模型、口腔、新版双人对话；新工作流复用 cached-mpfb。

- 缓存复用 smoke CL 400ee64b1763603d4d6174e148ab686d71aff9fa，push CI [49100362964](https://github.com/trade3403/3dvideo/actions/runs/49100362964)，job 151036844694，最新查询 completed / success；实际日志 Cache restored from key: blender-portable-v1-Linux-X64-5.0.1；echo "Blender archive cache hit: true"；Blender archive cache hit: true；Cache restored from key: mpfb-inputs-v1-0bf1118c5918b60c6f86c7ad7f05fa3cf1012613-b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107；echo "MPFB source and asset cache hit: true"；MPFB source and asset cache hit: true；CACHE_REUSE_SMOKE_OK。仅检查缓存和版本、哈希，不重复渲染；未完成时不得声称热缓存命中。用户确认采用默认免费缓存设置，Git 仅保存配置，不提交大型二进制。

## 第四轮：眉睫驱动失败修复及发际线定位（2026-12-13）
- Run 49096375380/job 151024215265 failure，安装/下载/校验/上传成功，Blender 脚本最后的眉毛驱动误差断言失败。真实日志 RuntimeError: Alex.eyebrow001 driver mismatch; Emma.eyebrow001 driver mismatch。两个眉毛最大误差 0.00009999999747 > 1e-5；睫毛误差均0，眨眼实际位移 Alex .0155205935 / Emma .0146483507 scene units；中性 refit delta 均0。未生成 face-follow.blend。
- 失败产物 16668688118 / 8210869 bytes / SHA256 5aff7654ce646698de7f11edd0ec7d0d0e7ff04238765ec880259487f2318efa，已下载校验，11张PNG及report.json。实际查看 hair-before/clean/off 双人对照：隐藏8个旧程序附件后额头条纹消失，确认遗留 HairCap(2)、SweptHair(2)、Brow_eye(4) 仍在渲染；保留官方发型。旧发型清理视觉改善已验证，整个人物及动态穿模未验收。
- 本轮修复 scripts/mpfb_face_follow.py：数值误差根因仍待确认，假设原始 RNA/依赖图取值差异及微小越界截断；记录185帧中同一依赖图的源/目标求值、原始值、最差帧/键/范围、无效driver，保留严格1e-5阈值；附件滑块范围覆盖实际源动画值，独立检查源动画无漂移，不掩盖失败、不修改源动作。修复 CL 223fd04946af895ae783d4734f1bc901473eba6a 已提交；新 push CI [49098158715](https://github.com/trade3403/3dvideo/actions/runs/49098158715)，job 151029858475，已完成 failure，进一步定位见第五轮。不重复触发原失败 CL。

## 第三轮：官方面部验收及眉睫跟随（2026-12-13）
- Run 49093969179/job 151016587126 全部 success，artifact 16667862087 / 47628606 bytes / SHA256 cc58a17cb57f5c0017af263bfb138a180386663ae9a3ad05c86214d5483e1b9d。已下载核验、实际查看双角色前后及张嘴/眨眼近景，face-lookdev.blend SHA256 75c325d378bc434fa965ecd2323f059f5107ba197aafdf22bcdfc397b7195a2d。
- 新增眼球/眉毛/睫毛每人 1064/124/250 顶点，共 2876；无无权重顶点，旧12眼部组件隐藏；眉睫512贴图已打包。Alex jaw 峰值 frame23=.499、blink frame21=1；Emma jaw frame129=.5524、blink frame110=.9438；对方 jaw 均 .03。Emma 长发371/3239顶点权重和偏差>.05，max1.63136，无非变形骨骼组，不等于实际变形错误。未测试动态穿模及音频同步。
- 视觉观察：官方蓝色眼球比旧程序眼睛自然；嘴腔黑且细节不足；两人额头均有条纹发际线，眉睫形态跟随未验证；仍非成片人物。保留官方眼球，暂不修改长发权重。
- 新增 scripts/mpfb_face_follow.py 与 .github/workflows/mpfb-face-follow.yml：对全部可渲染附件做名称/父级/材质清单，明确旧程序 hair cap/strands/brow 残留才隐藏；每人 hair-before/clean/off 对照定位条纹来源，不假定必为旧发型。复用 MPFB ClothesService.fit_clothes_to_human 在独立参考网格上重拟合活跃表情，构造眉睫 shape key 位移及驱动，检查185帧驱动误差、眨眼峰值实际顶点位移。需真实 CI 及视觉复核，未声称无穿模。候选阶段，未开始185帧视频渲染。
- 功能 CL 4c0c62e5d03f5fdeab23ca642b8ed9adfee89f69 已提交；push CI [49096375380](https://github.com/trade3403/3dvideo/actions/runs/49096375380)，job 151024215265，已完成 failure，原因及修复见第四轮记录。不重复触发原失败 CL。

## 第二轮诊断与人物面部优化（2026-12-13）
- Run 49093647642/job 151015571509 全步骤 success；artifact 16668010450，3322868 bytes，SHA256 32e3c7eb69a3ed5f60f52f84cc8802de97eedc443201506983f4bb3742a60949，已下载核验并打开全部五张 960x540 图及 JSON。跨仓库读取历史产物成功。
- 4 个官方发型/服装共 16846 顶点，无无权重顶点；最大变形骨骼权重和偏差 Alex hair .0019204 / clothes .0169809、Emma hair .6313599 / clothes .00231255。Emma 长发须区分非变形骨骼、权重归一和实际变形，不直接改权重。受检贴图均打包。15 度压力最大衣物位移 Alex .1208787 / Emma .0346086 scene units；手部接近，未验证穿模。
- 五张静帧平均 3.4951s，960x540、16 samples、CPU、Blender 5.0.1；非长片性能。实际视觉：-0.65EV 相较原曝光降低过白、增加衣物层次；面部僵硬、眉眼和发际线仍需优化。三个任意基线帧接近静态，不是讲话峰值验证。
- 本轮新增 scripts/mpfb_face_lookdev.py 和 .github/workflows/mpfb-face-lookdev.yml。复用固定 MPFB2 HumanService 和 CC0 系统素材，锁定历史 blend 与素材包 SHA256；官方 high-poly 眼球（上游 procedural eyes 材质）、eyebrow001、eyelashes01，替换旧眼球，保留发型服装皮肤，-0.65 EV，双人及近景 A/B，185 帧取样找 jaw/blink 峰值并渲染，记录 Emma 长发权重分布。未验证眉睫 morph 同步或动态穿模。所有渲染为有界研发候选，非正式资产验收。功能 CL 8c126321864c29f20d379a948a8ded26f55dcc67 已提交，push CI [49093969179](https://github.com/trade3403/3dvideo/actions/runs/49093969179)，已完成 success，第三轮分析见上文，不重复触发。

## 新仓库接手核验（2026-12-13，优先于旧仓库说明）

- 唯一研发仓库 trade3403/3dvideo，分支 experiment/3d-cpu-render。trade3403/english-video 只读历史记录/CI产物；不再提交。当前连接确认 pull/push 权限，新仓库公开，原创内容保留全部权利，第三方许可证独立保留；不公开上传新增私有剧本、训练数据或凭据。
- 接手前 HEAD 90de464a15f821f3e58a534da073801d3f375ab4；最新功能 48221012a23215f7606ce50a75482a3af03cdb46。新仓库查询无 CI run；旧 run 49069073667/job 150938161840 全部步骤 success。
- 实际下载 artifact 16656883776，ZIP SHA256 与下方记录完全一致。解包并打开 1920x1080 official-assets.png：两人上半身可见、无明显大块遮挡，衣服与牛仔裤贴图明显改善；额头发际线有条纹，眉毛很淡，皮肤偏白且平，双眼神态僵硬，手臂姿势不自然，噪声明显。Emma T 恤有图案，正式使用前应核验标记权利。仅静帧，不证明动态穿模、嘴型或真人级效果。
- official-assets.blend SHA256 569b66a3f2e7c2e5df87f38a3f1fc3aa9ba0532446e9ebfb6c0431fbd751d670；上游包记录 SHA256 b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107。
- 本次新增 scripts/mpfb_official_review.py 与 .github/workflows/mpfb-official-review.yml：只读历史 fixture 且锁定 blend 哈希，采样 6 帧、三张基线图、曝光 -0.65EV A/B、15 度手臂压力图，检查蒙皮权重、材质节点贴图打包及几何。位移和权重不等于无穿模。功能 CL 1307f9fc2e5d2dbd9c11c5760bc24f2208defcb7 已提交；新仓库 push CI [49093647642](https://github.com/trade3403/3dvideo/actions/runs/49093647642)，job 151015571509，已完成 success，第二轮结果见上文，不重复触发。跨仓库 Actions 下载若默认 token 权限不足，可由所有者配置只读 HISTORICAL_ARTIFACT_READ_TOKEN（仅旧仓库 Actions read）；不能复制旧凭据。旧迁移工作流的隐式当前仓库下载依赖尚未统一修复。
- 下一步分析本次诊断报告和实际图片；优先使用 MPFB 官方眼睛/眉睫和材质，处理发际线和服装动态；再制作 185 帧四分片对话。公开 Runner 限有界研发，不做正式生产。

## 总目标与需求
制作可持续生产的原创英语心理故事、生活情景动画，目标每集8–10分钟，固定角色 Alex / Emma，英文自然对白、动作、表情、嘴型、场景、镜头、字幕及音频。海外全英文版本，国内可制作双语教学版本；人工审片后再发布，不保证收益。ChatGPT 编剧及代码研发，Python 自动导演，Blender 真3D模型与骨骼动画，Kokoro CPU TTS，FFmpeg 合成。优先复用成熟开源组件，不重复开发引擎和素材系统。素材、模型、声音分别核实商业许可并保留来源；不使用未经授权影视片段。公共 Actions Runner 仅用于有界研发测试，生产算力另行评估。

## 当前可接续基线
最近已确认的功能提交 48221012a23215f7606ce50a75482a3af03cdb46，工作流 .github/workflows/mpfb-official-assets.yml，run 49069073667，job 150938161840，全部步骤 success。产物 16656883776，41637823 bytes，SHA256 ad9feb25e09ba351f2ff3569a1ac85890622f439ecff14457efc21fa36aa1dca。
- [CI](https://github.com/trade3403/english-video/actions/runs/49069073667)
- [产物](https://github.com/trade3403/english-video/actions/runs/49069073667/artifacts/16656883776)
- 文件 official-assets.blend、official-assets.png、asset-audit.json、inventory.json、asset-sha256.txt、upstream.txt。
- Blender 5.0.1，1920×1080 单帧预览，日志累计15.437秒保存图片（不是单帧纯渲染基准），打包10个文件。
- Alex short01 / male_casualsuit01 / young_caucasian_male；Emma long01 / female_casualsuit01 / young_caucasian_female。官方接口导入成功，发型服装 Armature 检查通过，嘴型 shape key 名称保留；尚未验证新服装运动全程、实际视觉或嘴型同步。
- 官方包 https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip ，官方清单 https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html 。工作流记录下载哈希，尚未锁定预期哈希或逐项审计贴图许可。保留原眼睛和眉毛。
- 最新图片尚未人工查看，新版视频尚未生成。不能把 CI 成功当作真人级画质验收。

## 历史关键进展（补充下方旧记录）
| 工作流（.github/workflows/） | 成功 run | 结果与限制 |
|---|---|---|
| mpfb-dual-parallel.yml | 49056390603 | 48帧四分片，渲染跨度51.86秒，历史估算加速2.26倍，非同轮串行对照 |
| mpfb-visual-repair.yml | 49056959110 | 原视频大块灰黑遮挡，重建取景与灯光，几何投影检查 |
| mpfb-accessory-review.yml | 49057302398 | 12个眼部组件尺寸异常，全部拒绝 |
| mpfb-eye-repair.yml | 49057498230 | 12个组件修复，眼球直径约22.6–23.8mm，四帧尺寸检查 |
| mpfb-material-review.yml | 49059044205 | 人物已可见，实际查看上半身图仍有头发不自然、衣缘及手臂问题 |
| mpfb-pose-review.yml | 49059467941 | 手臂放松，人体包围盒间距6cm，非碰撞验证 |
| mpfb-garment-rig.yml | 49064852278 | 原型服装权重及形态键驱动同步，Alex 2513/Emma 2690顶点全部有权重，四帧最大偏差3.47/3.31mm，15度手臂压力测试通过 |
| mpfb-official-assets.yml | 49069073667 | 官方发型、服装、皮肤导入和高清静帧成功；动态和视觉待验收 |

服装原型最终修复 CL 6c9ca4bba9dcb11aef1810980ea87a6801ad5aab，artifact 16655097825。新版官方服装不能直接继承原型服装的测试结论。早期双人音频和时间轴基线 run 49055455321 / artifact 16651672406，185帧、24fps、7.708秒，独立说话者嘴型检查通过；原画面存在严重遮挡，不可作为成片。旧性能数据不能直接用于新版高清场景。

## 接手后任务顺序及验收标准
1. 获取当前分支 HEAD，检查最新功能提交和真实 CI 状态；文档提交不需要重跑渲染。下载最新官方素材产物，实际打开 PNG，检查双人完整可见、头发/皮肤/衣服、眼睛、手臂、取景、噪声、遮挡；记录实际观察，必要时修复并重新渲染。不要仅凭日志宣布画质成功。
2. 读取 mpfb-official-assets.yml、mpfb-garment-rig.yml、mpfb-dual.yml、mpfb-dual-parallel.yml 及上游 HumanService/AssetService。检查旧程序化附件是否全部隐藏、官方素材贴图是否齐全，验证新衣服骨骼和动态穿模；补充关键帧及压力测试。优先官方眼睛、眉毛、睫毛，按视觉问题决定，不重复造轮子。
3. 基于 official-assets.blend 及原双人音频/时间轴，制作新版7.708秒对话。四个 Runner 分片渲染185帧（1–47、48–93、94–139、140–185，或等价无重叠分片）；先用低分辨率验证，再提高画质。合并时检查无缺帧、重复编号、解码错误，ffprobe 核验24fps、185帧、音视频时长差<0.15秒；分别检查说话者/非说话者嘴型及动态服装。实际播放视频，人工确认人物可见、自然、无明显穿模和同步错误。报告各分片耗时、总耗时、排队/传输开销，只有同场景同配置串行对照才可报告实测加速比。
4. 7秒验收后制作30秒原创剧情，再扩展1分钟，最终8–10分钟。开发分镜/镜头切换、自然动作、表情、字幕、环境音、任务调度、缓存与断点续跑。正式生产算力根据实测选择；不承诺16 Runner一小时完成。
5. 完整成片经过自动QA和人工审核，保留授权及发布记录；未获明确授权不自动公开发布。

## 研发执行纪律
每次 GitHub 操作确认当前有效授权及目标仓库；授权错误重新获取并重试。先读取实际源码和最新提交、CI、日志；编写真实代码、提交 CL、查询 run ID；失败定位并修复，成功分析产物继续下一任务；不重复运行中任务、不虚报、不跨项目。每阶段更新本文件，保留真实证据和未验证事项。上下文不足先交接；全部任务完成后停止。

## 可直接复制给新账号的 Prompt
请读取 https://github.com/trade3403/3dvideo/blob/experiment/3d-cpu-render/docs/ANIMATION_HANDOFF.md ，以顶部最新交接为准。使用你当前有效且有写权限的 GitHub 账号，仅在 experiment/3d-cpu-render 分支继续原创英语3D动画研发。先检查最新 HEAD 和 CI，下载 run 49069073667 的官方素材产物并实际验收图片，然后按任务顺序编写代码、提交 CL、运行 CI、分析日志和视频、修复问题。优先复用 MPFB2、Kokoro、3d-animator-skill、Blender 和 FFmpeg。当前尚未完成新版7秒视频，不要重复已经通过的素材安装测试或修改其他仓库。每阶段更新交接文档，禁止虚报进度。

---

## 历史记录（以下旧计划和状态仅供追溯，以顶部为准）

# 原创英语动画研发计划与交接

## 目标与边界
以原创心理故事、生活情景英语对话为内容，最终制作8–10分钟原创动画，人工审核后发布。采用 ChatGPT 编剧及研发、Python 自动导演、Blender 动画引擎、FFmpeg 合成、GitHub Actions 测试。优先复用许可证允许商业使用的成熟组件和人物资产；保留授权记录。不依赖直接生成式AI视频，不保证平台收益。公开仓库仅存放可公开代码与资产，不提交凭据、私有配置或未授权素材。公共Runner用于有界研发测试，正式生产另行评估合规的本地/自托管算力。

## 仓库与研发纪律
- 仓库 trade3403/english-video，分支 experiment/3d-cpu-render；不修改 main、私有仓库或新闻视频线路。
- 每次重新确认账户连接、分支最新提交及CI状态；失败分析日志后修复，运行中不重复触发。
- 每阶段更新本文，记录真实 commit、run ID、报告、限制及下一步。全部完成后停止。

## 当前进度（2026-12-13）
| 阶段 | 状态 | 证据 |
|---|---|---|
| P0 CPU渲染 | 通过 | 32433f3eb268e4f17db64e5417ff729e99476515；run 48995167315；720p/24fps/120帧，日志约942秒，约7.85秒/帧 |
| P1 基础骨骼 | 通过基础测试 | c84dd36c89cabed2b83319d99404089d1158b8ae；run 48997579285；10骨骼、48帧、640×360、渲染15.944秒、0.332秒/帧；pose_delta 4.9057、mesh_delta 0.2193 |
| P2 并行渲染 | CI通过 | d40e0e05ebf7533f1040ba7d26548e7fae0eb579；run 49046461092；串行21.377秒，并行跨度12.151秒，加速1.759倍，48帧验证通过 |
| P3 配音与嘴型 | 待开发 | CPU TTS、音素/viseme时间轴、音视频同步 |
| P4 人物及导演 | 待开发 | 正式授权模型、柔性蒙皮、动作库、表情、镜头、场景控制 |
| P5 30秒原创剧情 | 待开发 | 双人对话、配音、字幕、镜头切换、人工审片 |
| P6 8–10分钟成片 | 待开发 | 分镜调度、断点续跑、资源预算、完整视频 |
| P7 QA与发布 | 待开发 | 自动检查、人工审核、合规发布 |

P1使用程序生成的刚性分段人物，不代表真实人物蒙皮或自然动作已经完成；P0与P1画质、场景、采样不同，不可直接比较性能。P2仅测试同一场景单Runner和四分片；当前代码验证帧编号完整且不重复、输出视频48帧，但未验证像素一致性；跨Runner时钟误差及安装、排队、上传下载开销需要单独评估。

## 文件与证据
- .github/workflows/3d-cpu-render.yml — P0
- .github/workflows/p1-rig.yml — P1
- .github/workflows/p2-parallel.yml — P2
- [P0 CI](https://github.com/trade3403/english-video/actions/runs/48995167315)
- [P1 CI](https://github.com/trade3403/english-video/actions/runs/48997579285)
- [P1产物](https://github.com/trade3403/english-video/actions/runs/48997579285/artifacts/16626058005)
- [P2 CI](https://github.com/trade3403/english-video/actions/runs/49046461092)

## 接手后的首要任务
1. 获取实验分支最新SHA，并查询P2原始提交对应的push run 49046461092（文档提交不应重新触发P2）。
2. 若运行中，等待；若失败，检查真实日志并最小修复；若成功，读取report.json及视频，记录串行耗时、并行跨度、加速比、帧数与端到端开销（未测项明确标注）。
3. 核对视频视觉质量；必要时补充逐帧解码及图像差异检查。不要把重复画面与重复帧编号混淆。
4. P2验收后进入P3；优先使用成熟开源TTS和嘴型工具，核实模型/声音许可。随后引入可商用带骨骼人物，测试蒙皮和自然动作。
5. 持续更新本文，保留历史证据。不得虚报CI、提交、性能或发布结果。

## 交接提示词
请读取 trade3403/english-video 的 experiment/3d-cpu-render 分支下 docs/ANIMATION_HANDOFF.md，检查最新分支提交和对应CI，按当前未完成阶段继续研发。使用 trade3403 授权账户，优先复用成熟组件，按代码提交→CI→报告分析→修复/验收推进。仅修改原创动画研发线路，不重复运行正在执行的任务。每阶段更新交接文档。

## 路线调整：开源优先（2026-12-13）
用户确认优先直接复用完整开源系统，缺失功能才二开。此节优先于旧的阶段顺序。
- anim-studio 固定 58c258f674788360ed855eceb0cfdbedfff7a65b；3d-animator-skill 固定 16919e10713107df981f8a45c5ac850de41ebab4。已读取README和MIT LICENSE；第三方资产许可独立核验。
- anim-studio 默认GPU/Windows，正式骨骼人物嘴型未完成，资产未随仓库提供；renderer的Cycles路径强制GPU，需后续CPU适配。
- 新增 .github/workflows/upstream-smoke.yml，提交 0a106cb72a7709258bbe62debdadec21a54777bb；第一轮仅验证固定版本下载、Python编译、Blender renderer和lipsync CLI入口，不代表完整视频跑通。
- 下一步查询该提交CI和P2原始CI，分析日志；入口通过后使用授权示例资产进行短片实测，再决定底座和适配。不得直接把上游说明当作测试结果。

最新实测：P2 run 49046461092 success，verify job 150865447189 success；报告 serial_seconds=21.37726354598999, parallel_render_span_seconds=12.150938510894775, speedup=1.7593096637615857, frames=48。仅渲染跨度，不含完整CI开销，未人工审片。上游兼容性 run 49047269651 最近查询 in_progress，尚无结果。下一步检查该run，不重复触发。

最新状态：上游兼容性首轮 run 49047269651 因缺少 scipy 失败；修复提交 f4dd5ba3d6cb584c64986a47636b310f40ebb6ee，run 49047465688 / job 150868230406 全部步骤 success。仅 CLI 入口和编译验证，不代表实际渲染或嘴型效果。下一步使用授权骨骼资产进行 CPU 短片渲染实测。

新增实际人物渲染测试 .github/workflows/upstream-cpu-render.yml，提交 a3dbb90570f09b59172c70c69b6ce08d966d0171。复用固定 anim-studio 的模型导入/场景/灯光/相机/渲染配置函数，通过外部适配器使用 Cycles CPU、480x270、12fps、约1秒，检查蒙皮骨骼和姿态变化、视频帧数。测试资产 CesiumMan 来自 KhronosGroup/glTF-Sample-Assets 固定 e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea，CC BY 4.0 © 2017 Cesium，含独立商标标记，仅测试用途，保留来源署名，不作为正式原创人物。尚未验证配音、嘴型或双人场景。下一步查询该提交CI，不重复触发。

实际人物CPU测试通过：首轮49047750342缺numpy，修复36f6363；第二轮49047905660因Blender FFMPEG枚举不兼容失败；修复b03ab5238b3a35001d5ed728711781019df20156使用原生Cycles CPU PNG配置及外部FFmpeg。run 49048025565 / job 150870061397 全部成功。报告 rigs=1 skins=1 pose_delta=1.1995211839675903 frames=0..12 fps=12 seconds=3.199545043999997（含场景保存） device=CPU；13帧合成验证通过。artifact 16648330707。未人工审片，未验证面部、配音或双人对话。下一步检查样片，复用上游嘴型模块进行英语音频到viseme实测，随后选择有面部形变的授权人物。

英语配音及面部曲线阶段：052be46 run 49048318151 因 Python 3.14 不兼容 Kokoro 0.9.4 失败；ec79c178313a995033234ef28811cd9496e73072 固定 Ubuntu 24.04/Python 3.11 后 run 49048566600 job 150871844182 全部成功。音频2.10秒，60fps 166帧（含缓冲），37曲线，闭唇3/3，chatter=0，blink=1，QA ok。artifact 16647988749。未使用Whisper精确对齐，未人工听音或验证实际人物面部变形。下一步选用许可明确的面部shape key模型，复用apply_face_curves.py，渲染并合成音频，验证同步及人工审片。

说话人物集成：commit 0ef722f9fe257cee053dc3e94ceda5dae6f5e953 run 49049427697 job 150874631863 全部成功。程序化卡通嘴部shape keys，复用上游apply_face_curves.py；640x360 24fps 67帧（4..70），CPU渲染16.56659363秒，jaw范围0.02..0.5384，音频偏移0.25秒，视频帧数及音视频时长差<0.15秒验证通过。artifact 16648607912。尚未人工审片，非正式人物，未证明音素级精准同步。下一步正式授权面部模型与双人对话场景。

双人对话集成：初始 commit 71656b0b835cf393587ceb96885290201fa34d16 run 49049655141 因 Ubuntu Blender 缺 OIDN 降噪失败；修复 commit fbe9162dcc01210cde1c1a8dd1851bde2a765a49 禁用降噪、采样4改16，run 49049903413 job 150876197456 全部通过。双声线、独立面部动作、非说话者静止检测、640x360 24fps 185帧、CPU渲染255.633039399秒、音视频帧数和时长验证通过。artifact 16649046505。仍为简易人物，未人工审片，非生产性能。下一步正式授权角色、动作和场景及30秒故事。

P4 MPFB2: pinned upstream 0bf1118c5918b60c6f86c7ad7f05fa3cf1012613. Initial CL 2458a466699188df85dfa98c3803f511ced17e00 run 49051076205 failed extension namespace registration. Fix 311a79c6789a23657be19da9ce6aeabd73658748 installs source into Blender extension repository and enables namespaced addon. Run 49051691737 job 150882022133 success: Blender 5.0.1, 19158 vertices, 163 bones, max head deformation 0.023076883068162243, two 640x640 CPU PNG previews and blend saved, artifact 16649349385. Basic skin only, no hair/clothes/eye assets or speech shape keys verified; commercial asset license review outstanding. Next improve appearance and face binding.

P4 face: CL 31fd8394fb5dfb1dba9c063c399a19a0dff057b0, run 49052391687 job 150884268489 success. Official extra-targets pinned 7eaba3453134385bb5ea9811ef0b33b85b4b556d, CC0 license included. Six shape keys loaded and keyed; max shape displacement jawOpen .03873834, mouthPucker .00870919, mouthSmileLeft .01868206, mouthSmileRight .01806043, eyeBlinkLeft/right .01552058. Two PNGs and blend saved; artifact 16650206134 (3038614 bytes). Shape displacement test is not visual or speech synchronization validation; head also moves between preview frames. Next map existing speech curves to MPFB expression keys and validate audio/video; appearance assets and human review outstanding.

MPFB speech CL d061da496b3c7430e9660e79a64e9a502d638746 run 49053075839 success. 67 frames at 24fps, 640x640, CPU 90.314s, jaw range .02-.5384, audio delay .25s, artifact 16650681260. Downloaded and ffprobe verified video 2.791667s audio 2.773s. Reviewed frame at 1s: bald base mesh, empty eye sockets, flat skin, visible noise. No phoneme-level or full playback review. Next portrait lookdev uses original procedural eye geometry and skin shader, not final commercial character; hair and clothing pending.

Portrait lookdev CL 7ad8f1cc235c07a6629ef73a864d88fdb90bb3ed run 49053501817 job 150887857786 success; 67 frames 24fps, CPU render 574.834928188s (8.58s/frame, 6.36x previous elapsed render). Jaw .02-.5384, audio offset .25s, mux duration assertion passed. Artifact 16650767578, 6235725 bytes. Procedural eyes and skin shader executed successfully; visual review pending, hair/clothing pending. Next inspect portrait and optimize render settings with controlled comparisons before longer animation.

Controlled benchmark CL 7f774f429672c4a1a609f4efbaf7019ac4411026 run 49054535847 job 150891247595 success. Blender 5.0.1, 4 threads, same scene frames 4 and 28, adaptive sampling and denoise off. Mean seconds/frame baseline32 8.82415, samples16 4.31068 (2.047x, MAE .00844235), samples8 2.20948 (3.994x, MAE .0175610), samples16_no_sss 3.95526 (2.231x, MAE .00844234). Artifact 16650584362. Two frames only; reference is not ground truth, visual quality and temporal noise not yet reviewed. Recommend provisional 8 samples for development, 16 for review, verify before production. Next hair/brows/clothing and two-character integration.

Wardrobe prototype CL c41215f415bb22e3dbe63899234f00f91e2b579f run 49054958711 job 150892644354 all steps success. Procedural hair cap, 180 strands, two brows, static torso garment proxy, head-bone accessories, 8 samples. 67 frames 4..70 at 24 fps, 120.478004794 seconds render (1.79818 s/frame), audio delay .25 s, jaw range .02.. .5384, ffprobe frame count and duration tolerance assertions passed. Artifact 16651510379, 6649539 bytes, 19 files. Visual inspection pending; garment not rigged, no claim of photorealism. Next visual review then dual-character dialogue and bounded parallel render benchmark.

Dual MPFB CL ee52f3238c46951a0d031e3d9d3ad1cdf6644917 run 49055455321 job 150894289972 all steps success. Independently generated Alex and Emma, separate shape keys, alternating speech assertions passed, 185 frames at 24 fps 960x540 8 samples, 451.422909117 s render (2.44012 s/frame), ffprobe frame count and audio/video duration tolerance passed. Artifact 16651672406, 21339141 bytes, 27 files. Visual inspection pending; procedural accessories and static garment remain prototypes. Next bounded four-runner same-scene benchmark, then 30-second original story with camera cuts. No parallel performance measured yet for this scene.
