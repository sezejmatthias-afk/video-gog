'use strict';
const guide=[
 ['setup','模型配置教程','settings','setup',[
 '先给 AI 导演配一个文本模型。看服务商文档里的请求路径，结尾是 /chat/completions 就选 Chat Completions，结尾是 /responses 就选 Responses。',
 '填服务名称和服务商提供的 API 地址（Base URL）。在「API 密钥」粘贴密钥，或填已设置的环境变量名，二选一。图中地址和模型 ID 仅作示例。',
 '点「获取模型」，确认地址后在「默认模型」里选一个。没有列表时，在「手动添加模型 ID」填完整 ID，点「添加」。勾选「设为文本默认服务」，点「保存服务」。'],
 '只体验本地分镜、Blender 片场或 Mock 试片时可直接看下一章。请只向可信地址发送密钥。不要把密钥写进提示词、网址或截图。更换服务商时请点「＋ 新增服务」，保留原配置。'],
 ['notes','随手记与 AI 讨论','notes','notes',[
 '点左侧「随手记」或按 Alt+N，再点「新建笔记」。窄窗口可先点左上角的列表图标。随手记支持跨项目使用，没配置模型也能记。',
 '选「笔记」「软件建议」或「灵感」，写下正文。标题可留空。看到「已保存到本机」即可关闭。点「标记当前位置」可在本机附上页面或项目和镜号。',
 '点「和 AI 讨论」，选文本服务和模型，输入问题或选「整理成修改建议」。点「预览发送」，核对文字和服务商后再点「确认发送」。每次请求可能计费。'],
 '每条笔记独立保存讨论。默认带上本条最近的成功对话，最多 6 轮、合计 12000 字，可取消勾选。正文最多 5 万字，参与讨论时最多 16000 字。位置标记、其他笔记、项目文件不会自动发给模型。导出 Markdown 会包含位置、笔记和讨论，分享前请核对。笔记默认保存在 %LOCALAPPDATA%/Video Gog/data/notes.sqlite3，独立于项目备份。'],
 ['home','从一句话开始','home','start',[
 '双击 Video Gog，在首页选「短剧创作」。有成片要修改时选「已有视频」，再点「附件」导入 MP4。',
 '在输入框写下故事。例如“雨停后，女孩去车站送一封信，发现收信人是十年后的自己。”再补一句“结尾温暖，少对白”。',
 '把画幅设为 9:16、时长设为 60 秒，点「先出方案」。核对各镜的动作和对白后，点「确认方案，建立分镜」。'],
 '手动设置的画幅和时长优先。展开「更多选项」可重新启用自动识别。初次方案由本地规则生成。配置文本服务后可点击用模型拆剧本。车站来信有专用示例，其他故事按正文分段拟定初稿。勾选采纳，直接改写动作、运镜和声音，取消勾选会忽略这一项。保存草稿可稍后回来。确认只建立分镜，视频要另行提交。'],
 ['brief','编写分镜与有声预演','brief','board',[
 '在分镜表选镜。按集场改写只更新勾选的分镜文稿，可填写续写内容。剧本与规格保留剧本原文。',
 '拖动镜长后检查总时长、对白超时、人物和道具连续性。有原片时取用区间决定实际片长，滑杆只改计划。',
 '点有声预演，等任务完成后在分镜表上方播放。没有选片时按首尾帧、参考图或文字卡替代。可在审片页录临时对白，在剪辑页导入配乐。'],
 '每镜有稳定编号，插入、拆分或调序不会重编旧镜。修改后点保存本镜。已通过的镜头可以锁定，解锁后才可改动。没有素材时预演可能安静，预演 MP4 带标识，不能代替正式导出。'],
 ['library','同一人物的年龄与造型','library','library',[
 '先添加人物，导入参考图，再新增造型。给同一人关联不同年龄、服装、声线和定妆图。场景和道具也能独立入库。',
 '点击引用的集号、镜号可回到分镜。查看引用与换版会先列出影响范围，只勾选需要更新的镜头。定稿和锁定的引用保持原版本。',
 '回到项目，在动作、提示词或导演对话中输入 @，选择造型、道具、场景、镜头或某版候选。分镜的参考素材里可勾选多份、注明借鉴元素和主参考。'],
 '素材库按项目组织，可跨集使用。关系视图在分镜页的更多里。参考图需要先导入本项目，图片路径丢失时请用原文件重新定位。'],
 ['generate','先试一镜，再批量提交','generate','generate',[
 '查看高风险镜头和理由，点选这镜或自行选镜。检查并保存动作、对白和画面设置。',
 '选择服务和模式。只试这镜会先列出实际提示词、外发素材、接收方、次数与已知费用。点确认提交才执行。Mock 使用本机占位视频。',
 '试片通过后再选择待生成镜头。相同任务、锁定镜头和已通过镜头将跳过。要单独变化可选另做一版。也可导出镜头卡，手动导入 MP4。'],
 '接上一镜使用上一镜选区的最后可见帧。手选帧可换时间，换片或裁短后可保留原帧或更新参考。保留原帧会解除跟随。服务不支持时可导出参考图。没有自动重拍。'],
 ['director','让 AI 导演只改当前镜头','shots','director',[
 '打开右上角 AI 导演，核对集、镜号、候选、版本与时间区间。先保存手动编辑，再提交问题。',
 '填写具体要求，例如“保留表情、对白和配乐，只让镜头推进慢一点”。本地讨论会说明可行性和对切点的影响。查任务可看真实进度。',
 '选择预检单镜候选，或自己调整剪辑点。合成画面的运镜与演员无法直接拆分。独立数字推镜可从原始选区重新设置两端缩放，不改变播放速度。'],
 '本机规则仅能解释支持的操作。圈选用于定位，模型没有局部修补能力。我的风格需明确保存，清空后保存即可停用。返回项目后以项目版本和任务记录为准，旧建议需要重新讨论。'],
 ['shots','审片、圈选与入出点','shots','review',[
 '在底部切换镜号，选择候选。原片播放器可逐帧步进，12 帧审片图用于查找明显跳切，仍需实际观看。',
 '右侧输入源片入出点，区间包含入点、不包含出点。字幕和对白起点以镜头起点为零。保存后切回此候选，恢复本次入出点。',
 '暂停后点圈选批注，在画面拖动，再填写时间和问题。批注可带入 AI 导演。切换候选不会把圈画贴到另一版，范围落在裁切外时显示当前未使用。'],
 '循环区间可在批注与时间选区中指定。裁切或换片后检查字幕和声音是否越界。使用“已人工复核选用版本”记录镜头通过。'],
 ['compare','同步比较、采纳和撤销','shots','compare',[
 '有两份以上候选时点 A/B 对比，分别选版本。两侧按各自入点对齐。',
 '点联动播放，拖动共同进度条。较短一侧到出点后停帧，选区回放可循环。听 A、听 B 或静音。',
 '展开设置差异，确认后采纳。审片页的撤销选片恢复上一次选择。候选来源与评分可查看快照和还原生成草稿。'],
 '候选保留原文件，手动导入的视频可能没有模型参数。相同设置不保证复现同一画面。'],
 ['cuts','按画面拆分已有视频','shots','cuts',[
 '在已有视频的更多选项勾选按镜头拆分，或在审片页点按镜头拆分。自动检测仅建议画面切换。',
 '对照缩略图与时间码，用前后回放检查，按一帧微调或删点合并。自动检测不可用时用播放头或秒数手动加点。',
 '确认后生成使用同一源片时间区间的镜头。可撤销最近一次拆镜或删段。已修改相关片段时请先保留备份。'],
 '剧情分场需要自行决定。高运动、渐变和短闪切可能误判或漏检。默认只引用原片，不另存每段视频。'],
 ['lines','按台词定位、改字和删段','shots','lines',[
 '点按台词查找。可通过导入 SRT 读取源时间轴字幕，也可对带原声的视频进行本机离线转写，完成后重新打开并核对 SRT。',
 '按台词或说话人搜索，点击时间码定位。用时间和前后句区分重复台词，勾选多句试听。说话人需要手动确认。',
 '只改字幕会保留原片和切点。预览剪掉片段会列出连带影响，试听保留的源片段，确认后可撤销。'],
 '剪掉片段会同步缩短画面和镜内声音。全片配乐起点不变，请复听后续衔接。转写依赖本机已有的中文模型，无法使用时可导入 UTF-8 SRT。'],
 ['timeline','混音、对白避让、节拍与剪映','timeline','mix',[
 '在审片页导入独立对白，剪辑与剪映里添加配乐。混合原声无法直接分轨。启用分层混音后可独立导入环境音和音效。',
 '调节音量、淡入、淡出和静音。设置配乐起点与源区间，保存混音。试听避让前后会输出两条音频，独立对白有声区间会压低配乐。',
 '更多里的节拍可分析本地音乐，手动添加、校准、隐藏，或只清除自动标记。节拍只建议空闲切点，不移动锁定镜头和对白。'],
 '先生成 720p 预览检查节奏。剪映交接可生成独立草稿或打包素材，保留本地素材位置。剪映保存后格式可能不可读，可导出 MP4 再导入复检。导出带高级混音的母版以工作台试听为准。'],
 ['qc','检查和导出成片','qc','master',[
 '每镜选片后导出 1080p。低分辨率素材可先逐镜 2K 精修，选用精修版再按 30 fps 导出 2K。导入成片可按需统一为 48 kHz。',
 '运行质检。检查规格、切点、标识、语音字幕、速度。资料缺失时显示未检查。如转写超出字幕或片尾，请按复听按钮核查。点时间回看问题，回审片页修正，再重新导出检查。',
 '实看画面并实听声音，记录复核结果，再归档交付。ZIP 含版本、引用、字幕与适用质检报告。修改时间线后可在任务里找到旧版母片。'],
 '按项目选择片头标识、供应商限制、古装复核提示和高规格归档。自动检查不能确认剧情和美术效果，字幕不符请先听原声。'],
 ['settings','选择协议与配置模型','settings','settings',[
 '在「设置 → 文本」点选 Chat Completions 或 Responses。填写服务商的 API 地址，核对下方的 POST 和 GET 路径。API 密钥与环境变量名二选一。',
 '点「获取模型」读取目录，搜索并下拉选择默认模型。未开放目录时，可手动输入完整模型 ID 并点「添加」。可添加多个模型。',
 '点「保存服务」。新服务会显示在左侧。可先点「测试模型」发送一条简短文本，服务商可能计费。保存本身不会调用模型。'],
 '可填基础地址、带 /v1 的地址或完整接口路径。自定义路径可在高级设置里修改。仅在可信服务填写密钥。视频可用 Seedance、JSON 任务或本机 Mock。图像使用 Images API。关闭窗口后后台任务仍可继续，超时先核对原任务编号。'],
 ['recover','自动保存与崩溃恢复','brief','autosave',[
 '输入首页创作要求、方案、项目资料、分镜、导演问题、批注文字或混音设置，表单会把草稿保留在当前窗口使用的本机浏览器配置中。',
 '刷新后检查“已恢复本机草稿”。下次从同一个入口启动，可从首页找回项目草稿。文件附件需要重选，密码、未完成的录音和鼠标圈画不在草稿中。',
 '点保存本镜才会写入项目。版本有变时先核对差异，再选择重新编辑或舍弃。'],
 '桌面窗口和普通浏览器各自保存草稿。清除网站数据会移除未提交的草稿。保存项目后可在我的项目做独立备份。'],
 ['adviser','连接文本模型拆解剧本','settings','adviser',[
 '先在「设置 → 文本」添加一个 Chat Completions 或 Responses 服务。回到项目，在初次方案中点「用模型拆剧本」。已有分镜时，从 AI 导演进入「模型讨论本镜」，选择要使用的服务。',
 '在「本次使用的模型」里下拉选择模型，可补充创作要求。更换本次模型会保留设置页的默认值。',
 '点「预览请求内容」，核对协议、地址、模型、导演指令与剧本文字。点击「同意发送这次请求」后才会发起一次调用。'],
 '本地规则不需要密钥。服务需要返回约定的 JSON。读到模型回复后可不采纳，或存为待审方案。单镜讨论可只留记录或更新当前镜头。费用以服务商为准，超时先核对用量。'],
 ['episodes','分集制作与跨集复用','brief','episodes',[
 '分集管理列出各集选片进度。分集交付可单独预演、预览或导出 1080p，有缺片时正式导出会被拦截。',
 '输入新集名，使用已有集名会追加镜头。集名下拉可在全剧与单集之间切换。',
 '展开复用已有分镜，选择镜头。可一并引用候选、对白和字幕。新镜有新编号，剪辑点、选片、批注和锁定状态相互独立。'],
 '画幅、人物库、全剧背景音轨和项目资料共用。分集混音从零点开始。剪映、全剧母版及成片质检仍按全剧顺序执行。请在任务中按集名查看产物。'],
 ['match','检查角色和道具连续性','brief','match',[
 '点击连续性，对照同一场景前后镜的人物、场景、造型、道具版本与起止状态。跨集会对照同一人物同年龄的造型。',
 '点击看前镜或检查本镜，打开分镜核对引用。在素材库创建新版本时只勾选受影响的镜头。',
 '合理的剧情变化可以记录原因。选片或引用变化后重新核对，旧说明仍与原检查对应。'],
 '自动对照依据已登记资料。请把角色关联到造型，填写年龄和服装，明确镜头的集与场。剧情意图和真实画面仍需人来判断。'],
 ['queue','预算、并发和夜间排程','generate','queue',[
 '在镜头生成页点选择待生成镜头，逐个勾选。锁定、已通过和已有相同任务会被跳过。',
 '选择本批 1 到 4 路并发，可设置本批金额上限。单价在视频服务中填写，按计划秒数估算。若设上限而单价未知，会阻止提交。单价不影响服务商实际计费。',
 '选择本机日期时间或今晚 23 点，预检后再确认。保持电脑开机、服务运行。任务页可取消尚未提交的镜头。'],
 '关窗后服务仍运行。重新启动会恢复尚未发出的排程，超过 6 小时或镜头、服务已变会停止。远程任务查到结果后释放名额。可明确勾选按原编号自动查询并取回视频，最多 6 小时，出错后转为手动续查。提交状态未知时不会自动重发。确认失败后可回到本镜重新预检。'],
 ['tracks','多轨时间线与拖动裁切','timeline','timeline',[
 '在时间尺上点击或拖动定位。用逐帧按钮细看未混音的原片，放大后更容易精确操作。全剧和单集可以分别查看。',
 '拖动画面中部调序，两侧把手调整取用区间。已通过或锁定的镜头受到保护。拖动后立即保存，下一次项目更改前可点撤销拖动。',
 '对白、字幕、字幕稿和配乐可移动或裁切。独立环境音与音效导入后也会出现。同步原声跟随画面。'],
 '首次移动背景音轨会询问是否启用分层混音。配乐按选段播放一次。生成预览检查实际混音、字幕和镜长，源素材不会被覆盖。'],
 ['scan','智能审片与口型复听','shots','scan',[
 '点击智能审片，选择扫描。只在本机处理已选片段，按当前全剧或分集范围运行。检查突然变色、静止、闪变、反向抖动和跨镜色调。',
 '展开逐镜检查范围。正脸或声音不足时嘴部检查会显示未检查。可圈定嘴部并在批注中写“口型”，让程序对照有声区间与该区域的活动。',
 '点击时间跳回源片，结合前后画面和原声判断。道具可圈选后检查颜色跳变。换片或改选区后重新扫描。'],
 '本地抽样可能漏掉短暂变化，旁白、定格和有意切镜也可能触发提示。它不能鉴定人物身份、音素同步或剧情穿帮。请人工实看实听。'],
 ['projects','备份、恢复和缓存','projects','projects',[
 '打开项目后进入我的项目。等本机任务完成，再点备份当前项目。项目、素材与任务记录一起保存到本机。',
 '在备份列表中点恢复为新项目。校验通过后会打开新编号的副本，原项目保留。损坏文件会被拒绝。',
 '清理缩略图缓存会先显示文件数量和大小。仅移除可重建的视频缩略图，原片、候选、参考图与历史母版保留。'],
 '备份不含全局服务密钥或剪映软件中的工程。恢复副本中的远程回执供查阅，续查请回原项目。'],
 ['jobs','查看任务和取回文件','jobs','jobs',[
 '打开要查看的项目，在左侧点「任务」。先核对顶部的项目名，列表只显示这个项目的记录。',
 '按任务名称、镜号和时间找到对应记录，核对状态和版本号。图中 r21 表示提交时的项目版本。',
 '在已完成的任务下点「视频」「报告」或「交付包」下载文件。只想取回成片时，找到导出任务，点「视频」。'],
 '旧版母片保留在原任务里。更改分镜或混音后要重新导出，新文件会出现在另一条任务记录中。要取消尚未提交的排队镜头，找到该行的「取消排队」。'],
 ['peek','先看候选，再决定是否采纳','generate','candidate',[
 '在「镜头生成」选中镜号，点「已有候选」中的 v01 或 v02。核对预览窗口标题里的镜号和版本。',
 '播放候选，拖动进度条核对画面。关闭预览，项目仍使用原来的选片。',
 '确定要换片时点「采纳」，在「审片与选片」检查新的入出点、对白和字幕。'],
 '有两版以上时，可到审片页使用 A/B 对比。已锁定的镜头需先解锁才能换片。'],
 ['planedit','用一句话修改时间线','timeline','plan-pair',[
 '点「导演改片」，输入“第3镜缩短两秒，第5镜换用第二版，配乐结尾淡出”。点「核对修改范围」，检查镜号、候选、配乐和全片时长。',
 '点「生成前后对比视频」，等待本机渲染结束。点「同步播放」和「切换试听」比较两个版本。换片后要检查对白、字幕和相邻切点。',
 '确认满意后点「确认应用全部修改」。修改会一并保存。要还原时，点击左上角撤销或在输入框外按 Ctrl+Z。'],
 '使用稳定镜号，如第3镜指 S03。接受缩短、延长、指定时长、选择候选和配乐淡出等本地指令，未识别的句子需要重新表述。对白已混入原声时，裁切或换片无法单独保留原声。'],
 ['global','批量改文稿或人物服装','brief','bulk-diff',[
 '点「全剧修改」。选人物服装并填写人物名与服装说明，也可选画面动作、场景等字段，填写查找原文和替换内容。',
 '预览列表左侧为原文，右侧为新文稿。检查所有匹配镜号和跳过提示。已复核或锁定的分镜保留原文。',
 '核对后点「确认应用全部修改」。在分镜表抽查角色描述，回素材库核对已关联造型的新旧版本。'],
 '文稿或造型描述更新不会重绘现有视频或参考图。人物名称尽量完整，避免同名或部分匹配。请先复核引用，再决定是否重拍。'],
 ['billing','按集和镜号核对生成费用','jobs','cost',[
 '打开项目后点「任务」里的「生成费用」。用分集和镜号筛选记录，默认查看整个项目。',
 '核对任务次数、发起次数、预估金额和实付小计。未提供单价或金额的记录会单独标明。',
 '对照服务商账单，在对应任务中点「登记实付」。填错可点「更正实付」，清空金额恢复为待核对。'],
 '这里统计视频生成记录。实付按手工登记汇总，本机 Mock 记为零元。预估按计划时长和配置单价计算，含排队任务，未查询外部账户。'],
 ['assets','找出重复、闲置或缺失素材','library','inventory',[
 '在「素材库」点「素材检查」。重复引用表示多个位置共用文件，相同内容表示不同文件的内容摘要一致。',
 '点「未引用」查看当前项目中未直接使用的素材。核对文件路径，旧版本或剪映仍可能需要它们。',
 '点「缺失」。有原文件校验记录时点「重新定位原文件」，选择与原件内容一致的文件。'],
 '检查只读本项目。这里不会批量删除原片。文件不符会拒绝重新定位，换用不同素材请手动导入新候选。'],
 ['history','多步撤销、版本对比与另存为','brief','versions',[
 '先保存当前编辑，点「版本管理」。输入方便识别的版本名，点「保存命名版本」。',
 '修改后点「对比当前」，核对分镜、片长和候选。想同时保留两条创作路线时，点对应版本的「另存为」。',
 '恢复后还可以撤销。输入框外按 Ctrl+Z 撤销、Ctrl+Y 重做，输入框内仍编辑文字。'],
 '保留最近 30 步工程编辑。导入新素材或任务生成新候选后重新开始记录撤销步骤。命名版本保留工程状态，引用本地素材。另存为会复制文件并生成完整备份，请留出空间。'],
 ['diagnosis','检查电脑环境和模型文件','settings','health',[
 '进入「设置」，点「环境检测」。先看 Python、FFmpeg 和 FFprobe 是否就绪。缺少媒体组件时，从 Windows 开始菜单打开「Video Gog 媒体组件」，可下载或选择离线包。',
 '查看显卡、CUDA、RIFE、SPAN 和 Whisper 的检查结果。检测过程中可以关闭窗口继续操作。',
 '导出长片前检查项目盘剩余空间。调整环境后点「重新检测」。'],
 '检测不会调用付费接口，不下载模型。识别到本地模型文件不能保证所有素材都能顺利完成推理。']
];
guide.push(
 ['direction','让导演拆解剧本','brief','direction',[
 '首页输入故事或添加 TXT、MD、DOCX、PPTX、文字版 PDF 附件，选画幅和时长，点「先出方案」。文档在本机提取正文。',
 '「采用推荐」会按本地规则填入方向并重排镜长。也可手动修改，保存方案草稿后再点「用模型拆剧本」，核对发送范围。',
 '检查剧本与节奏。确认建立分镜时会将人物、场景和道具归入素材库。也可点「确认并生成白模预演」，本机连做建镜、摆位和合成，单次最多 24 镜。'],
 '剧本限 5 万字，单份文档限 20 MB。扫描件需先识别文字。本地模式按分句和关键词起草，复杂剧情可连接文本模型。拍摄需另外确认。'],
 ['production','导演台与逐镜提示词','brief','production',[
 '打开「剧本与分镜」，上方导演台提供分镜总览、场记检查、定妆与场景、3D 构图、Blender 片场、批量制作和开拍清单。',
 '从分镜表选镜号。可以在一张卡里查看缩略图、引用数、时长与拍摄进度。',
 '右侧可以直接编辑完整视频稿和图像稿，点「保存本镜」。AI 改写会先预览请求，再展示逐项差异。'],
 '手写视频稿会替代自动拼接内容。单次另做一版的要求会作为本次附加指令。在「历史」中可恢复最近 12 次编辑前的手写稿。'],
 ['overview','总览与批量白模分镜','brief','overview',[
 '从「分镜总览」点「批量白模分镜」，勾选缺构图的镜头。每批最多 24 镜，使用本机浏览器渲染。',
 '点击画面进入对应镜头，展开实际视频提示词查看整段。用「3D」修改构图，用「试拍」核对服务和生成方式。',
 '点「海报与封面」选择本集画面、片名和比例，下载 PNG。分镜表可单独导出为 JSON。'],
 '白模图会保存在本机图库并用于分镜预览，不替换选片或首尾帧。批量处理跳过已有画面及受保护的镜头。'],
 ['paint','AI 绘图工作室','paint','paint',[
 '进入工作室，选项目或点「新建画册」。默认使用「本机模拟」。在「文生图」点「试用示例」，可先看样图再点「保存模拟图」。模拟不用密钥，不调用模型，没有模型费用。',
 '在图库选图或导入底图。局部重绘时，珊瑚色表示可修改区域，可涂抹、框选、擦除和反选。「扩图」可设置四边像素。本机模拟用镜像延展边缘，「本地合成」可用另一张图填充。',
 '对话改图或局部重绘时，输入「暖色」「冷色」「提亮」或「黑白」，点「预览模拟效果」。模拟只用山湖样图、调色和镜像演练流程。要按完整描述生成画面，先切换到「图像 API」，核对实际文字、图片、蒙版和费用后再确认。'],
 '模拟图会标注在图库和回执里。取消预览不入库。角色卡可保存 1 至 3 张定妆图与特征说明，底图和参考图合计最多 4 张。模拟只核对选图，真实角色效果取决于模型。API 可附带当前分支上最近 4 轮 API 要求，遇本机处理记录即停止。导入素材和保存候选会开启新的项目撤销记录。'],

 ['wardrobe','定妆选角与场景图','brief','wardrobe',[
 '点「定妆与场景」。批量选择缺图的美术资产，检查每项图像提示词。每次最多 8 张，按顺序请求。',
 '也可导入已有图片。连接图像服务时在「设置 → 图像」选择 Images API，图片需要以 b64_json 返回。',
 '在资产卡点「选图定稿」，选定后创建新版本并确认影响范围。锁定或已通过的镜头保留原引用。'],
 '单镜生成分镜图时可勾选最多四张参考图。白模构图可作为参考，参考图重绘需要服务支持 /images/edits。图像服务不会自动修改已生成的视频。'],
 ['staging','3D 摆位与首尾帧','brief','staging',[
 '选中分镜并保存文稿。在「3D 构图」切换首帧、关键姿态、尾帧，可沿用上一镜尾态或把姿态复制到下一帧。',
 '调整布景、人数、道具、人物关节和机位。拖动画面旋转，滚轮调整距离。连接文本服务后可点「AI 调度」预览机位提案。',
 '保存构图记录三组参数。将当前画面存入图片库或直接设为首尾帧。要获得写实效果，先去「生成分镜图」选定参考图重绘。'],
 '内置 1 至 2 个白模人偶和四种布景，要导入三维模型请切换到 Blender 片场。只导出静帧。图片可以约束姿态，无法保证中间动作完全一致。'],
 ['scriptcheck','场记复核与开拍','brief','scriptcheck',[
 '打开「场记检查」，看本集逐镜基础检查结果和风险。检查动作、机位、道具衔接、声音、对白和镜长。',
 '按镜号回到文稿手动修正。带有修改建议的项目可勾选采纳，原稿与新稿左右对照。',
 '连接文本服务后，点「交给 AI 导演复核」。选定镜头和要求，确认请求后选择要写回的修改。'],
 '每批最多 40 镜。导演建议不能直接启动拍摄。开拍清单可进入单镜试拍、批量预检和审片。视频分组的 Seedance 使用整数秒镜长，首尾帧模式只提交两张图片和文字。']
);
guide.push(
 ['filmset','Blender 片场快速上手','brief','filmset',[
 '打开「剧本与分镜 → Blender 片场」。点「体验动作迁移」，把示例信使 GLB 与挥手 BVH 复制到本机项目，先看调度草稿。',
 '点击对象编号或摄影机，拖动时间条到指定位置，拖动俯视图中的对象，或编辑右侧坐标。变更参数自动建立关键帧。也可从「3D 构图」转到 Blender。',
 '点击「三帧预览」保存本镜并渲染首、中、尾。需要精确选帧时先拖动时间条再点「渲染当前姿态」。任务可以在后台运行。'],
 '片场通过本机 Blender 后台进程工作，尝试从 PATH 或 Blender Foundation 的常规安装目录查找，无需插件或 Codex。重新安装时可用 VIDEOGOG_BLENDER 指定其他 blender.exe。俯视图仅示意走位。'],
 ['filmasset','模型导入和跨项目复用','brief','filmasset',[
 '从「导入 3D / 动作」选择可信的 BLEND、GLB、内嵌 glTF、FBX、OBJ、PLY、STL 或 BVH，单个文件限 1 GB。资产库显示几何体、骨骼、尺寸和片段。',
 '点「加入镜头」新增对象。也可在现有轨道的「模型」栏替换。选「用作场景」保留现有对象，含摄影机的工程可「独立回读」。',
 '将动作给当前带骨架的角色，或从「跨项目复用」把其他项目的模型、动作、角色与图片复制到本项目。来源不会被修改。'],
 '推荐打包贴图的 GLB 或本地化的 BLEND。OBJ 仅读取几何，外部材质、插件、缓存、链接库、复杂合成及驱动可能无法还原。导入不执行随文件附带的脚本。'],
 ['filmmotion','动作迁移与道具交接','brief','filmmotion',[
 '选中对象并指定带骨架的模型。无绑定的网格只会整体移动、旋转和跟随。内置关节人偶可以选站立、迈步、挥手、递出、接取等姿势。',
 '在「骨骼动作源」选择 BVH 或带动作的模型。可选择片段、起止帧和循环次数。入点和出点按镜长百分比填写，勾选根位移后注意与轨道移动叠加。',
 '展开骨骼映射。先按骨骼名称和常用别名自动匹配，必要时每行填 源骨骼=目标骨骼。试用「双人交接」查看右手跟随与交接点，先保存要保留的调度。'],
 '每镜最多 12 条对象轨道，每轨最多 40 个关键帧。不同骨骼轴向、静止姿势、身体比例可能造成滑步或穿插。可打开 Blender 精修。AI 调度只接收文字和关键帧数据，先写入草稿。'],
 ['filmrender','静帧、小样和 Blender 精修','brief','filmrender',[
 '任务中打开渲染结果。三帧预览用于检查机位，动作小样约每秒采样 12 帧，逐帧小样按项目帧率生成，动作小样单镜限 20 秒。Cycles 精渲三帧使用 CPU，耗时较长。',
 '点「绑定首尾帧与构图」，或给一张图指定用途。回到「生成分镜图」可以重绘，再到开拍清单核对。小样留在本机，视频模型按所选方式接收图片和文字。',
 '点「在 Blender 中打开」会启动编辑副本。精修后另存并打包外部资源，用「导入 3D / 动作 → 资产库 → 独立回读」取回对象、动画及摄影机。'],
 '修改调度、片长或画幅后需要重新渲染才能直接绑定。静帧可以约束关键姿势，中间动作仍由所选视频模型生成。'],
 ['filmflow','批量制作、临时配音与展映','brief','filmflow',[
 '在「批量制作」选「编排与批量渲染」，确认待拍镜头。每批最多 40 镜，已有调度优先。勾选完成后合成，生成全片预演，任务失败请检查对应分镜。',
 '「本机配音」使用 Windows 离线语音。选择发音人和语速，修改试听文字。任务完成后试听和勾选采纳，超长对白默认留待修改。先采纳配音再制作展映包。',
 '整片来源可选已完成的成片或自动合成。自动合成依次采用选片、当前动作小样、静帧或分镜卡。下载 ZIP，全部解压后打开 index.html，可按镜头跳转。'],
 '本地展映不会上传或发布作品。压缩包包含影片和播放器，分镜标题随播放器显示。真实云端拍摄需在设置中配置服务并在开拍清单单独确认。']
);
guide.push(['agent','导演 Agent','agent','agent',[
 '选项目后，在「已选」里限定分镜。先用「本机模拟」试试「补齐空项」。也可新建项目，输入一段故事并拆成分镜。点「预览任务」，检查选区、资料、工具和预算后开始。',
 '默认「协作确认」保留草案。在「对比并采纳」里逐项改写、勾选，再点「复核所选修改」查看问题增减。采纳后有写入回执，可撤销。「仅讨论」只读。「仅自动补空」只填空白机位、声音和提示词，发现新增风险时改为手动确认。',
 '先在「运行设置」核对模型容量、推理强度、轮数和预算。未配置的 API 窗口暂按 16,384 估算。默认 100,000 Token 自动压缩，小窗口提前触发。镜头组合、剧本、旧讨论或附图范围不同时，历史和摘要独立保存。共同设定请写入「项目记忆」，跨范围引用请用「查阅原文」。'],
 '本机模拟用规则演练流程，不运行模型。要真实推理，请在「设置 → 文本」配置 Chat Completions 或 Responses，返回这里选服务和模型。支持图片时在「运行设置」开启图片能力，再到「已选」中单独允许附图，最多 3 镜，每镜仅发选片首中尾缩略图或已有首尾图。预览中可核对外发地址和具体内容。']);
guide.push(
 ['reelstart','用对话做第一条样片','agent','reelstart',[
 '在「导演 Agent」新建或打开一个项目，点「制作样片」。新手先选「本机模拟」。这会进入「授权范围内自动执行」，检查已选镜头和是否包含剧本。',
 '写清画幅、时长、人物和你想保留的东西。例如“用现有女主和老宅拍 60 秒竖屏悬疑短剧，先给我两个思路，别急着生成”。这一步只讨论。',
 '打开「制作授权」。想免费试流程就允许缺片时绘制预演。已有素材时可说“只用现有选片直接剪辑，复查字幕”。先勾选本集全部镜头。',
 '预览并确认。收到两个方案后，点「采用方案2」，补上“母亲先听见钥匙声，按这版出样片”，再预览并开始。播放后满意再采纳。'],
 '本机模拟有两套悬疑演练情节，用程序绘制示意画面并合成配乐、环境声和音效。未导入录音时只有对白字幕。自由剧情创作需要配置文本模型。'],
 ['hybrid','逐镜选择 Blender 或 API','agent','hybrid',[
 '在「导演 Agent」打开有分镜的项目，选「本机模拟 → 制作样片 → 制作授权」，开启「导演按每镜内容选择 Blender 或 API」。没有分镜也可先让导演建镜。只讨论不制作。',
 '勾选允许启动 Blender。4 GB 轻量设置默认最多 6 镜，逐个在后台渲染首、中、尾三张静帧，长边 640 像素。可展开「逐镜指定方式」，把单镜改成直接生成、Blender 后生成、仅渲染三帧或暂不制作。',
 '说“按每镜内容出样片，保留已有选片”。点「预览任务」看建议和原因。简单镜头直接生成，走位、递接和跟拍优先预演。已保存的片场调度及白模机位优先。超出上限或渲染失败会停留在该镜，不自动换收费方式。',
 '点「开始本机模拟」。本机 Mock 真的调用 Blender，不请求模型。重绘用调色模拟，复杂镜头用三帧定时展示，检查节奏后再决定是否生成。逐镜结果能看原始关键帧、下载 .blend。采纳前不会更改原项目。',
 '使用真实服务时先选文本模型，再到「制作授权」单独授权视频。开启重绘还要选图像服务，每镜至多两次。图像编辑可附本镜引用的图片，视频制作只交文字和首尾静帧，不上传动作小样或三维工程。检查预算和调用上限，异步任务按原编号续查。'],
 '希望完全不启动 Blender 时取消勾选。已选片自动复用。需要验证连续动作时，在片场打开调度并看「动作小样」。仅有关键帧不能保证模型精确复现动作。'],
 ['reelcut','只改一个镜头的两秒','agent','reelcut',[
 '先采纳样片。点时间线 S07，暂停在第 7 镜。用「定入点」「定出点」限定镜内时段，也可以直接说“只改第 7 镜最后两秒，声音和总时长不变，用本地剪辑试两版”。',
 '预览后开始。点「原版」「A 版」「B 版」在同一时间点比较，配合「循环接缝」或「只听声音」。切回「全片」可以看整条作品。定位抽帧可保存当前画面。',
 '点「只用 B 画面」后先预览。会复用原声并复测整片。只想了解理由时输入“只解释为什么选 B”。想保存偏好可明确说“把我不喜欢频繁推镜这一点记到这个项目里”。',
 '下一处修改可暂停后点「改这里」。也可从分镜审片页用「圈选批注」画框后点「改这里」，带上位置和选区。圈选改图需要对应的首帧或尾帧与图像服务，先确认构图相同。'],
 '播放头与镜号不一致时请重新定位或清除定位。已通过或锁定的镜头不会被替换。源片帧率要匹配项目，选区至少 320 毫秒，静止画面无法做出两种动作节奏。'],
 ['reelcloud','配置看图、听声与费用上限','agent','reelcloud',[
 '先在「设置」按类别新增服务，填服务名、地址、协议、密钥和型号。在导演页选择文本模型，点「制作样片 → 制作授权」。设置返工次数、额外锁定和停止条件。',
 '填媒体总次数和总预算，单位为分。文字模型另受轮数、时长和 Token 上限约束。只想离线练习请选择「本机模拟」。',
 '按需选型号。「多模态审片」看单帧，「视频理解」看无声连续片段，「音频理解」听选片或对白，「对白转写」提取文字。支持看图不代表能看视频。没授权的服务不会被调用。',
 '填写单次保守估价与次数。保存后预览外发对象、地址、输入和工具，再决定是否发送。未配置或未获授权时，使用镜头卡和手动导入接力。'],
 '估价只控制提交。真实费用含可能的模型、查询和供应商附加费，以供应商账单为准。查看「媒体任务与费用 → 核对」补录实际金额。不要将密钥或临时链接放进问题。'],
 ['reelback','采纳、找回任务和撤回','agent','reelback',[
 '展开「候选影响」「审片实测」看镜号、字幕和声音。确认「采纳到项目」才会写入，可附理由。放弃不改原项目。自动修复字幕后可对照前后报告和视频。',
 '采纳后可「撤回采纳」。也可用「版本与分支」撤销、重做、保存命名版本，或另存项目继续试。项目已手工修改时禁止旧候选覆盖，请重新预览。',
 '制作中可补充意见、暂停、继续、终止或手动接手。在分镜页导入选片后，回到同一项目的导演会话重新读取。重启后核对「制作回执」「请求回执」，再点「带进度重新预览」。',
 '下载 MP4、SRT 和「可编辑工程」。用右上角「导入剪辑包」打开 ZIP，会新建独立项目，保留选片、剪辑点、对白和混音。要保留所有历史和候选请另做原项目备份。'],
 '远端结果未知时，先查服务商原任务。在「媒体任务与费用」补录已有视频编号，再按同服务、型号和镜头授权续查。仅在核实失败后手动登记，避免重复计费。']
);
const guideGroups=[

 ['第一次使用',['setup','home','notes','brief','generate','jobs']],
 ['Blender 与制作',['filmset','filmasset','filmmotion','filmrender','filmflow']],
 ['导演台与美术',['agent','reelstart','hybrid','reelcut','reelcloud','reelback','paint','direction','production','overview','wardrobe','staging','scriptcheck']],
 ['剧本与素材',['episodes','library','assets','match','global','director']],
 ['模型与批量生成',['settings','diagnosis','adviser','queue','billing']],
 ['选片与修改',['shots','peek','compare','cuts','lines','scan']],
 ['剪辑与交付',['tracks','planedit','timeline','qc']],
 ['保存与恢复',['recover','history','projects']]
];
// 每章对应界面上的实际路径、结果位置和常见问题。最后一项只用于搜索。
const guideNotes={
 hybrid:['导演 Agent → 制作样片 → 制作授权','每镜可以看到制作方式、原因及可复看的结果。','如果没有渲染，检查已选片、暂留、镜数上限、是否仅讨论，以及本机 Blender 路径。','逐镜路由 选路 4GB 显卡 RTX 3050 低显存 混合制作 调度 白模 首尾帧 预演 重绘 生成 API Mock'],
 reelstart:['导演 Agent → 新建项目 → 制作样片','看到两个创意方向，再按选择制作预演。已有选片会优先复用。','遇到缺片可先下载镜头卡，回到分镜导入候选。整片超过 40 镜时请拆分项目。','自动执行 生成视频 短剧样片 导演方案 两个思路 自动补缺 60 秒 本机模拟 Mock'],
 reelcut:['样片播放器 → 时间线 → 改这里','在同一时间点切换候选，单听原声。只有指定时段的源画面参与节奏变化，交付成片会重新封装或编码。','没有出现两版时请确认原片已采纳，源文件有运动，镜号和选区一致。','局部修改 A/B 原声 保留声音 只用B画面 圈选 蒙版 节奏 变速 时间码 第7镜'],
 reelcloud:['设置 → 添加服务，再回到导演 Agent → 制作授权','媒体授权只对当前任务生效。图像用 Images API，视频用 Seedance 或 JSON 任务。配音用语音合成，转写用音频转写。审片可选图像兼容协议或媒体证据 JSON。','视频理解和音频理解要求服务支持媒体证据 JSON。无兼容接口可先导入本地媒体。','费用 扣费 账单 预算 服务授权 估价 静帧 视频理解 音频理解 ASR TTS 配音 语音合成 听声音'],
 reelback:['样片播放器下方 → 采纳或手动接手','右上角可回导剪辑包。重新打开原项目和会话可找回上次制作记录。','终止或重启不会自动撤销已提交的请求。遇到回执未知，先核对原编号与账单。','撤回采纳 版本与分支 工程包 恢复进度 断点续查 中断 重启 拒绝 备份 字幕错位 复测 返工'],
 agent:['左侧「导演 Agent」或分镜页的导演入口','可查看规划、工具结果和复核记录。可暂停、继续或终止。中断后先核对「请求回执」和服务账单，确认本地写入情况，再带进度重新预览。已发出的请求仍可能计费，工作台不会自行重发。','模型不支持推理档位时选「模型默认」。不支持原生工具时可试「结构化 JSON」。自动摘要只保留部分历史，次数不限，原文留在本机。固定资料过大时请减少镜头或取消完整剧本。切换项目、会话或刷新后默认回到本机模拟。','Agent 智能体 上下文 100k 100000 10万 Token 令牌 对话 记忆 压缩 摘要 回溯 窗口 轮数 工具 执行 推理 预算 终止 暂停 继续 断点 恢复 复核 自动填空 只读 请求回执 写入回执 范围隔离 复核所选修改'],
 paint:['左侧「AI 绘图工作室」或「剧本与分镜 → AI 绘图工作室」','点「版本对比」可滑动或并排查看。可下载选定版本、设为首帧或尾帧，或用于定妆和场景。已锁定或通过的分镜受保护。','刷新或切换项目和镜头会退出图像 API。用真实服务时，在「设置 → 图像」添加 Images API 和模型。纯文字走 /images/generations，改图走 /images/edits，需返回 data[0].b64_json。蒙版和多图需服务支持。每张图最多 32 MB，单边最多 8192 像素，总像素最多 16777216。','本机模拟 试用示例 试画 离线绘图 无模型 无密钥 预览模拟效果 本地模拟 文生图 文改图 图生图 选区 蒙版 局部重绘 扩图 补图 对话改图 多轮修改 角色一致性 角色卡 定妆图 多版本对比 画册 画笔 图片编辑 本地合成'],

 notes:['左侧「随手记」或 Alt+N → 新建笔记','重新打开笔记，点「AI 讨论」继续追问。回复可以复制，点「追加到笔记」写到文末，继续编辑前可点「撤回追加」。工具栏还可置顶、导出和移入回收站。','误删可在「回收站」中选中条目后点「恢复」。没有模型时点「配置文本模型」。断线时保留问题，先核对用量再决定是否重发。','记录 记事本 备忘录 随手记 反馈 软件建议 修改意见 灵感 聊天 AI 对话 大语言模型 置顶 回收站 Markdown Alt+N 笔记'], 
 setup:['设置 → 文本 → ＋ 新增服务','保存后，左侧会显示服务名、默认标记和模型 ID。点「测试模型」并确认会发送一条简短消息，可能计费。看到「已返回有效文本」后，回到项目点「用模型拆剧本」。','保存服务不会调用模型。若默认模型为空，先清空搜索，确认已点「添加」并选中模型。若只需本机试用，直接看下一章。','首次使用 接入 API Key 密钥 大模型 模型配置教程 选择模型 无法获取模型 模型列表为空 测试连接 Base URL Chat Completions Responses 手动添加 认证 文本模型 图像模型 视频模型 Seedance Images API JSON 任务 401 403 404 429'],
 filmset:['剧本与分镜 → Blender 片场','将机位与位置保存到当前镜头。','先保存分镜文稿，检查 Blender 路径和可用磁盘。','3D Blender 模型 片场 导演 AI 调度 相机 拍摄'],
 filmasset:['Blender 片场 → 导入 3D / 动作','模型留在项目中，可跨镜使用。','请打包外链资源。扫描大模型可能需要几分钟。','模型 资产 骨骼 GLB glTF FBX BLEND OBJ PLY STL BVH 导入'],
 filmmotion:['Blender 片场 → 对象轨道','渲染结果显示骨骼匹配数量。','不兼容骨架可手动映射或在 Blender 里绑定。','动作迁移 绑定 骨架 关键帧 摆位 交接'],
 filmrender:['Blender 片场 → 渲染 → 任务记录','得到 .blend 和 PNG，可选本地 MP4。','临时关闭窗口不会中止任务，点停止按钮可取消。','Blender 首帧 尾帧 渲染 Cycles 动画 预览 机位'],
 filmflow:['剧本与分镜 → 批量制作','按序渲染，临时配音，生成展映包。','无本机语音包时可导入录音。','SAPI 批量制作 本机配音 旁白 展映 一键 多镜'],

 direction:['新建项目 → 先出方案','选取方向，检查节奏和镜长，确认前可继续修改。','初始方案由本机生成。文本服务支持 Chat Completions 和 Responses。','编剧室 导演推荐 节拍 风格 剧本审查 Word DOCX PPTX PDF 白模预演'],
 production:['剧本与分镜 → 选镜 → 本镜提示词','保存后可从生成预检查看本次完整提示词。','画面动作变化后手写提示词仍保留。如需同步，请点「恢复自动」再保存。','导演台 逐镜编辑 全文 图像提示词 视频提示词 重写 提示词历史'],
 overview:['剧本与分镜 → 分镜总览','各镜显示白模、首帧或选片。图文稿可用于本地预演。','没有可用镜头时请先创建分镜。已有画面可在单镜里另外调整。','白模 批量分镜 列表 总览 海报 封面 分镜表'],
 wardrobe:['剧本与分镜 → 定妆与场景','定妆图采纳后，相关分镜显示新版引用。','接口用 /images/generations 或 /images/edits。只有链接时请手动导入图片。','角色 定妆 道具 场景 美术 图像模型 Images API 重绘 选角'],
 staging:['剧本与分镜 → 3D 构图','重新打开同一镜，可继续调整机位和人物。','检查浏览器 WebGL 与硬件加速。如为空镜可选全景，或改用外部图片。','3D 构图 人偶 摄影机 白模 关键帧 空镜 AI 调度'],
 scriptcheck:['剧本与分镜 → 场记检查','确认后仅更新勾选字段。开拍前在实际提示词中复查。','有草稿时先保存。已锁定或通过的镜头不接受自动改写。','场记检查 连续性 AI复核 批量拍摄 开拍清单 Seedance'],

 peek:['镜头生成 → 已有候选 → 预览候选','核对预览标题中的镜号和版本，采纳后进入审片页。','看不到采纳按钮时，先确认该版是否已经选用或镜头已锁定。','候选预览 v02 播放 第二版'],
 planedit:['剪辑与剪映 → 导演改片，或 AI 导演 → 预览时间线修改','在对比窗口或任务记录中观看前后两版。仅确认应用后才改变项目。','镜号、候选或配乐不存在时请删去对应要求。混合原声需要保留对白时，请先导入独立音轨。','一句话 自动剪辑 时间线 AI导演 换版 淡出 修改时间线'],
 global:['剧本与分镜 → 全剧修改','分镜表和生成提示词会使用新稿，旧候选保留。','没有找到匹配时，核对原文字段、角色名称和锁定状态。','统一修改 批量替换 服装 换衣服 人物造型'],
 billing:['任务 → 生成费用','金额按当前筛选条件更新。可在对应任务中复核实付。','查不到时清空分集和镜号筛选，再检查项目名称。','账单 钱 实付 费用 成本 单价 扣费'],
 assets:['素材库 → 素材检查','按分类查看引用位置、文件大小和缺失状态。','找不到原件时先核对备份。不要把闲置提示当成安全删除的依据。','查重 重复素材 未使用 文件丢失 重新定位'],
 history:['项目顶部 → 版本管理','命名版本列在下方。另存为后会打开新编号项目。','撤销不可用时检查是否刚导入过素材，或有任务仍在运行。','多级撤销 恢复项目版本 Ctrl+Z Ctrl+Y 重做 版本管理 另存为'],
 diagnosis:['设置 → 环境检测','查看本机工具、模型缓存、显存和项目盘空间。','缺少 GPU 组件时仍可使用普通剪辑和导出。没有离线转写模型时可导入 SRT。','环境检测 GPU CUDA FFmpeg 硬盘 空间 运行环境'],
 home:['新建项目 → 短剧创作 → 先出方案','在方案里逐镜检查动作、镜头和声音。确认后会看到分镜表，想看视频再进入「镜头生成」。','不想用自动方案时，展开「更多选项」，勾选「直接进入手动分镜」。手上已有 MP4 时，先切换到「已有视频」。','入门 开始 怎么用 新手 第一步 创建 建项目 写故事 新建 导入剧本 竖屏 转场'],
 brief:['项目 → 剧本与分镜 → 有声预演','任务结束后，在分镜表上方播放预演，核对每一镜的时长和对白节奏。','没有声音时，检查是否有原声、录入的对白或配乐。改不了镜头时，先看它是否处于锁定状态。','手动拆剧本 分镜表 改文稿 修改 时长 运镜'],
 generate:['项目 → 镜头生成 → 只试这镜','在「任务」看状态。完成后回到「审片与选片」，找到刚才的镜号，查看新候选。','第一次练习可选本地 Mock，生成的是占位片。想重试时先查旧任务，再决定是否另做一版，避免重复扣费。','视频生成 文生视频 图生视频 出片 重做 重拍 费用 外发 试片 mock 本地测试'],
 jobs:['打开项目 → 左侧任务 → 找到对应记录','已完成的任务会按产物显示可用按钮。下载后可在浏览器的下载记录中打开文件。','没有记录时先核对项目名。等待服务端时，有任务编号可点「查结果」。提交状态未知时先向服务商核对，用原编号续查，避免重复提交。','进度 失败 一直转圈 找不到视频 成片在哪 文件在哪 下载 超时 取回 结果 出错 重试'],
 episodes:['项目 → 分集管理 → 新建一集或复用片段','在分集下拉框切到新集，核对镜号与片段。分集交付结果按集名显示在「任务」。','只看到几镜时，检查是否选了单集。切回「全剧」可看到所有镜头。正式导出前先给本集每一镜选片。','分集 复制 跨集 复用 续集'],
 library:['打开项目 → 素材库 → 人物与造型','回到分镜，在参考素材里选取新造型，或输入 @ 搜索已登记的人物、场景和道具。','找不到参考图时先核对项目。素材缺失时用「重新定位」选择原文件，不要拿另一张图直接替代。','角色 人物一致性 换装 场景 素材库 参考图 年龄 导入 道具'],
 match:['项目 → 连续性 → 检查本镜','查看前后镜的对照条目，在分镜中核实人物、造型、服装和道具状态。','没有对照信息时，先填集名、场次并关联人物造型。合理变化可记录原因，换片后重新检查。','穿帮 一致性 人物 连戏 道具'],
 director:['项目 → 右上角 AI 导演 → 核对镜号','在右侧查看建议和受影响范围。需要新候选时，进入预检，核对提交内容后自行决定。','改动超出预期时，缩小到一个镜号和时间段，写明要保留的内容。讨论本身不会重拍视频。','提问 对话 提示词 修改 AI助手 放慢 运镜'],
 settings:['设置 → 模型与服务 → 新增服务','保存后在对应类别查看服务名和模型。视频服务可在「镜头生成」里选择。','连接失败先核对服务地址、协议、模型名和密钥来源。测试远程连接可能发送认证信息，只对可信地址操作。','API Key 配置 接入模型 密钥 平台 连接不成功 接口 服务商 认证 Chat Completions Responses 模型列表 获取模型 测试模型 Base URL 选择模型'],
 adviser:['设置 → 文本 → 新增服务','在初次方案或 AI 导演里看模型建议，先核对改动，再选择是否采纳。','没有可选模型时，检查文本类别和协议。超时先查服务商用量。只想在本机试用时，使用本地规则。','接入大模型 文本模型 拆剧本 AI写作 剧本分析 费用 外发 切换模型 协议 Responses Chat Completions'],
 queue:['镜头生成 → 选择待生成镜头 → 设置并发和时间','在「任务」按镜号查看「已排程」「排队中」或「运行中」。未提交的镜头可取消排队。','预算拦截时先在视频服务中核实单价。状态未知时先查原任务编号，避免重复发送。','定时 夜间 批量生成 费用 预算 单价 成本 外发 取消 任务排队'],
 shots:['项目 → 审片与选片 → 选择镜号和候选','播放当前选区核对起止帧。批注会关联镜号和候选，切回该版可再查看。','找不到圈选时先核对候选和播放时间。裁短后批注可能落在选区外，调整入出点后再检查。','选片 播放 画圈 标记 截取 剪短 入点 出点 批注'],
 compare:['审片与选片 → A/B 对比 → 联动播放','采纳后回到审片页，确认正在使用的版本和入出点。','只有一份候选时无法对比。先导入或生成另一版。误选后点「撤销选片」。','AB 对比 多版本 撤销选片 撤回 候选'],
 cuts:['审片与选片 → 按镜头拆分','确认后在底部镜头条逐段回放。各段使用同一原片的不同时间区间。','漏切时手动补点，误切时删除切点。已经确认的拆分可在后续编辑前使用撤销。','拆镜 拆片 切点 自动切分 分割 已有视频 导入视频'],
 lines:['审片与选片 → 按台词查找','点时间码检查对应画面。只改字幕会保留画面长度，删段后请回放前后衔接。','转写不可用时可导入 UTF-8 编码的 SRT。字幕错位时确认使用的是源片时间。','语音识别 改错字 字幕 SRT 导入字幕 去掉一句 文字剪辑'],
 scan:['项目 → 智能审片 → 选择扫描范围','扫描完成后重新打开「智能审片」，点疑点时间回放原片，并对照逐镜检查范围。','显示「未检查」时先确认选片和声音。可圈定嘴部并写上「口型」再扫描，最后人工复听。','智能检测 闪烁 抖动 嘴型 音画不同步'],
 tracks:['项目 → 剪辑与剪映 → 多轨时间线','在时间尺上定位，核对新顺序和片段边界。生成预览后检查混音与字幕效果。','误拖后，在下一次修改项目前点「撤销拖动」。拖不动时先核对镜头是否锁定或已经通过。','剪辑 时间轴 调整顺序 拖不动 裁剪 裁切 撤销'],
 timeline:['剪辑与剪映 → 混音 → 保存混音','在避让试听里对比两条音频。生成预览后检查全片，在「任务」查找交接用的草稿或素材包。','没有声音时检查静音、增益和音频选区。原声里的人声和背景音已混在一起时，另导入独立对白。','没声音 音量 配音 音乐 BGM 混音 降低背景音 剪映草稿'],
 qc:['项目 → 质检与导出 → 运行质检','在本页复听问题片段，在「任务」中下载母片、报告和交付包。','导出失败时先检查缺片、缺失素材和目标规格。修改画面或声音之后，需要重新导出并复检。','导出成片 打包 交付 下载 MP4 1080p 2K 母片 质检 导不出来'],
 recover:['剧本与分镜 → 编辑本镜 → 查看草稿提示','输入后看表单下方的保存时间。重新打开时检查「已恢复本机草稿」，确认后点「保存本镜」。','草稿不见时先用同一入口打开。桌面和普通浏览器分开保存。附件需重新选择，有版本冲突时先核对差异。','丢失 找回 闪退 崩溃 没保存 找不到草稿 自动保存'],
 projects:['打开项目 → 我的项目 → 备份与恢复','在备份列表核对版本和时间。恢复后打开的是新项目，原项目仍可从「我的项目」进入。','没有备份按钮时先打开目标项目。遇到校验失败请保留原文件，改用已验证的备份。','备份项目 恢复项目 缓存 存储 空间 清理 找回项目']
};

const setupTips=[
 ['填写前去哪里找地址、密钥和模型 ID？',[
  '在服务商的开发者控制台创建 API Key，从接入文档复制 Base URL，再从已开通的模型中复制模型 ID。示例中的 demo-text-model 要换成实际 ID。',
  '示例地址 https://api.example.com/v1 仅用于说明格式。选择 Responses 后，POST 应以 /v1/responses 结尾。选择 Chat Completions 时应以 /v1/chat/completions 结尾。GET 目录一般是 /v1/models。',
  '核对表单里的 POST 和 GET 预览，避免 /v1/v1。服务商使用其他路径时，展开「高级设置」填写提交路径和目录路径。使用环境变量时只填变量名，例如 VIDEO_GOG_API_KEY。']],
 ['怎样给图像和视频单独配置模型？',[
  '图像　先用「AI 绘图工作室 → 新建画册 → 试用示例」练习，无需密钥。要调用真实服务，在「设置 → 图像」新增 Images API，填写地址、凭据和模型 ID 并保存。回到绘图页切换到「图像 API」，服务需返回 data[0].b64_json。',
  '视频　打开「设置 → 视频」。用 Seedance 时选同名协议，填主机地址或以 /api/v3 结尾的基础地址，再添加模型 ID。其他异步服务选「JSON 任务」，按接口文档填写提交路径、含 {id} 的查询路径、任务编号、状态和视频网址字段。',
  '保存视频服务后，在「镜头生成」中选服务和模型，点「只试这镜」，确认前核对外发素材和费用。只想熟悉流程可选本机 Mock，无需密钥。']],
 ['连接失败时怎样排查？',[
  '401 或 403　检查密钥、环境变量是否生效，以及账号是否有权限使用该模型。',
  '404　先看失败的是 GET 还是 POST。只有目录失败时可手动添加模型 ID。测试失败时检查协议、提交路径和模型 ID。',
  '429 或超时　查看账户额度和请求频率。若已经提交生成任务，先核对服务商后台的任务记录，避免重复计费。']]
];
function setupHelp(query){
 const terms=query.toLowerCase().split(/\s+/).filter(Boolean);
 return setupTips.map(([heading,lines])=>{
   const text=[heading,...lines].join(' ').toLowerCase();
   const show=terms.some(term=>text.includes(term));
   return `<details class="more-guide"${show?' open':''}><summary>${esc(heading)}</summary>${lines.map(line=>`<p>${esc(line)}</p>`).join('')}</details>`;
 }).join('');
}
const guideById=new Map(guide.map(r=>[r[0],r]));
const guideOrder=guideGroups.flatMap(([,ids])=>ids);
const guideStart=guideOrder[0];
const guideNumber=id=>String(guideOrder.indexOf(id)+1).padStart(2,'0');
const guideGroup=id=>guideGroups.find(([,ids])=>ids.includes(id))[0];
const guideTarget={agent:'导演 Agent',paint:'AI 绘图工作室',notes:'随手记',home:'新建项目',library:'素材库',jobs:'任务',projects:'我的项目',settings:'设置',...Object.fromEntries(stages)};
let chapter=guideStart,helpOrigin,helpSearch='',backups=[];
function guideMatch(q){
 const terms=q.trim().toLowerCase().split(/\s+/).filter(Boolean);
 const score=r=>terms.reduce((n,t)=>n+(r[1].toLowerCase().includes(t)?5:guideNotes[r[0]][3].toLowerCase().includes(t)?3:0),0);
 return guideOrder.map(id=>guideById.get(id)).filter(r=>{
  const words=[r[1],...r[4],r[5],...guideNotes[r[0]],...(r[0]==='setup'?setupTips.flat(2):[])].join(' ').toLowerCase();
  return terms.every(t=>words.includes(t));
 }).sort((a,b)=>score(b)-score(a));
}
function guideBody(){
 const rows=guideMatch(helpSearch);
 const row=rows.find(a=>a[0]===chapter)||rows[0];
 const nav=guideGroups.map(([title,ids])=>{
  const list=rows.filter(r=>ids.includes(r[0]));
  return list.length?`<section><h3>${title}</h3>${list.map(r=>`<button type="button" class="btn ${row===r?'selected':''}" ${row===r?'aria-current="page"':''} data-action="chapter" data-value="${r[0]}"><small>${guideNumber(r[0])}</small>${esc(r[1])}</button>`).join('')}</section>`:'';
 }).join('');
 const count=helpSearch.trim()?`找到 ${rows.length} 章`:`全部 ${guide.length} 章`;
 const index=`<nav aria-label="使用说明目录"><div class="guide-count" role="status">${count}</div>${nav}</nav>`;
 if(!row)return index+`<article class="no-guide" role="status"><h2>没有找到相关章节</h2><p>试试“导入视频”“没声音”“费用”或“导出”。</p>${btn('清空搜索，查看全部','guide-clear')}</article>`;
 const [id,title,target,pic,steps,note]=row;
 const [route,result,fix]=guideNotes[id];
 const next=rows[rows.indexOf(row)+1];
 const mobile=`<select class="mobile-index" aria-label="选择说明章节，共 ${rows.length} 章">${rows.map(r=>`<option value="${r[0]}" ${r===row?'selected':''}>${guideNumber(r[0])}　${esc(r[1])}</option>`).join('')}</select>`;
 return index+mobile+`<article aria-labelledby="guide-title">
 <div class="row"><div><div class="manual-meta">${guideGroup(id)}　/　${guideNumber(id)}</div><h2 id="guide-title" tabindex="-1">${esc(title)}</h2></div>${primary('前往'+guideTarget[target]+'　↗','guide-go',target)}</div>
 <p class="where"><span>操作入口</span>${esc(route)}</p>
 <div class="guide-lesson"><button type="button" class="guidepic" data-action="enlarge" data-value="${pic}" aria-label="放大查看${esc(title)}的步骤图"><img width="1440" height="980" alt="${esc(title)}，图中编号对应下方步骤" src="/guide/${pic}.png"><span>放大查看</span></button>
 <ol>${steps.map(t=>`<li>${esc(t)}</li>`).join('')}</ol></div>
 <dl><dt>查看结果</dt><dd>${esc(result)}</dd><dt>遇到问题</dt><dd>${esc(fix)}</dd></dl>
 ${id==='setup'?setupHelp(helpSearch):''}
 <details class="more-guide"><summary>操作提示与限制</summary><p>${esc(note)}</p></details>
 <footer class="row manual-end">${inline('‹ 返回原操作','help-back')}${next?inline('下一章　'+next[1]+' ›','chapter',next[0]):''}</footer></article>`;
}
views.help=()=>`<div class="wrap" id="manual"><div class="topline">${inline('‹ 返回原操作','help-back')}<span>Video Gog　·　本机离线说明</span></div>
 <div class="manual-head"><h1>使用说明</h1>
 <label><svg width="17" height="17" viewBox="0 0 20 20" aria-hidden="true" stroke="currentColor" stroke-width="1.7" fill="none"><circle cx="8" cy="8" r="6.3"/><path d="m13 13 5 5"/></svg><input type="search" autocomplete="off" id="search-guide" aria-label="搜索使用说明" value="${esc(helpSearch)}" placeholder="搜索功能或问题，如 没有声音"></label></div>
 <div class="guide">${guideBody()}</div></div>`;
function locateChapter(){
 const list=$('#manual nav'),active=$('#manual nav .selected');
 if(!active||!list.clientHeight)return;
 const box=list.getBoundingClientRect(),sel=active.getBoundingClientRect();
 if(sel.top<box.top||sel.bottom>box.bottom)list.scrollTop+=sel.top-box.top-list.clientHeight/3;
}
function refreshGuide(id,searching=false){
 const previous=$('#manual nav').scrollTop;
 chapter=id;
 $('#manual .guide').innerHTML=guideBody();
 if(!searching)$('#manual nav').scrollTop=previous;
 locateChapter();
 if(!searching){
   window.scrollTo(0,0);
   $('#guide-title')?.focus({preventScroll:true});
 }
}
main.addEventListener('input',e=>{
 if(e.target.id!=='search-guide')return;
 helpSearch=e.target.value;
 refreshGuide(guideMatch(helpSearch)[0]?.[0]||guideStart,true);
});
main.addEventListener('change',e=>{if(e.target.matches('#manual .mobile-index'))menus.chapter(e.target.value)});
menus.chapter=id=>{if(guideById.has(id))refreshGuide(id)};
menus['guide-clear']=()=>{helpSearch=$('#search-guide').value='';refreshGuide(guideStart);$('#search-guide').focus()};
menus.enlarge=k=>{
 const row=guide.find(g=>g[3]===k);if(!row)return;
 pop(row[1]+' · 点击图片切换原尺寸',`<div class="guide-zoom"><img src="/guide/${k}.png" alt="${esc(row[1])}，编号与操作步骤对应" data-action="guide-zoom"></div>`,true);
};
menus['guide-zoom']=()=>$('.guide-zoom',popup)?.classList.toggle('full');

// 保持原表单挂载，返回时恢复光标和滚动位置。帮助页不提交表单或任务。
let guideFocus;
document.addEventListener('pointerdown',e=>{
 guideFocus=e.target.closest('[data-action=help]')?document.activeElement:null;
},true);
function closeGuide(){
 if(!main.classList.contains('reading'))return;
 $('#manual')?.remove();
 main.classList.remove('reading');
 $('[data-nav=help]').removeAttribute('aria-current');
 helpOrigin=null;
}
menus.help=(k,trigger)=>{
 const index=trigger?.dataset.nav==='help';
 const fromPermit=k==='reelcloud'&&popup.open&&!!$('#ag-permit');if(fromPermit)popup.close();
 if(W.page==='help'){
   guideFocus=null;
   if(index){helpSearch=$('#search-guide').value='';refreshGuide(guideStart)}
   else $('#search-guide').focus();
   return;
 }
 const field=guideFocus||document.activeElement;
 guideFocus=null;
 helpOrigin={fromPermit,page:W.page,tab:W.tab,shot:W.shot,x:scrollX,y:scrollY,field,
  start:field?.selectionStart,end:field?.selectionEnd,direction:field?.selectionDirection};
 const id=k||(index?guideStart:field?.closest('#director')?'director':W.page==='project'?W.tab:W.page);
 chapter=guideById.has(id)?id:guideStart;helpSearch='';
 $$('video,audio',main).forEach(n=>n.pause());
 $('#mention').hidden=true;
 main.classList.add('reading');W.page='help';
 main.insertAdjacentHTML('beforeend',views.help());
 updateRecent();$('[data-nav=help]').setAttribute('aria-current','page');
 window.scrollTo(0,0);locateChapter();
 $('#guide-title')?.focus({preventScroll:true});
};
menus['help-back']=()=>{
 const from=helpOrigin;
 if(!from)return goHome();
 Object.assign(W,{page:from.page,tab:from.tab,shot:from.shot});
 closeGuide();updateRecent();
 if(from.fromPermit&&$('#ag-permit')&&!popup.open)popup.showModal();
 if(from.field?.isConnected){
   from.field.focus({preventScroll:true});
   if(from.start!=null)from.field.setSelectionRange(from.start,from.end,from.direction);
 }
 window.scrollTo(from.x,from.y);
 if(W.page==='agent')document.dispatchEvent(new Event('agent-resume'));
 if(W.page==='paint')document.dispatchEvent(new Event('paint-resume'));
};
document.addEventListener('keydown',e=>{
 if(e.defaultPrevented||e.isComposing||e.altKey||e.ctrlKey||e.metaKey||popup.open||dialog.open||$('#notebook').open||W.dragging)return;
 if(e.key==='F1'){e.preventDefault();safe(()=>menus.help())}
 if(e.key==='Escape'&&W.page==='help'&&!e.target.matches('select')&&!(e.target.id==='search-guide'&&e.target.value)){
   e.preventDefault();safe(menus['help-back']);
 }
});
function guidePanel(id){
 const s=S();
 if(id==='director'){$('.desk').classList.add('with-ai');return}
 if(id==='history')return menus.versions();
 if(id==='global')return menus['batch-edit']();
 if(id==='planedit')return menus['plan-open']();
 if(!s)return;
 if(id==='filmflow')return menus['film-produce']();
 if(['filmset','filmasset','filmmotion','filmrender'].includes(id)&&!$('#shot-form[data-dirty]'))return menus['film-open']();
 if(id==='overview')return menus['crew-grid']();
 if(id==='wardrobe')return menus['crew-art']();
 if(id==='scriptcheck')return menus['crew-check']();
 if(id==='staging'&&!$('#shot-form[data-dirty]'))return menus['open-stage']();
 if(id==='compare'&&s.variants.length>=2)return menus.compare();
 if(id==='lines'&&picture(s))return menus.lines();
 if(id==='scan')return menus['scan-panel']();
 if(id==='match')return menus.continuity();
 if(id==='episodes')return menus.episodes();
 if(id==='queue')return menus.batch();
 if(id==='compare')return toast('当前镜头需要至少两份候选才能进行对比。');
 if((id==='cuts'||id==='lines')&&!picture(s))return toast('请先为当前镜头选一份视频。');
 // “按镜头拆分”会立即发起检测，帮助仅定位到按钮。
 const selector={cuts:'[data-action=cuts]',timeline:'#mix-form',tracks:'.cutdesk'}[id];
 const target=selector&&$(selector,main);
 if(target){
   target.scrollIntoView({block:'center'});
   target.classList.add('guide-location');
   setTimeout(()=>target.classList.remove('guide-location'),3000);
 }
}
menus['guide-go']=async key=>{
 const row=guideById.get(chapter);
 if(!row||key!==row[2]||W.page!=='help')return;
 if(key==='notes')return menus.notes();
 const stage=stages.some(([id])=>id===key);
 if(!P()&&(stage||key==='library'||key==='jobs')){
   const options=W.projects.map(p=>btn(p.title,'guide-project',p.id)).join('');
   return pop('选择要使用的项目',options?hint('打开后进入「'+guideTarget[key]+'」，不会提交任务。')+actions(options):hint('这里需要先有一个项目。可从新建项目开始。')+actions(primary('前往新建项目','guide-home')));
 }
 if(stage){
   if(helpOrigin?.page==='project'&&helpOrigin.tab===key)menus['help-back']();
   else{W.tab=key;page('project')}
   return guidePanel(chapter);
 }
 if(chapter==='adviser'&&group!=='文本')return menus['model-settings']();
 if(['billing','assets','diagnosis'].includes(chapter)){
   if(helpOrigin?.page===key)menus['help-back']();else await menus[key]();
   highlightGuideAction();return;
 }
 if(helpOrigin?.page===key)return menus['help-back']();
 if(['agent','paint','home','settings','library','projects','jobs'].includes(key))return menus[key]();
};
menus['guide-home']=()=>{popup.close();goHome()};
menus['guide-project']=async id=>{
 if(W.page!=='help'||!W.projects.some(p=>p.id===id))return;
 const key=guideById.get(chapter)[2],stage=stages.some(([k])=>k===key);
 popup.close();
 await openProject(id,stage?key:undefined);
 if(stage)return guidePanel(chapter);
 if(key==='library'||key==='jobs'){page(key);highlightGuideAction()}
};

menus.projects=async()=>{await refreshRecent();backups=(await request('/api/backups')).items;page('projects')};
views.backups=()=>`<section class="panel gap"><h2>备份与恢复</h2>
 ${P()?actions(chip(P().title),btn('备份当前项目','backup'),inline('清理缩略图缓存','cache')):hint('先打开要备份的项目，再回到此页。')}
 ${hint('按本地副本恢复，不改原工程。备份不含外部剪映工程与密钥。')}
 ${backups.map(b=>`<article class="report row"><span>${esc(b.title)} · r${b.rev}　${prettyDate(b.created)} · ${(b.size/1048576).toFixed(1)} MB</span>${btn('恢复为新项目','restore',b.id)}</article>`).join('')}</section>`;
menus.backup=async()=>{const r=await api('backup',{rev:P().rev});await menus.projects();toast('已校验 '+r.count+' 个文件')};
menus.restore=async id=>{const r=await request('/api/restore',{id});await refreshRecent();await openProject(r.id);toast('已恢复到新项目，校验 '+r.verified+' 个文件')};
menus.cache=async()=>{
 const r=await api('cache',{rev:P().rev});
 if(confirm('仅清理 '+r.files+' 张可重建缩略图，共 '+(r.bytes/1048576).toFixed(2)+' MB。保留视频原片和工程。')){
 const b=await api('cache',{rev:P().rev,confirm:r.token});toast(b.cleared?'已清理缩略图':'缓存已变，请重新检查');
 }
};

function highlightGuideAction(){
 const action={billing:'costs',assets:'inventory',diagnosis:'diagnose'}[chapter];
 const n=action&&$('[data-action='+action+']',main);
 if(n){n.scrollIntoView({block:'center'});n.classList.add('guide-location');setTimeout(()=>n.classList.remove('guide-location'),2800)}
}
