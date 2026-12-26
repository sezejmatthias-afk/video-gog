# 构建 Video Gog 6.1.0

## 在 Windows 上从源码生成 MSI

使用 64 位 Windows 10/11、Python 3.12 x64 和 Windows 的 .NET Framework 4.x C# 编译器。确认 `%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe` 存在。在可写且路径较短的目录解压源码，留出约 2 GB 工作空间。第一次构建要能访问 python.org、PyPI 文件服务器和 GitHub。

```powershell
Set-Location -LiteralPath './video-gog'
python -B -X utf8 build.py
if ($LASTEXITCODE) { throw '构建未完成' }
Get-FileHash -Algorithm SHA256 -LiteralPath './build/Video-Gog-6.1.0-win-x64.msi'
```

进入解压后的项目根目录时可跳过上面的第一行。构建过程从[依赖清单](packaging/lock.json)读取精确的下载地址和 SHA-256。Python、八个二进制或纯 Python 依赖包、WiX 工具都按摘要核对，不复制开发机的虚拟环境。构建时不下载模型，也不依赖已安装的 Video Gog。发行包未做代码签名。重新构建会因为时间戳、编译标识和安装包代码而产生不同的二进制摘要。

| 文件或目录 | 用途 |
| --- | --- |
| `build/stage/Video Gog.exe` | 启动当前构建。请保留整个 stage 目录 |
| `build/stage/app/VideoGog.pyz` | 从 `src/` 和 `samples/` 生成的后端程序 |
| `build/stage/python/` | 随包的独立解释器、运行组件和第三方声明 |
| `build/approved.json` | 待安装文件的摘要清单，可与独立安装结果对比 |
| `build/Video-Gog-6.1.0-win-x64.msi` | 当前用户范围的 Windows 安装包 |

再次完整构建时使用新的空目录，例如 `python -B -X utf8 build.py --build-dir build/rebuild-01`。也可分步执行 `--only runtime`、`--only app` 和 `--only msi`。交付从干净目录构建，避免把运行时创建的额外文件放进安装包。安装程序只纳入 stage 的程序内容。

## 初次运行

```powershell
$stage = (Resolve-Path -LiteralPath './build/stage').Path
$env:DRAMA_PORT = '18786'
$env:DRAMA_WORKBENCH_DATA = Join-Path $PWD 'build/demo-data'
& "$stage/Video Gog.exe"
```

默认数据在 `%LOCALAPPDATA%\Video Gog\data`。对本机其他版本使用不同的端口和数据目录。未准备 FFmpeg 时，启动器提供下载、导入离线包和跳过三个选择。也可在已有 FFmpeg 和 FFprobe 的机器上把 `VIDEOGOG_MEDIA_DIR` 设为两者所在的目录。在工作台「设置 → 环境检测」核对。媒体下载和导入的摘要在 [media_setup.py](src/media_setup.py) 中。用户可从开始菜单再次打开媒体组件安装器。

## 可选扩展

- **Blender**。在环境变量 `VIDEOGOG_BLENDER` 中指定 `blender.exe` 的完整路径，或使用 PATH 和标准安装目录自动查找。程序通过独立离线进程执行 [blender_worker.py](src/blender_worker.py)，无需额外的 Agent。示例用 4 GB 轻量参数，复杂场景应按资产数量和显存另行测试。
- **在线模型**。通过设置页选择服务、协议和模型，单独授权外发。文本模型支持 Chat Completions 和 Responses。用户自己的 API 地址、账号、价格、密钥和模型回复不属于源码。当服务不支持首尾帧等接口时需要按真实能力调整。
- **剪映**。普通剪辑包不依赖剪映。原生草稿桥接需兼容的 `jianying-editor/scripts/jy_wrapper.py`、相应依赖和剪映环境。将 `DRAMA_SKILLS` 设为该技能的父目录。第三方编辑器、插件和私有素材未分发。
- **离线扩展**。可将 `DRAMA_PYTHON` 设为用于独立媒体脚本的解释器，`DRAMA_RUNTIME` 设为包含 `bin`、`models` 的运行目录。`VIDEOGOG_MEDIA_DIR` 优先于 `DRAMA_RUNTIME/bin`。超分插帧依赖 PyTorch、spandrel、Practical-RIFE 与匹配的 SPAN 权重。离线转写需要运行服务的解释器可导入 faster-whisper 及可用的本地缓存。仅设置脚本解释器不能给后台服务添加依赖。没有这些环境可直接导入 SRT 和使用普通输出。
- **其他工具**。含文字的 PDF 可配合 `pdftotext.exe`。需要额外语言字体时请在 Windows 中安装对应字体。额外的转写、视觉检测和精修能力应按实际配置单独验收。

## 隔离复测

从源码根目录执行。下列变量只用于测试会话，使用独立项目和 Mock。测试会生成短片、渲染工程和测试记录。若安装在非默认位置，调整 `VG_STAGE` 和 `VIDEOGOG_MEDIA_DIR`。

```powershell
$env:VG_STAGE = (Resolve-Path -LiteralPath './build/stage').Path
$env:TEST_PY = Join-Path $env:VG_STAGE 'python/python.exe'
$env:DRAMA_TESTING = '1'
$env:HF_HUB_OFFLINE = '1'
$env:DRAMA_WORKBENCH_DATA = Join-Path $PWD 'build/test-data'
$env:VIDEOGOG_MEDIA_DIR = Join-Path $env:LOCALAPPDATA 'Video Gog/data/runtime/bin'
foreach ($test in 'agent-qa','agent-protocol','route-safety') {
    & $env:TEST_PY -B -X utf8 "./tests/$test.src"
    if ($LASTEXITCODE) { throw $test }
}
```

针对三维和混合制作，先确认 Blender 和 FFmpeg 已可用。`hybrid` 生成四镜样片，`rig` 复用该测试的工程，`hybrid-full` 检查 60 秒样片。`four` 生成后续媒体模拟接口测试使用的素材。

```powershell
foreach ($test in 'hybrid','rig','hybrid-full','four','cloud','route-api') {
    & $env:TEST_PY -B -X utf8 "./tests/$test.src"
    if ($LASTEXITCODE) { throw $test }
}
```

浏览器测试另需 Node.js、Playwright 和 Chrome。先执行 `tests/hybrid-ui.src`，再用 Node 运行 `tests/hybrid-ui.cjs` 和 `tests/reel-help.cjs`。运行时端口应空闲。测试覆盖逐镜选择、真实三维输出、下载、采纳、帮助与不同窗口宽度。

关闭前先保存内容并等任务完成。可执行 `& "$env:VG_STAGE/Video Gog.exe" --stop` 停止对应的后台服务。发布前请检查屏幕截图、运行路径和分发文件，排除测试目录、日志、账号、密钥和用户数据。
