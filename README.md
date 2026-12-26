# Video Gog

Windows 版 AI 短剧工作台。从剧本拆镜到三维预演、候选对比和成片导出，在一个本地项目中完成。仓库包括 Python 后端、网页界面、Windows 启动器、构建脚本、安装程序定义和隔离测试。

[下载 Windows x64 安装包](https://github.com/sezejmatthias-afk/video-gog/releases/download/v6.1.0/Video-Gog-6.1.0-win-x64.msi) · [下载源码 ZIP](https://github.com/sezejmatthias-afk/video-gog/releases/download/v6.1.0/Video-Gog-6.1.0-source.zip) · [全部发布文件](https://github.com/sezejmatthias-afk/video-gog/releases/tag/v6.1.0) · [构建与复测](DEVELOPMENT.md) · [配套 Skills](https://github.com/sezejmatthias-afk/video-gog-skills)

![导演 Agent 逐镜制作与授权示例](web/guide/hybrid.png)

## 第一次启动

1. 在 64 位 Windows 10 或 11 上运行 MSI。安装在当前用户目录，双击桌面「Video Gog 6.1」或使用开始菜单。此版本未做商业代码签名，可按[校验文件](https://github.com/sezejmatthias-afk/video-gog/releases/download/v6.1.0/SHA256SUMS.txt)核对下载件。
2. 安装包包含独立的 Python 环境。首次启动可选择下载约 119 MB 的 FFmpeg 9.1 Essentials，或选择[同一版本的离线 ZIP](https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip)。下载来源为 GyanD，程序校验压缩包和两个可执行文件。已有工具可用 `VIDEOGOG_MEDIA_DIR` 指定包含 `ffmpeg.exe`、`ffprobe.exe` 的目录。
3. 可以跳过媒体组件先写剧本、修改提示词与规划分镜。要制作样片时从开始菜单打开「Video Gog 媒体组件」，再到「设置 → 环境检测」查看状态。
4. 打开「导演 Agent」，选择「本机模拟 → 制作样片 → 制作授权」。首次试用可选没有选片的镜头，点「预览任务」核对范围和逐镜建议。只想讨论时保持讨论模式。
5. 打开左侧「使用说明」或按 F1。先看「模型配置教程」，再搜索“逐镜”或“首尾帧”。[使用说明](docs/README.md)还收录版本历史，以下表为当前公开版的运行条件。

> 试用指令　把雨夜车站的递信片段分成四镜。保留已有选片。双人交接和转身跟拍先做三维预演，空镜和表情直接做示意片。先列出每镜理由，全部使用本机模拟。

## 哪些功能可以复现

| 功能 | 所需条件 |
| --- | --- |
| 剧本、分镜、手动编辑、版本、随手记、内置教程、导演规则模拟 | MSI 已包含工作台和本地运行环境 |
| 视频导入、剪辑、音频处理、样片合成与检查 | FFmpeg / FFprobe。中文输出建议安装 Windows 中文字体，优先使用微软雅黑 |
| 三维资产、绑定动作、白模、逐镜关键帧、可编辑 .blend 工程 | 另装 Blender，验证版本为 5.3。可将 `VIDEOGOG_BLENDER` 设为程序的完整路径。安装包含自制的信使 GLB 和挥手 BVH 教学素材 |
| 文本推理、图像生成、图像编辑、视频生成、配音等 | 自备支持相应能力的服务、模型名和凭据。文本支持 Chat Completions 与 Responses。逐镜视频只传文字和该镜允许使用的静帧 |
| 离线语音识别、2K 超分插帧、剪映原生草稿等独立扩展 | 需另配相应依赖及外部工具，详见[可选扩展](DEVELOPMENT.md#可选扩展)。可先导入字幕、导出常规视频或交接剪辑包 |

本机模拟可实际调用 Blender。生成端使用示意画面，能检查构图和时间线。真实服务的画质、动作、计费和耗时取决于所选服务。仓库及 MSI 不包含 AI 模型权重、私人项目、浏览器资料、历史笔记、凭据和原有的个人设置。

## 保存与退出

- 默认程序目录为 `%LOCALAPPDATA%\Programs\Video Gog`，资料目录为 `%LOCALAPPDATA%\Video Gog\data`。只监听本机，默认地址为 `http://127.0.0.1:8786/`。需要改变路径或端口时，在启动前设置 `DRAMA_WORKBENCH_DATA` 或 `DRAMA_PORT`。
- 旧版用户先在「我的项目」备份，另行备份随手记和外部素材。安装程序不会自动搬迁已有工程。不同版本请分开使用资料目录。更换电脑或用户后重新配置个人密钥。
- 关闭窗口后后台服务可能继续运行。先等待任务完成，再点开始菜单的「停止 Video Gog 服务」。通过 Windows 已安装的应用移除程序，个人资料和单独安装的媒体工具会保留。

## 仓库导航

- [后端与导演工具](src/) · [前端及 48 章图文帮助](web/) · [CLI 调用约定](docs/AGENT-API.md)
- [桌面启动器](launcher/) · [媒体工具](tools/) · [构建入口](build.py) · [安装器](packaging/) · [回归用例](tests/)
- [第三方组件说明](THIRD_PARTY.md) · [6.1.0 发布页](https://github.com/sezejmatthias-afk/video-gog/releases/tag/v6.1.0)
