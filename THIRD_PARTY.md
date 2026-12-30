# 第三方组件

工具包附带的许可证位于 `licenses`。各组件保留其原有版权与许可，以下链接指向项目源码或发行源。游戏与原始角色模型需用户自行准备。人物素材见 [CREDITS.md](CREDITS.md)。

| 组件 | 用途与来源 |
| --- | --- |
| [CPython 3.13.9](https://www.python.org/downloads/release/python-3139/) | Windows 运行时，见 LICENSE_PYTHON.txt |
| [Qt 6.9.2](https://download.qt.io/archive/qt/6.9/6.9.2/single/) 与 [PySide6、Shiboken 6.9.2](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.9.2) | 图形界面，使用 LGPL v3 许可的动态库。相应库可在 `_internal` 中用兼容构建替换，允许为调试此类修改而逆向工程。附 LGPL v3 与 GPL v3 文本 |
| [UnityPy](https://github.com/K0lb3/UnityPy) | 本地读取、构建和验证 AssetBundle |
| [Pillow](https://github.com/python-pillow/Pillow)、[ModernGL](https://github.com/moderngl/moderngl)、[glcontext](https://github.com/moderngl/glcontext) | 图像与渲染 |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) | 提供独立运行的 [Gyan FFmpeg essentials](https://www.gyan.dev/ffmpeg/builds/) 9.0.2 可执行文件。采用 GPL v3 构建，未经修改，参阅 [FFmpeg 源码](https://ffmpeg.org/releases/) 和 [Gyan 构建项目](https://github.com/GyanD/codexffmpeg)。使用 `ffmpeg -version` 查看配置，可在环境设置中更换支持 libx264 的版本 |
| [PyInstaller](https://github.com/pyinstaller/pyinstaller) | Windows 程序打包工具 |
| [Blender](https://www.blender.org/) 与 [MMD Tools](https://extensions.blender.org/add-ons/mmd-tools/) | 外部依赖，需自行安装。工坊在独立 Blender 进程中调用模型导入与姿势计算 |

主程序依赖版本见 `requirements.txt`，渲染依赖见 `engine/requirements.txt`。第三方许可证不授予访问或重新分发游戏本体和模型源文件的权利。
