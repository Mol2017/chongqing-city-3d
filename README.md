# 重庆两江四岸数字孪生

[在线浏览重庆三维模型](https://mol2017.github.io/chongqing-city-3d/)

从长江与嘉陵江交汇的朝天门出发，沿江浏览渝中、江北和南岸。场景包含 7,718 个模型。可以切换昼夜、跟随滨江列车，也可以点击建筑查看高度来源和建模方式。

![从江上望向朝天门，来福士和两岸桥梁亮起夜灯](renders/江上望朝天门_夜景.png)

**直接进入场景**　[江上望朝天门](https://mol2017.github.io/chongqing-city-3d/?view=riverApproach&time=night) · [李子坝单轨穿楼](https://mol2017.github.io/chongqing-city-3d/?view=railLiziba&time=day) · [洪崖滴翠秋夜](https://mol2017.github.io/chongqing-city-3d/?view=dicuiSquare&time=night&season=autumn)

## 本地预览

仓库已包含完整场景。在仓库根目录运行以下命令，然后打开 <http://localhost:8765>。默认显示夜景，左上角可切换白天和夜晚。

```bash
python3 -m http.server 8765 --directory viewer
```

首屏城市数据约 3.5 MB，包含完整的来福士和洪崖洞几何模型。画面出现后就能旋转城市。查看器优先补齐镜头附近的建筑、道路和驳岸，随后自动加载远处和屏幕外的细节。网络中断时仍可浏览，恢复连接后自动续载。

全城细节和车流数据经无损压缩后共约 25 MB，纹理另计。左上角显示「已达完整画质」时，所有模型和纹理都已就绪。手机上点开城市信息可以切换昼夜、查看进度或重试。需要直接载入原始场景时可用 `?quality=full` 或固定机位截图参数 `?shot=…`。

## 模型与代码

项目参考论文中的方法，用地图轮廓、地形和建筑资料生成规格，再用 Python 搭建立面、屋顶和可动构件。地标有独立建模程序，普通街区按建筑类型批量生成。[Building New York City with Agents](https://arxiv.org/abs/2612.07444)

| 目录 | 内容 |
| --- | --- |
| [buildings/](buildings/) | 逐栋规格、资料和编译产物。可从[国泰艺术中心](buildings/w412612156/)查看一个完整示例。 |
| [cityagent/](cityagent/) | 建模 SDK、可复用构件、编译器和场景合成工具。 |
| [data/](data/) | 建筑轮廓、道路网、地形及沿岸补录数据。 |
| [viewer/](viewer/) | Three.js 查看器、场景清单与几何分块。GitHub Pages 从此目录发布。 |
| [tests/](tests/) · [replay/](replay/) · [renders/](renders/) | 自动化测试、建模回放和渲染对照图。 |

## 重新生成场景

以下示例使用 `uv` 创建 Python 环境，编译洪崖洞模型并渲染预览图，最后重新合成浏览器使用的场景。逐栋建模和验证步骤见[建模指南](BUILDER.md)。

```bash
uv venv .venv
uv pip install --python .venv/bin/python numpy shapely trimesh manifold3d mapbox_earcut requests scipy pillow meshoptimizer==0.2.30a0
.venv/bin/python -m cityagent.compile buildings/w939578294 --render
.venv/bin/python -m cityagent.compose
```

已有 `viewer/scene.json` 和原始几何分块时，可单独运行 `.venv/bin/python -m cityagent.overview` 重新打包。用 Node.js 18 以上版本运行 `node tests/streaming_codec.js`，可用浏览器的解码器逐栋核对顶点、颜色、索引、窗格和车流数据。启动本地预览后，安装 Playwright 和 Chrome 即可运行 `python3 tests/viewer_loading.py http://localhost:8765/`，检查手机慢网加载和断网恢复。

## 数据来源

- 建筑、道路和江面来自 © OpenStreetMap 贡献者。[OpenStreetMap](https://www.openstreetmap.org/copyright) · [ODbL](https://opendatacommons.org/licenses/odbl/)
- 沿岸建筑轮廓及估高取自 Yue Zheng 等人的 CBMF 数据集，楼高字段源自 3D-GloBFP。项目对重庆数据做了裁剪、投影、去重和轮廓简化。[CBMF](https://doi.org/10.5281/zenodo.18595960) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- 江北部分建筑轮廓取自 Qian Shi 等人的东亚建筑数据，由 Overture Maps 分发。[东亚建筑轮廓](https://zenodo.org/records/8174931) · [Overture 署名说明](https://docs.overturemaps.org/attribution/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- 高程使用 Mapzen / Tilezen 的 Terrarium 地形瓦片，包含 SRTM 等数据。[AWS Open Data](https://registry.opendata.aws/terrain-tiles/)
- 植被与裸地参考 ESA WorldCover 2021，并按道路和建筑轮廓裁切。© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. [WorldCover 2021 v200](https://doi.org/10.5281/zenodo.7254221) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

各地标的资料来源记录在对应目录的 `facts.json` 中。普通建筑的立面、窗灯和部分楼高采用估算值。
