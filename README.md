# 重庆两江四岸数字孪生

[在线浏览重庆三维模型](https://mol2017.github.io/chongqing-city-3d/)

从长江与嘉陵江交汇的朝天门出发，沿江浏览渝中、江北和南岸。场景包含 7,718 个模型。可以切换昼夜、跟随滨江列车，也可以点击建筑查看高度来源和建模方式。

![从江上望向朝天门，来福士和两岸桥梁亮起夜灯](renders/江上望朝天门_夜景.png)

**直接进入场景**　[江上望朝天门](https://mol2017.github.io/chongqing-city-3d/?view=riverApproach&time=night) · [李子坝单轨穿楼](https://mol2017.github.io/chongqing-city-3d/?view=railLiziba&time=day) · [洪崖滴翠秋夜](https://mol2017.github.io/chongqing-city-3d/?view=dicuiSquare&time=night&season=autumn)

## 从街巷看山城

| 机位 | 可以看到什么 |
| --- | --- |
| [十八梯 · 夜](https://mol2017.github.io/chongqing-city-3d/?view=shibati&time=night) | 补录轮廓原本封住了地图中的梯道。沿步道留出通道，在两侧生成带木廊和瓦檐的店面。 |
| [南岸 · 涂山路立交](https://mol2017.github.io/chongqing-city-3d/?view=tushanRoad&time=day) | 从侧面看上下层匝道、支座和街边楼。两层匝道原先同时穿进一栋八层楼。 |
| [渝中 · 坡地住宅](https://mol2017.github.io/chongqing-city-3d/?view=hillCourt&time=day) | 三栋塔楼落在同一层裙楼屋面，低侧露出商铺和挡墙。 |
| [弹子石 · 泰昌路连廊](https://mol2017.github.io/chongqing-city-3d/?view=hillWalk&time=day) | 连廊按下方车道标高抬升，两侧分别接入电梯和坡地花园。 |
| [弹子石 · 梯坎与树荫](https://mol2017.github.io/chongqing-city-3d/?view=hillSteps&time=day) | 站在梯坎下看三段台阶、平台、栏杆和树荫。 |

[沿街建筑处理](cityagent/street_fit.py)对照最终路面三角形与建筑底面，只处理高度相交且平面重叠超过 0.3 平方米的普通建筑。255 栋退让，其中 14 栋分成多个体块。另有 7 处车道上方改为敞开雨棚。少数补录轮廓没有足够空间时，程序在原地块外 15 米内寻找可用位置。点击建筑可查看改动说明。

[立交桥处理](cityagent/viaducts.py)沿原桥跨调整 143 个桥墩，并在净空允许处加设盖梁和箱梁。[街道边缘处理](cityagent/street_edges.py)从已有路缘向外铺设约 169 公里人行道，其中约 42 公里设有临空侧挡墙和护栏。退让范围、雨棚、桥梁支承、铺装和绿化均为三维场景推定，未修改源地图。

[山坡建筑处理](cityagent/relief.py)沿底边取样，对照最终地形三角面，为 404 栋建筑补足坡下基座，另有 192 栋调整了坡上标高，两项可能重叠。[梯道生成](cityagent/hill_stairs.py)将地图中标为台阶的线路与已生成的路面配对，在 195 条有坡度的线路上估算出 20,273 级台阶。步道位置取自 OpenStreetMap，台阶数、商铺名称、建筑装饰和绿化均为建模推定。点击新建的楼体可看推定依据。

场景设计参考了[重庆市政府对十八梯及山城巷的介绍](https://www.cq.gov.cn/ywdt/zwhd/qxdt/202105/t20210527_9333107.html)、[山城步道沿途的梯坎与绿荫](https://www.cq.gov.cn/ywdt/jrcq/202205/t20220510_10699003.html)和[渝中区老旧小区改造资料](https://www.cqyz.gov.cn/bm_229/qfzggw/zwgk_97157/jczwgk/ywjyxxgk/pzjgxx/pfwj/fgwbmpzxx/202208/t20220804_10977399.html)。

## 本地预览

仓库已包含完整场景。在仓库根目录运行以下命令，然后打开 <http://localhost:8765>。默认显示夜景，左上角可切换白天和夜晚。

```bash
python3 -m http.server 8765 --directory viewer
```

首屏城市数据约 3.6 MB，包含完整的来福士和洪崖洞几何模型。画面出现后就能旋转城市。查看器优先补齐镜头附近的建筑、道路和驳岸，随后自动加载远处和屏幕外的细节。近景就绪后，查看器按压缩包大小安排后续下载，后台队列的预算为 2 MiB。手机保持最多三个分块同时解码。网络中断时仍可浏览已加载的部分，恢复连接后自动续载。

全城细节和车流数据经无损压缩后共约 26.5 MB，纹理另计。左上角显示「已达完整画质」时，所有模型和纹理都已就绪。手机上点开城市信息可以切换昼夜、查看进度或重试。需要直接载入原始场景时可用 `?quality=full` 或固定机位截图参数 `?shot=…`。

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
uv pip install --python .venv/bin/python numpy "shapely>=2.0" trimesh manifold3d mapbox_earcut requests scipy pillow meshoptimizer==0.2.30a0
.venv/bin/python -m cityagent.compile buildings/w939578294 --render
.venv/bin/python -m cityagent.compose
```

已有 `viewer/scene.json` 和原始几何分块时，可单独运行 `.venv/bin/python -m cityagent.overview` 重新打包。用 Node.js 18 以上版本运行 `node tests/streaming_codec.js`，可用浏览器的解码器逐栋核对顶点、颜色、索引、窗格和车流数据。启动本地预览后，安装 Playwright 和 Chrome 即可运行 `python3 tests/viewer_loading.py http://localhost:8765/`，检查手机慢网加载和断网恢复。

在仓库根目录运行以下检查。地形检查会列出需单独判断的模型，例如建在独立广场上的大剧院。逐栋测试还会检查塔楼与裙楼的接触面、梯道净空和连廊下方的车行空间。

```bash
.venv/bin/python -m cityagent.relief
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
node tests/surfaces.js
node tests/streaming_queue.js
```

## 数据来源

- 建筑、道路和江面来自 © OpenStreetMap 贡献者。[OpenStreetMap](https://www.openstreetmap.org/copyright) · [ODbL](https://opendatacommons.org/licenses/odbl/)
- 沿岸建筑轮廓及估高取自 Yue Zheng 等人的 CBMF 数据集，楼高字段源自 3D-GloBFP。项目对重庆数据做了裁剪、投影、去重和轮廓简化。[CBMF](https://doi.org/10.5281/zenodo.18595960) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- 江北部分建筑轮廓取自 Qian Shi 等人的东亚建筑数据，由 Overture Maps 分发。[东亚建筑轮廓](https://zenodo.org/records/8174931) · [Overture 署名说明](https://docs.overturemaps.org/attribution/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- 高程使用 Mapzen / Tilezen 的 Terrarium 地形瓦片，包含 SRTM 等数据。[AWS Open Data](https://registry.opendata.aws/terrain-tiles/)
- 植被与裸地参考 ESA WorldCover 2021，并按道路和建筑轮廓裁切。© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. [WorldCover 2021 v200](https://doi.org/10.5281/zenodo.7254221) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

各地标的资料来源记录在对应目录的 `facts.json` 中。普通建筑的立面、窗灯和部分楼高采用估算值。
