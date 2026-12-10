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

首次打开即可旋转城市。查看器先显示保留外墙和屋顶的远景，再优先载入镜头附近的原始建筑、道路和驳岸，随后补全远处和屏幕外的模型。已经载入的细节会保留。左上角「已达完整画质」表示全城模型和纹理已就绪；切换视角可以直接查看。网络中断时可以继续浏览，恢复连接后自动续载。完整模型分块合计约 109 MB（压缩后）。`?quality=full` 和固定机位截图（`?shot=…`）仍可直接打开原场景。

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

## 数据来源

- 建筑、道路和江面来自 © OpenStreetMap 贡献者。[OpenStreetMap](https://www.openstreetmap.org/copyright) · [ODbL](https://opendatacommons.org/licenses/odbl/)
- 沿岸建筑轮廓及估高取自 Yue Zheng 等人的 CBMF 数据集，楼高字段源自 3D-GloBFP。项目对重庆数据做了裁剪、投影、去重和轮廓简化。[CBMF](https://doi.org/10.5281/zenodo.18595960) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- 江北部分建筑轮廓取自 Qian Shi 等人的东亚建筑数据，由 Overture Maps 分发。[东亚建筑轮廓](https://zenodo.org/records/8174931) · [Overture 署名说明](https://docs.overturemaps.org/attribution/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- 高程使用 Mapzen / Tilezen 的 Terrarium 地形瓦片，包含 SRTM 等数据。[AWS Open Data](https://registry.opendata.aws/terrain-tiles/)
- 植被与裸地参考 ESA WorldCover 2021，并按道路和建筑轮廓裁切。© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. [WorldCover 2021 v200](https://doi.org/10.5281/zenodo.7254221) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

各地标的资料来源记录在对应目录的 `facts.json` 中。普通建筑的立面、窗灯和部分楼高采用估算值。
