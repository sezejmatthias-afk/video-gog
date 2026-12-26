# Video Gog 6.1.0 · 本机调用约定

## 6.1 逐镜制作

共 24 项注册工具。授权预览、票据与服务配置沿用下节。只讨论、明确仅剪辑或局部改图时不开放新工具。打开制作样片可用下列设置。修改授权后要重新预览。

```json
{"options":{"mode":"studio"},"permit":{"hybrid":true,"blender":true,"maxBlender":6,"illustrate":true,"redraw":false,"routes":{"S02":"blender"}}}
```

- 仅对本次范围内已有镜号传 routes。省略表示自动，api 直接生成，blender 先三维再生成，local 只保留工程及三帧，hold 暂留。已选优先复用，保护不解除。maxBlender 是 0 至 40 的整数，关闭 blender 后不安排新三维镜头。未传 hybrid 的旧客户端维持原流程。
- preview.production.routing 含逐镜建议、理由、轻量设置和途径。新建或改稿后，plan_routes 接收 `{}` 重新检查当前计划。shoot_routes 一次处理本任务中全部获准镜头，最多 40 镜。`{"choices":[]}` 使用现有判断，`{"choices":[{"shot":"S02","route":"blender","reason":"递接信封需要固定两人的位置"}]}` 仅调整自动判断的部分。人工选择与保护优先，模型不能突破本次上限。
- desk.routing 记录每镜状态、帧号、工程、缓存、说明以及汇总。模拟返回示意片，render 使用真实本地 Blender。illustrate 控制缺片模拟，redraw 控制新渲染首尾帧是否先重绘。只允许视频端收到静态图和文字。使用原首尾图时跳过对该图的重绘。图像编辑的参考图另按项目授权处理。
- 媒体服务需单独授权。发起前核对本镜全流程的次数与预算。外部响应不明时检查回执，等待状态用 poll_media 查询原任务，不盲目重发。逐镜模式不允许用 media_service 绕开图像或视频入口。本版验收只使用本机 Mock 和回环 HTTP，未向实际服务商发请求。

## 6.0 制作工具

仍用同源 POST /api/p/{id}/agent。前端管理预览票据与授权，拒绝直接来自外部应用的导演操作。模型只能在本次提供的工具表内传结构化参数。

- capabilities 返回完整注册表，涵盖参数、对象、产物、网络开销、影响、撤销和失败处理。preview 返回实际开放的 registry 与 production。本机模拟和 API 使用同一执行器，模型协议走 Chat Completions 或 Responses。options.mode 为 studio 时可以制作，显式只讨论要求优先。
- playhead 取全片毫秒，region 取镜内起止毫秒，rect 取归一化矩形。镜号按稳定 ID 匹配。permit.locks 是保护镜号集合，illustrate 控制缺片预演，repairs 为 0 至 5。stop 支持允许完成其余步骤、遇到错误立即停、首次样片后停止返工。limit、budget 约束媒体生成和分析提交次数以及估价总分数。每个服务声明 kind、id、model、price、count 和可选 voice，每个种类至多一个。轮询还受工具数与任务时限约束。
- read 中 desk 保存本会话创意与制作结果，mediaJobs 是本会话外发任务的可见字段。guidance 接收 run 和 note，不增权。adopt 与 discard 要求当前制作编号 run 和版本，采纳要求 confirm。settle 只供用户核对实付、补录原任务号或确认失败。远端状态未知时不重放。已确认的账单可手动记录分值。
- 预演与正式输出位于项目 runs/{run}。回导用同源 POST /api/reel-import，内容为原始 ZIP。仅接收选定的清单和受限哈希素材路径。目标为独立新项目。
- 图像使用 Images API 的 generations 和 edits，支持首尾帧、项目图卡和矩形蒙版，回包需要 data[0].b64_json。视频创建和查询沿用平台适配器，自动下载限授权同源，不匹配时手动导入。配音 POST /audio/speech 接收 WAV。转写 POST /audio/transcriptions 使用 multipart 的 model 和 file，解析 text。以上为基础地址已有版本前缀时的路径。
- 媒体证据 JSON 是工作台约定。POST /analyze 的 JSON 包含 model、kind、prompt、media。kind 取 vision、motion 或 audio，media 分别为 PNG、无声 MP4 或 WAV 的 data URI。预期返回 JSON 文本字段 text。图像审片还可使用支持图片的 Chat Completions 或 Responses。请先核对服务能力。多模态识别不自动写入结论，转写仅产生待核对的字幕候选。

## 5.1 兼容扩展

- read、rebuild、memory 可指定 ids、script、legacy、vision。prepare 按这些字段解析当前历史范围。切换范围不会删除历史。options.images 可取 off 或 supported，实际附图仍需要 vision 为 true。capacity 标明 assumed 或 confirmed。
- review 接受 run、rev、version、memoryVersion 和 items，在副本中重算选中修改的风险。apply 使用相同候选结构，需 confirm。新增镜头的 value 包含 title、action、camera、sound 和整数 length_ms。写入会核对保护状态和版本。重复提交同一 run、相同已采纳选择只读取既有回执。不同选择会拒绝。
- 本地项目变更历史保留 agentReceipt。项目写入前先保存同会话待结算记录。异常重启后，按 run、目标版本与编辑散列核对并恢复。不能证明成功时不重放。每轮模型请求使用独立幂等标识，未知状态需核对外部服务。

## 5.0 导演 Agent

入口 /?agent=1&project=项目编号&session=会话编号。内部同源 POST /api/p/{id}/agent 由工作台使用。默认 session 为 main。禁止以运行脚本替代用户完成真实服务授权。

- read 只读取当前状态、项目修订 rev、会话 version 和 memoryVersion。new 建独立会话。memory 维护固定记忆和当前摘要。archive 按页搜索，source 获取逐次记录，rebuild 返回本地重建的摘要草稿。
- estimate 和 preview 在副本上组装历史，不保存压缩。compact 仅在空闲时提交压缩。运行参数包括 window、threshold、output、effort、format、rounds、tools、seconds、timeout、budget 和 mode。scope 由 ids、focus、span、script、legacy、allowNew、vision 决定。route 须明确为 mock 或 api。
- start 只接受有效的预览 token、相同来源、会话及确认。预览有效期 600 秒，不提供密钥。一个项目只允许一个活动任务。pause、resume 和 cancel 绑定 run。执行过程只读取授权资料、调用明确列出的工具。review 状态下可按条目 apply 或 dismiss。写入校验版本和镜头保护状态，走项目原有历史记录。
- 项目内 agent/index.json 保存项目记忆和会话名。每个会话有当前状态及逐次原文记录。密钥仍由服务注册表管理。压缩次数无固定上限，最近 30 次压缩记录保存在状态内，界面显示最近 8 次。重启中断后须重新核对，不会自动收费。

## 绘图工作室

绘图工作室入口为 /?paint=1，可加 project 和 frame 定位项目和镜号。项目接口 POST /api/p/{id}/paint 仅供工作台同源页面使用，未开放外部自动生成命令。preview 为本机预览，confirm 经用户确认后使用一次性票据，status 只查询项目回执。确认不修改分镜绑定。中断后先查结果和账单，不自动重发。

4.3.1 的工作室页面按 route 指定 simulate（默认）、fill（本地双图合成）或 api（真实图像服务）。服务端不从缺失的路由推断 API。服务端核对本机预览与确认方式、修订号、选择的服务和模型以及图片散列。模拟只返回预览缩略图，确认保存前不写项目。模拟候选带 simulated 标识，art.paint.route 与回执保留处理方式。

项目 catalog 的图片版本使用 id@version。art.paint 保存本轮要求、来源版本、角色卡、参考图、尺寸、保护区校验结果与回执关联。项目 paint_cards 保存跨镜头角色参考。素材图、提示词和角色卡会随项目备份，请留意分享范围。浏览器中未完成的绘图草稿不在项目备份内。

随手记是个人工作台内的独立笔记。笔记和讨论不出现在项目上下文、项目备份或外部 Agent 命令中。调用文本模型需本人在工作台预览并确认。



使用原控制脚本连接同一个服务。单独的数据目录只供测试，须配合未占用的端口。服务启动器核对安装目录、版本、项目根目录。



```powershell

$python = Join-Path $env:LOCALAPPDATA "Programs\Video Gog\python\python.exe"

$control = Join-Path $env:LOCALAPPDATA "Programs\Video Gog\control.py"

& $python -X utf8 $control capabilities

& $python -X utf8 $control list

& $python -X utf8 $control show demo

```



## 方案、采纳、冲突



只在准备新方案时读取并固定项目 rev。以下 13 为示例值，不能直接套到用户项目。外部生成只能使用本地 Mock，offer 不生成文件，commit 只提交该次预检内容。预检十分钟有效，服务重启后须重新预检。任务仍记录在原项目，先查旧编号。



```powershell

& $python -X utf8 $control offer demo S01 --instruction '推进放慢' --rev 13

& $python -X utf8 $control commit demo '<offer.id>' --rev 13

& $python -X utf8 $control wait demo '<ids[0]>'

& $python -X utf8 $control edit demo '<含原方案版本的操作.json>'

& $python -X utf8 $control import demo S01 video '<本机MP4>' --rev 13

& $python -X utf8 $control run demo review --shot S01 --rev 13 --wait

```



候选完成后先让界面选片。编辑文件为一个 JSON 对象。例如 `{"op":"shot","shot":"S01","fields":{"end_ms":3200},"rev":13}`。采纳用 `select` 和 `variant`，撤销用 `undo`。过期写入返回 HTTP 409 或 CLI 退出码 2，附变更摘要。不要把新 rev 填到旧提议重发。



## 服务接口



本机 JSON 写操作带 X-Drama-Request 为 local。只读 GET /api/capabilities、/api/projects、/api/p/{id} 和 /api/p/{id}/shot-card?shot=S01。项目响应含 project、jobs、analysis、missing。时间单位为毫秒，源时间与镜内时间不同。时间线的 in/out 单位为成片帧。



- POST /api/p/{id}/patch 复用同一版本校验。支持 project、plan、add_shot、insert、split、move、shot、asset、rewrite、lock、select、undo、link、note、resolve、srt、subtitle、cuts、delete_lines、undo_cut、mix、beat、assistant、style、rate、manual 等。不要直接修改 JSON。

- POST /api/p/{id}/offer 携带 rev、shots、instruction、mode，返回本次涉及镜头、发送范围、次数、去重说明和预检编号。POST /api/p/{id}/commit 携带 id、rev。不能直接向 /task 传 generate。

- POST /api/p/{id}/task 携带 rev、kind 和所需 shot、variant 或 source_job。review、animatic、detect、transcribe、reframe、audition、preview、master、2k、qc、archive 及剪映任务会写入本地文件。draft 会建立一份独立剪映草稿，只有用户要求时才执行。

- /upload 使用原始文件流，query 包含 shot、name、kind、rev。仅导入授权素材。模型配置与远程续查使用本机界面。恢复副本中的远程回执仅供查阅。



本机服务依赖本机可信用户环境。Origin 和请求标记降低网页误调用风险，不能隔离同一 Windows 用户下的其他进程。不要暴露端口到局域网。出现 uncertain、remote_id 或同一签名已有任务时，保留原回执并停止重发。


## 3.0 增量

- control.py run 项目编号 scan --rev 版本号 --wait 执行本地扫描，增加 --episode "第 1 集" 可限定分集。episode-preview、episode-master 和 episode-animatic 需要明确传入 --episode。
- control.py offer 支持 --parallel 1、--budget 0、--after UNIX秒。外部控制端只能提交本机 Mock。查询原任务和模型授权仍在本机界面进行。
- edit 可提交 op=episode，带 name、ids 数组和 footage 开关。op=track 支持 video、voice、caption、line、music、ambience、effect、order。时间为整数毫秒。order 用 to 表示从零开始的位置，分集时传 episode。undo_track 只撤回紧邻上次的轨道编辑。
- 本机读取 /api/p/项目编号/stamp 获取 token。项目响应包含 hashes。POST 同项目 sync 时传 token 和 hashes，仅取回更改的 s 镜头和 j 任务，按新 hashes 的键顺序重建。无变化返回 same=true。

## 3.1 本机检查

GET /api/environment 运行本地环境检查。GET /api/p/<项目编号>/inventory、history、charges 分别查询素材、版本目录和生成费用。费用中空值表示未知。版本恢复、费用登记和导演改片由创作者在工作台核对后操作。先读取当前版本。禁止把预估写作实付或通过外部工具跳过确认。

## 3.1.1 模型协议

服务、模型列表与默认值在工作台「设置」中管理。获取目录、测试模型及导演请求均由本机工作台页面操作。请求预览会显示所选协议与模型。自动化调用仍限既有本机操作，视频生成仅可使用本地 Mock。不要把 API 密钥写入项目、日志或参数快照。
