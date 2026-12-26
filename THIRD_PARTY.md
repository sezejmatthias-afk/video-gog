# 随附组件与独立工具

| 范围 | 来源与声明 |
| --- | --- |
| 浏览器 3D 预览 | [Three.js](https://github.com/mrdoob/three.js) 随前端分发，保留[原始许可声明](docs/three-license.txt) |
| 后端 | [CPython 3.12.10 Windows embeddable](https://www.python.org/downloads/release/python-31210/)，安装后可查 `python/LICENSE.txt` |
| 媒体处理 | NumPy、SciPy、Pillow、OpenCV Python headless、SoundFile、CFFI、pycparser、typing_extensions。版本、来源和 SHA-256 见[构建清单](packaging/lock.json)。保留所用 wheels 附带的许可证、原生库说明和 dist-info 元数据。安装后可在 `python/Lib/site-packages` 查阅 |
| 构建 | 使用 Windows .NET Framework C# 编译器和 [WiX Toolset 3.14.1](https://github.com/wixtoolset/wix3/releases/tag/wix3141rtm)。构建工具独立于成品目录 |
| 视频命令行工具 | FFmpeg 和 FFprobe 在用户选择安装媒体组件时从 [GyanD 的 FFmpeg 9.1 发行页](https://github.com/GyanD/codexffmpeg/releases/tag/9.1)获取，也可自行指定。导入指定版本的 ZIP 时保留其中的 LICENSE 和 README.txt。详见 [FFmpeg](https://ffmpeg.org/) |
| 可选外部程序 | [Blender](https://www.blender.org/)、剪映、独立接口和可选模型需另行取得。自带的信使和挥手素材只用于三维演示 |

软件本体和第三方组件的许可分别适用。公开源码未另行授予统一的开源许可证。项目不会随发行包转交任何用户账号、凭据、授权额度或个人素材。
