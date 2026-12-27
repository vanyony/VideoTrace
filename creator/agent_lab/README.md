# VideoTrace 动画实验分支

分支 `experiment/animation-first`。从仓库根目录运行 `python -m creator.agent_lab`。这里只研究一件事：相同初稿经过不同反馈流程后，画面和剪辑是否会变好。实验不依赖生产后端、数据库、LangGraph 或固定动画组件。当前输出为无声中文字幕 MP4，1280×720、24 fps。每个任务可以设置不同的时长，支持纯动画和单个视频源。

## 快速开始

以下为 PowerShell 命令。需要 Python 3.11 或 3.12、Docker Linux 容器和一套可用中文字体。可使用单独的虚拟环境。构建上下文只包含 worker 目录。

```powershell
python -m venv creator/.venv
$py = "creator/.venv/Scripts/python.exe"
& $py -m pip install -r creator/agent_lab/requirements.txt
docker build -t videotrace-lab:local creator/agent_lab/sandbox
& $py -m creator.agent_lab --help
```

已有虚拟环境和镜像时可直接使用。默认字体为 `C:/Windows/Fonts/msyh.ttc`，其他平台请配置 `LAB_FONT` 或任务的 `font`。可以用 `LAB_IMAGE` 指定本地镜像。模型配置读取根目录未入库的 `.env` 或环境变量，后者优先。

| 变量 | 内容 |
|---|---|
| CREATOR_LLM_BASE_URL | 兼容聊天接口的 HTTPS 根路径，程序拼接 /chat/completions |
| CREATOR_LLM_API_KEY | 服务凭证，仅宿主进程使用 |
| CREATOR_LLM_MODEL | 支持图文输入的 DeepSeek 模型，本次为 deepseek-flash |

`run`、未完成任务的 `resume` 和 `fork` 可产生 API 费用。送给服务的内容包括制作指令、字幕、抽帧，以及必要的模型脚本、测量和审核意见。原片本体和字体由本地处理。请只使用有权处理的素材。运行输出请放到已忽略的 `creator/data/` 下，不提交原片、模型响应、缓存、个人配置或凭证。

```powershell
$py = "creator/.venv/Scripts/python.exe"
$lab = "creator/data/lab-runs"
& $py -m creator.agent_lab run creator/agent_lab/examples/wave.json "$lab/new-wave"
& $py -m creator.agent_lab report "$lab/new-wave"
& $py -m creator.agent_lab preview "$lab/new-wave" 1 0.5 4.0 8.5
```

`run` 的目标目录必须尚不存在。`preview` 只渲染指定版本的 1 至 12 个时刻，结果为 `inspection/preview.jpg`，需要 Docker。`report` 只根据记录重建本地报告和选中影片。打开运行目录的 `index.html` 可播放各版并点击审核时间跳转。

## 输入与原片观察

每个任务是独立 JSON 文件。相对路径相对于任务文件所在目录。最小输入可以只写 `{"brief":"用二维动画解释杠杆平衡","duration":12}`，由模型安排字幕。也可传固定的 `subtitles` 行数组或其 JSON 路径，每行为 `[开始秒,结束秒,中文短句]`，按时间排序，不重叠。底部 90 像素预留给程序。成片总秒数乘以 24 必须是整数。

公开课示例采用 Gilbert Strang 的 [MIT OCW 18.06 第一讲](https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/resources/lecture-1-the-geometry-of-linear-equations/)，素材与衍生例片遵循 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。本机示例文件是原课 210–510 秒的五分钟节选，时间从 0 开始，媒体文件不入库。新环境可把 `source` 换成同一完整录像并把 `window` 改为 `[210,510]`。也可以另建任务，替换主题、原片和字幕。

| 字段 | 说明 |
|---|---|
| source / window | 本地视频路径和原片区间，按输入文件时间轴给绝对秒数。离线代理保持比例，最大 854×480，统一 24 fps |
| transcript | 可选的 SRT 或 VTT 文件，和 source 使用同一时钟。供关键词查找，和输出字幕分别配置 |
| credit | 来源说明。报告展示，模型也会收到。交付前仍需人工核实署名 |
| inserts | 段数、合计最短秒数、合计最长秒数，如 [2,6,10]。每段至少两帧，段间保留动画 |
| cue_windows | 可选的成片讲解时间窗，每段一个窗口。只约束成片位置，不提供原片答案 |
| composition | timeline 为默认模式。direct 为研究自由调用原片的对照模式 |
| mode | self、review、evidence，默认 evidence |
| budget | calls、tokens、stale、timeout。默认值为 14 次、160000 tokens、连续两次有效成片未改善、每次容器执行 900 秒 |

只准备代理和检查素材时不需要模型。下列命令针对从零起算的五分钟示例。

```powershell
& $py -m creator.agent_lab prepare creator/agent_lab/examples/classroom.json "$lab/new-course"
& $py -m creator.agent_lab inspect "$lab/new-course" --times 1.5 50 260 --crop 0 0 440 200
& $py -m creator.agent_lab inspect "$lab/new-course" --query "equation"
& $py -m creator.agent_lab resume "$lab/new-course"
```

没有 transcript 时搜索返回空列表。原片总览最多 100 帧。带证据模式允许创作者在规划前额外选择最多 9 个时间点、一个裁切框及一个转录关键词。对计划使用的前三段原片，还会向创作者展示各段首、中、尾附近的画面。

## 创作、复验与回退

1. 创作者给出分镜和字幕并生成 Python 函数 `frame(t)`。t 是成片秒数，函数支持随机访问并返回 RGB 图像。动画代码只在断网的 Docker 容器执行。容器使用非 root 用户、只读根目录、受限临时盘和 CPU、内存、进程数限制，不挂载仓库和凭证。
2. timeline 模式由创作者写顶层字面量 `CUTS`。每段依次为成片起止秒、原片入点秒、成片矩形、原片裁切矩形或 None。矩形采用左、上、右、下像素。程序检查边界、段数、总时间、源帧重复和讲解窗口，并在背景上等比贴入原片，最后叠字幕。direct 模式由生成代码显式调用 `source_frame(绝对秒)`，每输出帧至多一次。
3. 先渲染九宫格，再导出成片。运行报错交回创作者。修改采用原文唯一匹配，歧义补丁不做全局替换。格式修复仍失败时允许整文件重写。忽略只改注释或排版的重复程序。
4. 扫描黑场、静止、突变和字幕带边缘。根据源帧记录检查时长、重复、倒放与步进。突变、静止和字幕带边缘仅为提示。原片调用记录不能证明直读模式的代码真的把源图贴到了屏幕上。
5. self 将自身脚本和成片交给同一模型自检。review 只交付任务、分镜和成片总览给独立上下文。evidence 额外提供测量、变化帧和原片/成片配对图。三种模式共用技术检查和版本选择。审核分只作同档次候选的排序依据。
6. 先排除渲染失败、新增技术失败和重大问题数量上升，再按技术失败数、重大问题数、问题总数、审核分依次比较。没有改进时保留旧版。问题清零、重复脚本、连续无改善或预算到达时停止。模型意见、运行错误与测量保存在候选目录，开发者无需逐轮转述。
7. `selected.mp4` 是当前相对最佳的已渲染候选。即便所有版本都存在问题，也可保留一个候选供检查。请同时查看 `state.json` 的 status、checks 和审核意见。passed 只表示当前检查未发现问题。

## 同一初稿的对照

```powershell
& $py -m creator.agent_lab fork "$lab/new-wave" 1 "$lab/control-a" --mode self
& $py -m creator.agent_lab fork "$lab/new-wave" 1 "$lab/control-b" --mode review
& $py -m creator.agent_lab fork "$lab/new-wave" 1 "$lab/control-c" --mode evidence
```

数字是已有的可播放版本号。分组复制指定初稿、原片代理、字幕、分镜和读帧记录，校验 SHA-256，不继承审核意见和已花费预算。此实验比较审核和修改阶段；如果比较从零规划，请直接运行三个新任务。模型有随机性。初稿相同不等于总 token 成本一致。要判断成片质量，还需要相同成本下多次运行并盲评。

## 运行记录与恢复

- `job.json`、`inputs.json` 保存规范化任务、输入哈希。`calls/` 保存分阶段响应、用量和输入指纹。报告不展示 API 密钥。
- `vNNN/scene.py.txt`、`preview.jpg`、`movie.mp4`、`trace.json`、`measurements.json` 和 `record.json` 分别保存程序、预览、成片、源帧、测量和版本判断。失败的版本只保留已生成的部分。配对图名为 `match-*.jpg`。
- `resume` 不覆盖旧任务。已完成的调用按指纹复用，已渲染的版本检查文件哈希。未决请求保留 .pending，不自动重发。进程中断且请求状态不明时，核查服务端记录，必要时用新目录重跑。不要删除未决标记来强制重发。终态 resume 只重建报告。
- calls 是调用次数上限。tokens 在每次发起调用前检查已结算总量，最后一次可能超过阈值。默认支持单源短视频，代理最大 220 MiB、单次输出最大 192 MiB。网络、镜像和磁盘故障可能中断任务。生成代码可能有错误，生产多租户隔离不在本分支范围内。

## 分支实验记录

本轮使用 DeepSeek Flash，创作与独立审核共用模型，审核使用单独的上下文。下表记录各次运行的实际终态。目录相对于本机的 `creator/data/lab-runs/`，新检出的仓库不含这些运行产物。公开课各行按开发顺序排列，运行期间代码和输入约束有变化。

| 目录 | 实验条件 | 选中版本 / 停止原因 | 调用次数 / tokens | 观察 |
|---|---|---|---:|---|
| wave | 12 秒正弦动画，带测量审核 | v001 / unchanged | 4 / 11,544 | 保留初稿 |
| wave-self | 同初稿，自检 | v001 / plateau | 5 / 29,890 | 后续候选未胜出 |
| wave-review | 同初稿，独立看图 | v003 / plateau | 9 / 40,667 | 版本选择器接受修改，后续无改善 |
| classroom | 30 秒公开课，直接调用原片 | v002 / plateau | 12 / 129,193 | 可播放，但段数、时长、去重、速度四项失败 |
| classroom-timeline | 程序按时间表贴片 | v003 / budget | 12 / 124,013 | 五项技术检查通过，两段却都集中在前约 6 秒 |
| classroom-cues | 增加与字幕对应的两个时间窗 | v003 / unchanged | 10 / 117,154 | 两段共 174 帧，7.25 秒，五项通过 |
| classroom-focus | 从上一行 v003 分出，增加字幕区放大图 | v001 / unchanged | 3 / 38,937 | 指出越界并建议裁剪，未产生新版本 |

unchanged 表示没有得到不同的程序，plateau 表示连续无改善，budget 表示达到运行预算。三者都不能当作验收通过。已核对七组导出文件与选中版本的 SHA-256，动画为 288 帧，公开课为 720 帧。三组动画的初稿视频哈希相同。分组调用量不含初稿生成，wave 包含生成，不能直接据此比较成本或判定哪个模式更强。

### 公开课暴露的三个问题

1. **片段放在哪里。** 仅检查取帧速度无法保证讲解与画面同步。示例把第一段限定在讲方程的 4–7.8 秒，第二段限定在讲交点的 20.4–23.8 秒。模型自行选择五分钟节选内约 1.5 秒和 271.5 秒的素材。实际输出从第 96 和 490 帧开始，按 24 fps 对齐。是否看清板书、镜头是否准确表现交点仍需看图复核。
2. **回看同一帧能否得到相同画面。** classroom-cues 的 v002 重用了已绘制的背景，多帧内容叠在一起。模型在 v003 修复。后来加入重复取帧检查，用旧版复现了失败，修复版在 1、5、13、21、26 秒回看通过。抽样仍可能漏掉其他时刻的错误。
3. **审核发现后能否改好。** 在叠字幕前检查底部 90 像素，将可疑时段放大并用红线标界，生成 `subtitle-zone.jpg`。classroom-focus 审核指出 12.2 秒和 26.9 秒的坐标轴、网格侵入字幕区，建议裁剪绘图区并复验。选中影片与输入影片哈希相同，这次只验证了问题定位和建议生成。两条意见涉及同一类缺陷，统计时应按根因合并。

### 下一轮如何判断系统有效

从多条未参与调试的初稿分别 fork 三组，固定相同模型、输入和预算，多次重复。先让盲评者独立记录初稿问题，再核对审核是否找对时间和对象、建议能否执行、复渲染后问题是否消失、有无新增缺陷。最后随机打乱成片顺序，比较讲解准确性、字幕可读性和原片与讲解的对应关系，同时记录实际调用量。当前样本只支持保留时间表、讲解时间窗和局部证据，尚不能证明独立审核稳定优于单模型自检。

## 验证

```powershell
& $py -m unittest discover -s creator/agent_lab/tests -t .
$env:LAB_DOCKER_TEST = "1"
& $py -m unittest discover -s creator/agent_lab/tests -t .
```

第二条测试路径包含真实离线渲染、时间偏移、字幕区检测、原片越界与两种合成模式，不调用模型。旧探针和实验脚本在 `creator/remotion/lab`，新入口不导入它们。旧样片、手工定位规则和历史评分也不作为运行依赖。
