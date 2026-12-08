# 重庆两江四岸数字孪生

用智能体把重庆渝中半岛和两江对岸一栋一栋写成 Python 程序，复现论文
[Building New York City with Agents](https://arxiv.org/html/2612.07444)（arXiv 2612.07444）的做法。

每栋建筑是一个文件夹 `buildings/<id>/`，里面有：

| 文件 | 内容 |
|---|---|
| `spec.json` | 地图轮廓、体量分区、楼层（L0–L2），来自 OpenStreetMap 和地形，部分经智能体修订 |
| `facts.json` | 智能体查到的事实、来源和可信度（中文） |
| `plan.md` | 动手写代码前的计划 |
| `building.py` | `build_building(spec)` 和 `run_tests(b)` |
| `model.glb`、`model.urdf`、`meshes/`、`preview.png`、`metrics.json` | 编译输出 |

## 流程

1. **取证**（`cityagent/ground.py`）：OSM 建筑轮廓、道路、江面，加 Terrarium 高程瓦片，生成每栋的草稿规格。不调用模型。
2. **规格修订**（`cityagent/spec.py`）：智能体按名称、标签和检索结果修正高度和层数，理由写进规格。
3. **逐栋建造**：智能体读 `BUILDER.md`，查资料、写 `facts.json` 和 `plan.md`，再写 `building.py`，编译（`cityagent/compile.py` 六道检查）、渲染（`cityagent/render.py`）、挑错、修改。
4. **技能提炼**（`cityagent/evolve.py`）：把多栋程序里重复出现的结构合并成可复用技能，过三道关（功能测试、形式检查、回放）。
5. **街区部署**（`cityagent/stamp.py`、`cityagent/recipecheck.py`）：普通建筑按类型调用配方批量生成。
6. **合成**（`cityagent/compose.py`）：地形、两江（嘉陵江青绿、长江土黄）、道路、全部建筑和游轮合成为 `viewer/scene.json` 和 `viewer/scene-*.bin`。

## 现状

- **完成**：60 个由智能体逐栋建造的程序，全部编译通过。包括来福士、洪崖洞、解放碑片区、江北嘴、南岸、人民大礼堂，六座跨江大桥（千厮门、东水门、朝天门、黄花园、石板坡、南纪门），长江索道，以及三种船型共七艘游轮。
- **未完成**：技能库（`cityagent/skills/` 里的 `modern_*`、`trad_*`）和普通建筑配方在中途停下，没有通过全部关卡。其余约 1 900 栋建筑在场景里仍是灰色的草稿体量。`replay/` 是技能回放检查的中间结果。
- **可信度**：只有部分地标的高度和层数有出处，大多数外观细节来自模型的记忆或按类型推测，没有照片对照。每栋的 `facts.json` 写明了哪些查证过、哪些没有。

## 运行

```bash
uv venv .venv && uv pip install --python .venv/bin/python numpy shapely trimesh manifold3d mapbox_earcut requests scipy pillow
```

```bash
.venv/bin/python -m cityagent.compile buildings/w939578294 --render
```

```bash
.venv/bin/python -m cityagent.compose
```

```bash
python3 -m http.server 8765 --directory viewer
```

然后打开 <http://localhost:8765>。页面可以切换白天和夜晚。出静态图用 `?shot=<视角>&time=day|night&t=<秒>`，例如：

```bash
google-chrome --headless=new --no-sandbox --hide-scrollbars --window-size=1920,1080 --use-angle=swiftshader --enable-unsafe-swiftshader --virtual-time-budget=20000 --screenshot=renders/夜晚.png "http://localhost:8765/?shot=confluence&time=night&t=30"
```

视角有 `confluence`、`jiefangbei`、`hongyadong`、`jiangbeizui`、`nanbin`、`chaotianmen`、`cableway`、`hall`、`over`。

## 数据来源

- 建筑、道路、江面：© OpenStreetMap 贡献者，按 [ODbL](https://opendatacommons.org/licenses/odbl/) 协议提供（`data/osm_*.json` 及由此生成的规格和模型）。
- 高程：AWS Open Data 上的 Terrarium 地形瓦片（Mapzen / Tilezen joerd），包含 SRTM 等公开数据源。
- 各建筑的事实来源见各自的 `facts.json`。
