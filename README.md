# 幻想乡轨道 · Gensokyo Orbit

让《Terra Invicta》的理事、领袖与单位换上东方 Project 的角色立绘和标志。你可以直接安装 **75 人完整 Mod**，也可以用 **中文角色工坊** 把自己的 MMD 模型做成游戏内的动态头像。

**[下载 v0.1.0-alpha.1](https://github.com/generves/GensokyoOrbit/releases/tag/v0.1.0-alpha.1)**　·　[观看八阵营动态预览](https://github.com/generves/GensokyoOrbit/releases/download/v0.1.0-alpha.1/GensokyoOrbit-preview.mp4)　·　[模型署名](CREDITS.md)

## 全责声明

> 本mod100%由ai开发（也许），作者可能是一个连电脑开机键都按不明白的fw，如果在使用过程中遇到问题或建议[欢迎指出](https://github.com/generves/GensokyoOrbit/issues)，如果对作者有意见我会受到压力并变成爆米花

![八阵营角色图鉴](docs/GensokyoOrbit.png)

## 从这里开始

| 想做什么 | 下载发行附件 | 需要的环境 |
| --- | --- | --- |
| 直接玩完整 Mod | [GensokyoOrbit-v0.1.0-alpha.1.zip](https://github.com/generves/GensokyoOrbit/releases/download/v0.1.0-alpha.1/GensokyoOrbit-v0.1.0-alpha.1.zip) | [《Terra Invicta》](https://store.steampowered.com/app/1176470/Terra_Invicta/?l=schinese) Windows 版，实测 1.0.65 |
| 自制角色或替换部分外观 | [OrbitStudio-v0.1.0-alpha.1-win64.zip](https://github.com/generves/GensokyoOrbit/releases/download/v0.1.0-alpha.1/OrbitStudio-v0.1.0-alpha.1-win64.zip) | [Windows x64](https://www.microsoft.com/zh-cn/software-download/windows11)、[游戏](https://store.steampowered.com/app/1176470/Terra_Invicta/?l=schinese)、[Blender 5.1](https://download.blender.org/release/Blender5.1/) 和已启用的 [MMD Tools](https://extensions.blender.org/add-ons/mmd-tools/) |

这是首个开发预览版。两个压缩包可各自使用，也可叠加。GitHub 自动生成的 Source code 压缩包只包含源码、模板与文档。

### 安装完整 Mod

1. 退出游戏。将 Mod 压缩包解压至游戏根目录下的 `Mods\Enabled`，确认文件路径为 `Mods\Enabled\GensokyoOrbit\ModInfo.json`。更新前请先移走旧版，避免留下两份同名 Mod。
2. 开启游戏的模组和理事视频选项，重启游戏并载入战役。从理事会、招募页和阵营情报页查看效果。
3. 停用时退出游戏，把整个 `GensokyoOrbit` 文件夹移出 `Mods\Enabled`。模组不改写存档或游戏资源包。

### 自己添加角色

![工坊动作与镜头预览](docs/studio.png)

1. 把工具包完整解压到可写目录，保留 `_internal`，双击 `OrbitStudio.exe`。打开「环境设置」，核对游戏根目录和 `blender.exe`。已随工具提供 FFmpeg，无需另装 Python、Unity、AI 服务或 MCP。实测 Blender 5.1.2，扩展使用 [MMD Tools](https://extensions.blender.org/add-ons/mmd-tools/) 4.5.14。
2. 拖入多个 PMX、PMD 或未加密 ZIP，或选择「文件夹」递归查找已解压模型。保留贴图原有相对路径。含嵌套压缩包、加密或文件名乱码时，先用本地解压工具解压。
3. 在「检查与映射」查看报告。**必须有可用的头部骨骼**，如 `頭` 或 `Head`。自动匹配有误时，从下拉列表指定对应骨骼或表情。颈部、上半身、视线、双眼、上臂与表情可留空。缺少贴图时先补齐文件，再点「重新检查」。
4. 在「动作与镜头」调整转头、点头、呼吸、眨眼、微笑、缩放、角度及水平和垂直位置。点「生成动作预览」查看 6 秒循环，可暂停或拖动时间轴。「动作应用到全部」保留各模型的独立构图。每次改动后需重新生成预览。
5. 在「替换角色」按阵营、东方角色名或外观编号搜索并勾选目标。可给一个模型分配多个外观。已被其他模型占用的目标会锁定。选的是游戏外观编号，同编号的年轻与年长形象一起替换，人物姓名和属性不变。
6. 退出游戏，点「打包并安装 Mod」并核对目标。工坊会渲染立绘、图标和透明视频，回读校验并安装独立覆盖包。也可用「仅打包」导出 ZIP。未勾选外观的模型不会导出。

<details>
<summary>查看角色分配界面</summary>

![搜索和选择外观](docs/targets.png)

</details>

#### 工作区与回退

- 工程自动保存在工具旁的 `workspace/project.json`。ZIP 解压内容、预览、渲染缓存、导出文件和日志位于 `workspace`。其中含本地路径，请勿直接上传。外部模型或贴图改变后点击「重新检查」，使缓存失效。
- 每次安装都使用当前全部选择重建 `Mods/Enabled/GensokyoOrbitStudio`，加载顺序为 210。完整 Mod 的加载顺序为 100。取消某个外观后重新打包即可恢复该位置的下层外观。想全部恢复时直接停用工坊覆盖包。
- 已有的工坊覆盖包会先移至 `Mods/GensokyoOrbitStudioBackups` 下的独立目录。手动回退时先退出游戏，移出当前覆盖包，再把所需备份复制回 `Mods/Enabled` 并命名为 `GensokyoOrbitStudio`。请确认其中直接包含 `ModInfo.json`。

## 首版覆盖范围

| 内容 | 范围 |
| --- | --- |
| 人物 | 75 名角色、159 种造型。每种含立绘、图标和 144 帧透明待机视频，24 fps，时长 6 秒 |
| 外观编号 | 游戏本体 258 条，另有 TaytaAnimeTest 兼容映射 257 条。无需额外安装该 Mod |
| 阵营与单位 | 8 个阵营共 88 张标志、15 个舰员职位共 45 张、29 张通用单位图标及 18 张横幅 |
| 合计 | 498 张图片、159 段无声循环视频 |

**已知限制**　工坊目前编辑理事、领袖和海德拉等人物外观。军队、阵营标志及舰员图标随完整 Mod 提供。工坊用骨骼和表情生成待机动作，暂不导入 VMD 或模拟完整衣物物理。推荐直立、头部高于原点、已绑定骨骼及权重的人形模型。复杂材质、多网格、特殊骨架可能需要在 Blender 中先整理。贴图检查核对文件路径，材质效果请以预览为准。

本版保留战术模型、剧情过场和部分地图内置动画，行军或开火时可能短暂显示原版图像。不同战役或新招募批次可能出现重复角色。角色名用于查找完整 Mod 的默认分配，其他模组可能改变最终显示。

### 验证与开发

完整 Mod 在 1.0.65 的独立测试副本中载入过战役，检查了理事、招募、阵营和陆军界面。已在 Unity 中检查 159 段视频的解码与透明通道。舰员和后期外星单位做了资源检查，尚未在战役中逐项触发。工坊使用 PMD 与 PMX 混合项目测试了预览、打包、读取及隔离安装。其他游戏版本和创意工坊同步尚未验证。

Windows 源码运行及构建使用 64 位 CPython 3.13，在独立虚拟环境中从仓库根目录执行以下命令。

```powershell
python -m pip install -r requirements.txt
python -m pip install --target engine/vendor -r engine/requirements.txt
python -m unittest discover -s tests -v
python studio.py
python freeze.py
```

`freeze.py` 生成 `dist/OrbitStudio`。已有输出目录时请选择新的路径，避免覆盖工程。若已有从完整 Mod 解压的四个资源及清单文件，可运行 `python mod/package.py <资源所在目录> <新压缩包.zip>`，使用仓库中的五份模板重新封包。原始 MMD 模型、游戏文件及个人工程均不随源码分发。

本项目是东方 Project 与《Terra Invicta》的免费非官方同人作品。感谢 ZUN／上海アリス幻樂団、各位模型作者与工具开发者。详见[署名](CREDITS.md)和[第三方组件](THIRD_PARTY.md)。反馈问题请附版本、操作步骤和已去除个人路径的错误信息。
