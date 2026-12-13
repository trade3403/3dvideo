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
