# 重庆两江四岸数字孪生

[在线浏览重庆三维模型](https://mol2017.github.io/chongqing-city-3d/)

用智能体把重庆渝中半岛和两江对岸一栋一栋写成 Python 程序，复现论文
[Building New York City with Agents](https://arxiv.org/html/2612.07444)（arXiv 2612.07444）的做法。

逐栋编写的模型保存在 `buildings/<id>/` 中。

| 文件 | 内容 |
|---|---|
| `spec.json` | 地图轮廓、体量分区、楼层（L0–L2），来自 OpenStreetMap 和地形，部分经智能体修订 |
| `facts.json` | 智能体查到的事实、来源和可信度（中文） |
| `plan.md` | 动手写代码前的计划 |
| `building.py` | `build_building(spec)` 和 `run_tests(b)` |
| `model.glb`、`model.urdf`、`meshes/`、`preview.png`、`metrics.json` | 编译输出 |

## 本地预览

仓库里已经包含完整场景。在仓库根目录运行以下命令，然后打开 <http://localhost:8765>。首次打开默认为夜景，左上角可以切换白天和夜晚。

```bash
python3 -m http.server 8765 --directory viewer
```

## 流程

1. **取证**（`cityagent/ground.py`）：OSM 建筑轮廓、道路、江面，加 Terrarium 高程瓦片，生成每栋的草稿规格。不调用模型。
2. **规格修订**（`cityagent/spec.py`）：智能体按名称、标签和检索结果修正高度和层数，理由写进规格。
3. **逐栋建造**：智能体读 `BUILDER.md`，查资料、写 `facts.json` 和 `plan.md`，再写 `building.py`，编译（`cityagent/compile.py` 六道检查）、渲染（`cityagent/render.py`）、挑错、修改。
4. **技能提炼**（`cityagent/evolve.py`）：把多栋程序里重复出现的结构合并成可复用技能，过三道关（功能测试、形式检查、回放）。
5. **街区部署**（`cityagent/stamp.py`、`cityagent/recipecheck.py`）：普通建筑按类型调用配方批量生成。
6. **合成**（`cityagent/compose.py`）：地形、两江（嘉陵江青绿、长江土黄）、道路、全部建筑和游轮合成为 `viewer/scene.json` 和 `viewer/scene-*.bin`。

## 现状

页面底部第三个快捷视角是「东水门望朝天门」。点「收起视角」可以隐藏快捷按钮和下拉菜单，再点「展开视角」即可恢复。本轮九项修改还包括水晶连廊西端、滴翠广场和朝天门泊位。[本轮修改清单、实景依据和直达机位](本轮修改清单.md)

- 场景共 7,718 个模型，其中 77 个地标、桥梁、车站与船舶模型逐项建造，7,637 个由配方生成，另有 4 个草模。全部已编写的模型通过合成。包括来福士、洪崖洞、解放碑片区、江北嘴、南岸、人民大礼堂，六座跨江大桥（千厮门、东水门、朝天门、黄花园、石板坡、南纪门），长江索道，以及原有七艘游轮和本轮新增的三艘港区靠泊船。
- **普通街区**使用 `cityagent/skills/district.py` 按轮廓、楼层和用途生成。原有街区现有 1,876 个按配方生成的模型。升格为地标的建筑和并入地标的楼座各计一次。另有 4 个轮廓的底部高于地面，尚待核实其承托建筑。现代和传统地标技能库的历史回放检查仍未全部完成。
- **大剧院后方的江北嘴**补入金融城9号四座塔楼及裙房，并补录18栋街区建筑。视角菜单中的「大剧院后方·江北嘴建筑群」复现标注时的方向，「北滨二路·金融城9号四座塔楼」可近看酒店的折面塔冠。四座塔楼合为一个可点击地标，楼高与层数采用施工方资料。附楼估高与轮廓来源可点击查看。[施工单位资料](https://www.bucng.cn/new_1/146.html) · [街区补录数据](data/jiangbei_theatre_buildings.json) · [同机位前后对照](renders/江北嘴大剧院后方_补建前后.jpg)
- **庆隆海客瀛洲**的 A、B、C 栋共用长江滨江路一侧的裙房。住宅窗、退台花园和圆形楼顶参考了现场照片，窗灯和入口照明按场景设计。沿岸视角菜单可切换到三栋全景或 C 栋楼顶。[实景研究图 11](https://gdylzz.ijournals.cn/gdyl/article/pdf/202403003#page=7) · [三栋夜景](renders/庆隆海客瀛洲_三栋夜景.png) · [C 栋近景](renders/庆隆海客瀛洲_C栋楼顶夜景.png) · [改造前后](renders/庆隆海客瀛洲_夜景前后对比.jpg)
- **东水门、江北嘴和南山**新增四处可单独查看的地标。湖广会馆将 36 个地图建筑轮廓归入同一组院落。江北嘴新增明玉珍睿陵陈列馆和 198.6 米高的西南证券总部，南山新增 28.8 米高的一棵树观景阁。四处均可在「两江沿岸视角」选择。[昼夜对照](renders/四处新增地标_昼夜对照.jpg)
- **两江对岸地标**包括江北嘴的国华金融中心与德肋撒堂，以及南岸的长江国际双塔、觉林寺报恩塔、弹子石法国水师兵营旧址。国华双塔保留各自的地图轮廓和跨楼连廊，长江国际用 CBMF 高层轮廓补上了裙房以上的两座塔楼。钟楼、白砖塔和兵营拱廊分别按历史资料与照片建模。
- **沿江补录**在当前场景显示 5,116 栋 CBMF 建筑，其中渝中 1,029 栋、江北 684 栋、南岸 3,403 栋。江北另有 16 栋采用 Shi 等人的东亚建筑轮廓。剧院南侧有两条预测轮廓与露天停车场重叠，两条原始记录保存在数据文件中。首批收录三条滨江道路周边的 2,334 栋，随后按建筑中心距两江的距离补入 2,015 栋，其中 1,064 栋位于岸线 400 米以内。近岸纳入 65 平方米以上的建筑，400 至 760 米内选取 160 平方米以上的建筑，760 至 1,000 米内补入 320 平方米以上且估高至少 48 米的楼宇。导入时检查陆地、坡差及与已有建筑和道路的重叠。来福士对岸、千佛寺、弹子石与江北嘴的后续补录分别保存在 `data/bank_infill.json`、`data/river_quarters.json`、`data/danzishi_blocks.json` 和 `data/jiangbeizui_blocks.json`。
- **朝天门广场**采用 201 米主广场标高，建有零公里标志、树池、石栏及两侧题刻。沿两江约 1.05 公里的滨水段按地图岸线设置观景步道、下江梯道及五处浮码头。新增泊位和船型按场景比例布置。
- **滨江道路**沿 OpenStreetMap 中心线绘制南滨路、北滨一路、北滨二路、嘉陵江滨江路和长江滨江路，区分路面、高架和隧道。车道线、人行道、树木、路灯和高架护栏按路宽与地形生成。水面反射当前视角中的建筑、桥梁和灯光。
- **立面与夜景**按街区和用途搭配住宅抹灰、屋面和办公玻璃的颜色。住宅窗灯按户亮灭，写字楼按楼层和连续开间亮灯，店面保留较暖的底层光。洪崖洞的檐口和来福士的弧形帆面各有独立照明。朝天门广场按模型中 30 处栏杆灯、地面嵌灯与题刻灯的位置计算照明。街灯照亮相邻路面和地形，江面按水波拉开建筑和桥灯的实际倒影。
- **可信度**按来源区分。地标查证情况见各自的 `facts.json`。普通建筑的窗墙、阳台、材质和灯光按类型推测。CBMF 补录建筑的层数由估高推算，斑马线和公交站根据地图定位，设施外形、灯位与车辆运行时刻按场景模拟。

## 来福士与建筑日景

在「两江沿岸视角」选择「来福士·江面俯看水晶连廊」，可沿江口视线看见连廊向江侧弯出的弧线。东西两端均保留完整拱口，半圆玻璃观景台从端面伸出。连廊外廓按公开尺寸建模，端部平台和横肋分格按实拍估算。[修改前后轮廓对照](renders/来福士_水晶连廊外形对照.png) · [设计方实景与说明](https://www.safdiearchitects.com/projects/raffles-city-chongqing) · [塔楼日景](renders/来福士_江上日景.png) · [连廊近景](renders/来福士_水晶连廊日景.png)

日间幕墙使用从朝天门、江北嘴、解放碑和南岸采样的四组场景全景。转动视角时，窗面反射的天空和楼影随角度变化，近看还可辨认窗框、窗洞内侧与遮阳帘。采样全景和晨间光照均来自三维模型。[建筑日景同机位对比](renders/建筑日景_同机位对比.jpg)

更新天际线后，可在静态预览运行时用 `python3 -m cityagent.bake_daylight --viewer http://localhost:8765` 重新生成反射贴图。此导出命令使用 Playwright、Pillow 和 Chrome。

## 来福士对岸、大剧院街区与车流

来福士隔江相望的南岸按实际轮廓区分了慈云寺院内的八处建筑、安达森洋行的八栋仓库、阳光100住宅，以及长嘉汇坡地商场与弹子石老街。仓库分为砖木灰瓦和玻璃立面的更新建筑，老街保留深色瓦脊和木窗。面江住宅加了阳台和挑板，商场有可见的退台和栏杆。寺院各栋殿房的用途、屋架尺寸与立面细节为近似表达。[安达森洋行改造设计](https://www.fcjz.com/archive/p/5c09f0db2df185001616759d) · [慈云寺建筑背景](https://www.cqtzb.gov.cn/web/article/1415791331826307072/web/content_1415791331826307072.html) · [弹子石老街设计](https://www.cqadi.com.cn/page/news-center/shandijianzhu/20230105/524809.html)

重庆大剧院周边细化了 18 栋办公建筑。国金中心五座塔楼沿各自的平面和高度建模，主塔高 300 米。嘉陵江索道旧北站沿用历史站房的位置，可从江侧看到进深约六米的开口、站台和桁架。[国金中心建筑师资料](https://www.wongtung.com/en/projects/chongqing-ifs/) · [索道博物馆项目资料](https://whlyw.cq.gov.cn/zwgk_221/fdzdgknr/czyjs/js/202108/t20210831_9643341.html)

车辆沿四岸街道、匝道、隧道和五座公路桥行驶。小汽车、黄色出租车和公交车各有独立模型。场景有 151 处按地图定位的人行横道、23 座公交候车亭，带信号灯的车道会停车排队。车身顺道路坡度俯仰，夜间车灯在路面形成光斑。车流密度、信号配时与车型均为模拟值。

在「两江沿岸视角」的「街区与车流」中选择机位。连续观看车流可用 `?view=streetTraffic&time=night`，用 `?shot=streetTraffic&time=night&t=30` 重现同一帧。[南滨路车流短片](renders/南滨路车流_十秒夜景.mp4) · [来福士对岸日景](renders/来福士对岸楼群_日景.png) · [慈云寺与安达森洋行](renders/慈云寺与安达森洋行_日景.png) · [剧院与江北嘴夜景](renders/大剧院与江北嘴街区_夜景.png)

## 滨江轻轨与跨江地铁

页面底部的「滨江轻轨」会跟随 2 号线沿嘉陵江运行。方向牌、车身绿带和跨座式转向架可在近景查看。六节车厢分别沿弯道转向，列车在黄花园、大溪沟、曾家岩、牛角沱、李子坝和佛图关减速停车，朝侧式站台开门。下拉菜单「轨道交通」还可以切换到站台候车，或者从两座桥的侧面看 6 号线列车在公路下层双向过江。两座桥之间的小什字隧道接续同一趟行程。[滨江日景](renders/滨江轻轨_沿江日景.png) · [大溪沟夜间会车](renders/大溪沟站_夜间会车.png) · [千厮门下层列车](renders/千厮门大桥_下层列车.png) · [15 秒运行短片](renders/重庆轻轨_沿江停站与过桥.mp4)

线路平面采用项目内的 OpenStreetMap 轨道，双层桥上的钢轨按已建桥模的下层轨道板定位。2 号线的标高按桥下净空、沿江公路和车站位置拟合。站台、雨棚和街道电梯按实景特征建模，车辆尺寸、停站时长与发车间隔均为演示参数。[2 号线车辆实景](https://www.cq.gov.cn/zwgk/zfxxgkzl/fdzdgknr/zdxm/dtxx/202405/t20240524_13235441.html) · [黄花园站电梯改造实景](https://wap.cq.gov.cn/zwgk/zfxxgkml/zdlyxxgk/jt/jtzx/202605/t20260528_15709853.html) · [市住房城乡建委的 6 号线资料](https://zfcxjw.cq.gov.cn/zjzj/tszj/gdjt/202211/t20221128_11340139.html)

复现画面可用 `?shot=railRide&time=day&t=0`、`?shot=railDaxi&time=night&t=35` 和 `?shot=railQian&time=day&t=0`。站台看开门用 `?shot=railBoard&time=night&t=44`。时间单位为秒。

### 李子坝单轨穿楼

点底部「李子坝穿楼」从临江一侧看列车从楼洞驶出。「轨道交通」菜单里的「街边观景平台」可以换到行人的高度仰看。两种机位都连接到同一趟双向 2 号线服务。互动入口是 `?view=railLiziba&time=day`，在 `?shot=railLiziba&time=day&t=12.52` 可重现车头出楼的一帧。[穿楼日景](renders/李子坝_单轨穿楼_日景.png) · [穿楼夜景](renders/李子坝_单轨穿楼_夜景.png) · [列车出楼短片](renders/李子坝_列车出楼.mp4)

李子坝正街 39 号的站楼和观景平台位于原地形边界以西约 1.2 公里。西延部分沿用原地图坐标与高程基准，轨道连接到佛图关以西。楼内的两条导轨、两端洞口和两侧站台独立建模。站台临轨侧按车身宽度收边，楼高、轨面标高、住宅窗格和发车时刻为近似值。附近街道、楼体和山坡采用 OpenStreetMap、CBMF 及原项目的 Terrarium 地形数据。[重庆市政府车站实景](https://www.cq.gov.cn/zjcq/cycq/jplyxl/dsy/dsjp/202608/t20260826_15982335.html) · [站楼轮廓](https://www.openstreetmap.org/way/481835399) · [穿楼轨道](https://www.openstreetmap.org/way/584178334) · [观景平台位置](https://www.openstreetmap.org/node/6874556537) · [CBMF 建筑高度](https://doi.org/10.5281/zenodo.18595960)

## 洪崖洞与嘉滨路

点底部「洪崖洞」，从戴家巷一侧看吊脚楼怎样沿嘉陵江南岸逐层退向崖顶。临江柱脚落在岩台上，后排接入山体。一楼出嘉滨路，顶层城市阳台经人行道接沧白路。[依山日景](renders/洪崖洞_依山日景.png) · [依山夜景](renders/洪崖洞_依山夜景.png) · [同机位改造前后](renders/洪崖洞_同机位前后.jpg)

从视角菜单进入戴家巷栈道，可以沿木栏望向招牌楼。切到顶层城市阳台，江面和千厮门大桥在左侧，沧白路在右侧。[戴家巷栈道](renders/洪崖洞_崖壁栈道.png) · [顶层城市阳台](renders/洪崖洞_顶层城市阳台.png)

从模型东段横切，嘉滨路与沧白路在这一剖面相差约 48 米。剖面按相同比例绘出砂岩、楼板、临江木柱和两条街面。[沿崖建筑剖面](renders/洪崖洞_依山剖面.png)

这次按市住建委保存的 2002 年裸崖照片判断砂岩层和岩台走向，对照市政府 2026 年 8 月发布的立面照与戴家巷侧景校对屋顶、栈道和林木。栈道取自地图，楼下隐蔽岩面、坡侧屋高和灯光为场景估算。[历史崖面](https://zfcxjw.cq.gov.cn/cqcjdag/csjy/202504/t20250416_14526589.html) · [现状立面](https://www.cq.gov.cn/zjcq/cycq/jplyxl/dsy/dsjp/202608/t20260826_15982330.html) · [戴家巷侧景](https://www.cq.gov.cn/ywdt/jrcq/202204/t20220428_10666608.html)

从千厮门大桥看，前排是山墙朝江的沿街商屋，中层是敞廊和石拱门，西端招牌楼逐级收窄。嘉滨路的车道和人行道共用一层桥面，能看到桥下的横梁和双柱。景区西侧的两座观景亭以一座横桥相连。桥后水帘落到雕塑岩台，再从宽石唇跌入一层广场前的水池。[桥上白天](renders/洪崖洞_桥上日景.png) · [西端招牌夜景](renders/洪崖洞_西端招牌.png) · [石拱门近景](renders/洪崖洞_嘉滨路门廊.png) · [洪崖滴翠](renders/洪崖洞_洪崖滴翠.png)

2026 年 12 月 4 日的临街照片用于校对双面红字、金字竖招、檐灯和柱脚照明。11 月 14 日的照片用于定位西侧崖壁和双亭。9 月 10 日的桥上日景用于校对山墙、圆饰窗裙、玻璃电梯与桥面结构。各栋开间、店内陈设、岩石形态和照度均按照片估算。[12 月 4 日临街夜照](https://www.flickr.com/photos/205037743@N07/55689523333/) · [11 月 14 日西侧崖壁](https://www.flickr.com/photos/204929590@N05/55690200885/) · [9 月 10 日桥上实拍](https://www.flickr.com/photos/205042624@N05/55595452572/)

「洪崖洞西端·瀑布到嘉滨路」（`dicuiFrontage`）可一次看到招牌楼、洪崖滴翠、戴家巷坡屋和上下两层嘉滨路。浅色弧形窗墙与右侧错层灰瓦屋顶按临江航拍区分，临街入口的位置和高差取自道路模型。被树冠遮住的铺面、坡屋高度和夜间照度按照片估算。[六张实拍](viewer/hongya-west-photos.html) · [白天渲染](renders/洪崖洞西端_临江日景.png) · [夜晚渲染](renders/洪崖洞西端_临江夜景.png) · [同机位前后对照](renders/洪崖洞西端_重建前后.jpg)

新增视角为依山全景（`hongyaCliff`）、戴家巷栈道（`hongyaCliffWalk`）、顶层阳台（`hongyaCangbai`）。也可选择千厮门大桥（`hongyadong`）、西端招牌（`hongyaWest`）、临江正立面（`hongyaFront`）、石拱门（`hongyaArcade`）、上层露台（`hongyaTerrace`）、洪崖滴翠（`hongyaFalls`）和江北岸远景（`hongyaRiver`）。

## 江中小岛与石梁

在「两江沿岸视角」下拉菜单的「江中小岛与石梁」中选「珊瑚坝·江心湿地」，即可从石板坡长江大桥西侧望向珊瑚坝。菜单还能走近白鹭觅食的卵石浅滩和洲脊的芦丛，转到东水门大桥下看龙门浩两段石梁与龟背石上的「龙门浩月」，或到江北嘴一侧看岛尖航标和朝天门大桥下的石脊。[四处昼夜近景](renders/江中小岛_昼夜近景.jpg) · [龙门浩双石梁](renders/龙门浩_双石梁.png) · [桥下石脊](renders/朝天门大桥_桥下石脊.png)

五处岛体使用长江水面关系中各自的地图内环。珊瑚坝高处有成片草甸、芦穗和低矮灌丛，低处过渡为砂砾岸和湿石；地图上的洲内小径沿地形显露，季节性过水段在当前水位下没入江中。石梁有顺流岩脊、横向裂隙和干湿水线，近岸波纹随岸形转弯。场景采用固定的出水期水位，洲脊起伏、石刻字形与位置、单株植被和鸟群位置均为近似建模。[长江地图轮廓](https://www.openstreetmap.org/relation/9087399) · [珊瑚坝生态修复](https://www.cq.gov.cn/ywdt/zwhd/qxdt/202309/t20230920_12355696.html) · [珊瑚坝白鹭](https://slj.cq.gov.cn/ztzl_250/hzzjsst/sstdt/202103/t20210312_8990678.html) · [龙门浩石梁实景](https://cq.cqnews.net/html/2020-05/12/content_50924694.html)

夜间的「朝天门桥左3号」在地图标注的位置显示绿色定光，灯的倒影随水波和观察角度变化。塔身比例按场景估算。固定机位可用 `?shot=islandSanhu&time=day&t=30`、`?shot=islandBedding&time=day&t=30` 或 `?shot=islandBeacon&time=night&t=30`。[航标地图位置](https://www.openstreetmap.org/node/11975440697) · [长江重庆航道局公布的灯色](https://www.mot.gov.cn/fuwu/yujingtishi/cjhangdaotonggao/202608/t20260822_4222999.html)

## 解放碑与步行街

点页面底部「解放碑」从广场北侧稍高处望碑，能同时看清竖排碑名、两面钟和环绕碑座的花坛。日夜截图使用 `?shot=jiefangbei&time=day&t=30` 或 `?shot=jiefangbei&time=night&t=30`。[广场北侧日景](renders/解放碑_广场北侧_日景.png) · [广场北侧夜景](renders/解放碑_广场北侧_夜景.png)

在「解放碑步行街」菜单选「民族路·街面望碑」（`jieMinzu`）可以回到街面看橱窗。菜单中也有民权路、邹容路、广场俯看、碑身近景和商圈天际线。[民族路日景](renders/解放碑步行街_日景.png) · [民族路夜景](renders/解放碑步行街_夜景.png) · [广场俯看](renders/解放碑广场_俯看.png) · [民权路望时代广场](renders/解放碑民权路_夜景.png) · [广场细化前后](renders/解放碑广场_同机位对比.jpg)

四个街口沿地图中的民族路、民权路与邹容路两端接入广场。重庆时代广场两块媒体屏分别朝向广场和民族路。碑座八级台阶、四面钟和朝北偏东的七字碑名按文物资料处理。花坛、庭灯和三栋临街商场的橱窗参考现场照片，店面陈列、屏幕海报和灯光为场景设计，碑名采用衬线字体近似。[重庆市文旅委文物资料](https://whlyw.cq.gov.cn/zjwl/yzq/cqwlzy/zqwwzy/202405/t20240514_13203460.html) · [重庆市地方志资料](https://dfz.cq.gov.cn/zqlswh/fjms_417821/202311/t20231102_12511619.html) · [渝中区政府实景照片](https://www.cqyz.gov.cn/zjyz/lyyz/lswh/tk/202501/t20250106_14048621.html) · [重庆市政府昼夜照片](https://www.cq.gov.cn/zjcq/cycq/jplyxl/dsy/dsjp/202608/t20260826_15982337.html) · [广场地图](https://www.openstreetmap.org/way/1358370847)

## 朝天门大桥

点页面底部「朝天门大桥」从下游回望。横屏可见钢拱、两座主桥墩和江面倒影，竖屏沿桥身斜看，近处的桥墩与远端拱脚前后错开。互动入口为 `?view=chaotianmen&time=night`，固定夜景为 `?shot=chaotianmen&time=night&t=30`。[下游日景](renders/朝天门大桥_下游望主拱_日景.png) · [亮灯后的钢拱](renders/朝天门大桥_下游望主拱_夜景.png)

## 人民大礼堂与人民广场

从博物馆前的弧形台阶望向大礼堂，视线穿过红灰花岗石铺装、四列三跨的牌楼、两侧花台和礼堂主阶。反向可以看到三峡博物馆的砂岩馆体、倾斜的弧形玻璃前厅和屋顶采光穹顶。广场两侧设球形庭灯、座椅和休憩亭，夜间台阶边灯照亮踏步，三重檐下的轮廓灯勾出礼堂屋顶。[昼夜近景](renders/人民大礼堂与广场_昼夜近景.jpg) · [广场夜景](renders/人民广场_中轴夜景.png) · [博物馆前厅](renders/三峡博物馆_广场入口.png)

页面底部「人民大礼堂」打开中轴视角。下拉菜单还可以走近彩绘牌楼、礼堂石阶、广场花园或博物馆前厅，也可以看全景。固定日夜画面用 `?shot=hall&time=day&t=30` 或 `?shot=hall&time=night&t=30`。

主要步行区和两侧台阶采用地图轮廓，地下车道保留原有连接。14 栋相邻建筑用匹配轮廓的 CBMF 估高更新，两处低层配楼、牌楼尺寸、场地标高、灯位和种植按实景比例估算。[广场地图](https://www.openstreetmap.org/way/176115053) · [大礼堂管理处的广场资料与照片](https://www.cqdlt.cn/aspx/ch/aboutRmgc.aspx?classid=11) · [渝中区政府的牌楼资料](https://www.cqyz.gov.cn/zjyz/lyyz/ctjq/202210/t20221005_11164464.html) · [文化和旅游部的博物馆建筑资料](https://www.mct.gov.cn/whzx/tpxw/200506/t20050620_828185.htm) · [CBMF 数据集](https://zenodo.org/records/18595960)

## 长江索道

新华路站与上新街站之间的两辆轿厢沿同一条悬链线相向运行。行走轮架随索面俯仰，乘客舱保持水平。入夜后，暖白灯带沿车顶、窗柱和底边点亮，转角可见顶部的琥珀灯和下方的红灯。透过玻璃能看到顶灯照亮的扶手与乘客。两厢停稳后向中央站台开门，门扇上的底灯随门滑开。灯位参考中新社记者周毅于 2025 年 2 月 1 日拍摄的夜景，色温与亮度按画面估算。[夜间轿厢实拍](https://www.chinanews.com.cn/tp/hd2011/2025/02-02/1139061.shtml)

页面底部的「长江索道」可跟随轿厢，视角菜单也能切换到全线、两端站房或新华路候车区。`?shot=cableway&time=night&t=30` 拍到江心交会，`?shot=cableBoarding&time=night&t=435` 拍到北站开门。[江心会车夜景](renders/长江索道_江心会车_夜景.png) · [索道昼夜与站台](renders/长江索道_车厢与站台.jpg) · [会车与靠站短片](renders/长江索道_会车与靠站.mp4)

第三代轿厢的大窗、窗内扶杆和手环参考公开照片。车身分别取朱红米白和蓝灰浅色两种照片涂装，车窗倒映模型跨中所见的两岸景色。模型保留四根承载索、四根牵引索和两根避雷索。站台按原有地图站房对齐，舱体尺寸、索垂、灯光、乘客、单程 252 秒和停站 18 秒均为演示设定。[运营方资料](https://www.cqsuodao.com/) · [重庆市政府实景照片](https://www.cq.gov.cn/zjcq/cycq/jplyxl/dsy/dsjp/202608/t20260826_15982338.html) · [第三代轿厢](https://www.cq.gov.cn/ywdt/bmts/201912/t20191223_8655441.html) · [索绳配置](https://cq.cri.cn/2018-10-24/42135924-7957-2c42-c1bd-c84a3f451604.html)

## 四岸道路与桥隧

机动车道有 2,279 条 OpenStreetMap 路段，合计约 530 公里，双幅道路按各自中心线计长。其中约 33.2 公里为地下路段。路网覆盖整块 6.8 × 6.7 公里的地形，196 处道路延伸到模型边缘。[两江四岸道路总图](renders/两江四岸道路总图.png)

3,035 个涉及机动车道的共享地图节点统一使用同一位置与标高。五座公路桥按模型桥面接入两岸，朝天门大桥上下层分别接入各自的引道。合成时检查 952 处有分层标记的交叉位置，上下层路面的模型高差至少 4.9 米。路面纵坡、结构高度和净空由地形及模型推演。地图中的车库、小区入口、施工边界和尽端保留在原位，路面以门槛、缘石或回车区收口。

路口留出转弯开口，坡路设排水沟和雨水箅，高架外侧有护栏，127 处地上与地下的衔接设有洞口。页面底部的「四岸道路与桥隧」提供六个机位。[千厮门江北桥头](renders/千厮门江北桥头_日景.png) · [朝天门滨江路口](renders/朝天门滨江路口_日景.png) · [北滨二路地下通道](renders/北滨二路地下通道_夜景.png)

## 岸线、游轮与水面照明

渝中、江北、南岸的主岸线共约 26.5 公里，另有约 3.8 公里江心洲岸线。自然岸段在水陆交界处轻微顺圆，横向调整限于 3 米，贴水岩层和岸草随岸线移动。广场码头、桥头、沿岸道路和独立岛体沿用各自的定位。[两江岸线调整前后](renders/两江岸线_同机位对比.jpg)

近水地形按已有高程细分，在消落带布置层状砂岩、湿石、草丛与低灌木，步道和骑行道沿地图线位设置压顶、护栏、临水灯和 17 处带座椅的加宽点。岸边植被、石层与家具按地形和道路净空推演。[嘉陵江滩日景](renders/嘉陵江滩步道_日景.png)

朝天门至长滨路一带及弹子石共按地图接回26处临水登船通道和17段相连的梯道。弹子石候船趸船按559平方米地图轮廓落位。主城与李子坝延伸段按场景水位设置干湿石岸、砾石和沿滩草丛，浅水反光随岸坡和灯位变化。可从「岸线与游轮」选弹子石码头、长滨路登船梯道或李子坝石滩。水位、植被和夜间亮度为场景模拟。[弹子石码头轮廓](https://www.openstreetmap.org/way/1314121095) · [码头与江滩实渲](renders/两江岸线_码头与江滩.jpg)

五艘游轮沿闭合航线行驶，另有五艘靠泊船，其中包括观光船、客渡船和港务工作艇。船首沿切线转向，弯道减速，船尾浪沿已经驶过的位置展开。合成时以各船实际模型离转轴最远的顶点确定校验半径，检查完整航线与所有泊位。当前全船队的最小净距为 16.3 米。航线、船位和速度为演示设定。[全体航线图](renders/两江游轮航线图.png) · [交汇处夜景](renders/朝天门游轮航线_夜景.png)

夜间的路灯、步道灯与码头灯按模型中的灯头坐标、高差和岸坡遮挡，把光投向近岸水面。观察位置改变时，迎光的细浪会出现高光。水面照明贴图随场景合成，江心仍可反射远岸建筑与桥梁。灯光强度为场景估算。[南滨路夜景](renders/南滨路水岸灯影_夜景.png) · [同机位前后对比](renders/水岸灯影_同机位对比.jpg)

在「两江沿岸视角」的「岸线与游轮」中，可选南滨路水岸灯影（`bankLamps`）、嘉陵江滩与步道（`jialingShore`）或朝天门游轮航线（`riverCruises`）。用 `?view=riverCruises&time=night` 观察连续航行，用 `?shot=riverCruises&time=night&t=30` 重现同一时刻。

## 重庆大剧院与江滩公园

从页面底部的「两江沿岸视角」进入「嘉陵江 · 大剧院片区」，可以切换四个机位。[完善前后同机位昼夜对照](renders/重庆大剧院_同机位对比.jpg)

| 机位 | 看点 |
|---|---|
| 大剧院与江滩 `grandTheatre` | 从嘉陵江上看玻璃幕墙、江北嘴天际线和江面倒影。[日景](renders/重庆大剧院_日景.png) · [夜景](renders/重庆大剧院_夜景.png) |
| 剧院东广场 `theatrePlaza` | 从石材铺装走向暖光门厅，近看入口踏步、扶手与导览牌。[入口夜景](renders/剧院东广场_夜景.png) |
| 保定门 `baoding` | 近看清代石拱门、错缝条石和穿过墙身的石梯，剧院在城门后上方。[日景](renders/保定门_日景.png) · [夜景](renders/保定门_夜景.png) |
| 剧院江边浮码头 `theatreLanding` | 从水面看浮趸、钢引桥、岸上步道与剧院的高差。[日景](renders/剧院江边浮码头_日景.png) |

广场采用约 3.2 公顷的地图步行区，临江观景平台约 3,340 平方米。沿岸重建了约 710 米的步行骑行共线绿道、约 2 公里的其他园路和六段石梯。保定门门洞按报道的 2.5 米宽、3.85 米高和近 4 米进深建模，墙段采用地图记录的约 59 米。场地标高按地形衔接估算，铺装分缝、树木、座椅、灯位和浮码头上盖按场景比例布置。[剧院建筑师项目说明](https://www.gmp.de/en/projects/472/chongqing-grand-theater) · [剧院广场地图轮廓](https://www.openstreetmap.org/relation/12969832) · [江滩公园建设资料](https://cgj.cq.gov.cn/zwxx_173/bmdt/mtkd/202204/t20220422_10646559.html) · [保定门现场报道](https://www.weather.com.cn/chongqing/qxfwcp/ztzxtqyb/03/3452054.shtml) · [浮码头地图轮廓](https://www.openstreetmap.org/way/881898884)

## 导出预览图

出静态图用 `?shot=<视角>&time=day|night&t=<秒>`，例如：

```bash
google-chrome --headless=new --no-sandbox --hide-scrollbars --window-size=1920,1080 --use-angle=swiftshader --enable-unsafe-swiftshader --virtual-time-budget=20000 --screenshot=renders/夜晚.png "http://localhost:8765/?shot=confluence&time=night&t=30"
```

视角有 `confluence`、`riverApproach`（江上望朝天门）、`jiefangbei`、`hongyadong`、`jiangbeizui`、`nanbin`、`nanbinStreet`（南滨路沿线）、`beibin`（北滨一路）、`chaotianmenPlaza`（朝天门广场）、`chaotianmenQuay`（朝天门码头）、`chaotianmen`（朝天门大桥）、`cableway`、`hall`、`over`。

页面底部的「两江沿岸视角」还可直达江北嘴和南岸的五处建筑。用于同机位出图的参数分别是 `guohua`（国华金融中心）、`teresa`（德肋撒堂）、`changjiang`（长江国际双塔）、`baoen`（觉林寺报恩塔）、`barracks`（法国水师兵营）。[五处地标昼夜对照](renders/两江对岸五处地标_昼夜对照.jpg)

完整分辨率为 1920 × 1080，昼夜总览使用相同的机位和游轮时刻。 [两江交汇 · 白天](renders/白天.png) · [两江交汇 · 夜晚](renders/夜晚.png) · [江上望朝天门 · 夜景](renders/江上望朝天门_夜景.png) · [洪崖洞 · 夜景](renders/洪崖洞_夜景.png) · [南滨路沿线 · 白天](renders/南滨路沿线_白天.png) · [南滨路沿线 · 夜晚](renders/南滨路沿线_夜晚.png) · [北滨一路 · 夜晚](renders/北滨一路_夜晚.png) · [朝天门广场 · 日景](renders/朝天门广场_日景.png) · [朝天门码头 · 夜景](renders/朝天门码头_夜景.png) · [此前街区增密前后夜景对比](renders/两江夜景_同机位对比.jpg)

## 重新生成模型

```bash
uv venv .venv && uv pip install --python .venv/bin/python numpy shapely trimesh manifold3d mapbox_earcut requests scipy pillow
```

```bash
.venv/bin/python -m cityagent.compile buildings/w939578294 --render
```

```bash
.venv/bin/python -m cityagent.compose
```

## 数据来源

- 建筑、道路、江面：© OpenStreetMap 贡献者，按 [ODbL](https://opendatacommons.org/licenses/odbl/) 协议提供（`data/osm_*.json`、`data/road_network.json` 及由此生成的规格和模型）。
- 高程：AWS Open Data 上的 Terrarium 地形瓦片（Mapzen / Tilezen joerd），包含 SRTM 等公开数据源。
- 各建筑的事实来源见各自的 `facts.json`。
- 两岸补录数据取自 Yue Zheng 等（2026）的 *CBMF: the building main function dataset of China*。本项目裁剪、投影、去重并简化了重庆数据包中的轮廓，楼高字段源自 3D-GloBFP。[CBMF 数据与作者](https://doi.org/10.5281/zenodo.18595960) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- 道路图保留 OSM 原始节点编号。数据位于 `data/road_network.json`，常规场景合成可离线运行。更新道路线位时可用相邻 OSM XML 地图切片运行 `python -m cityagent.import_roads tile-*.osm`。
- 重新合成使用仓库中的补录数据。若要重做数据抽取，在建模环境中另装 `pyogrio` 与 `geopandas`，解压上述记录的 `Chongqing.gdb.rar` 后运行 `python -m cityagent.bank_infill /path/to/Chongqing.gdb`。
