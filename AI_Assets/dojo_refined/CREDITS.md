# 道场翻新素材来源

## 采用资源

以下纹理来自 Poly Haven，许可证均为 CC0 1.0 Universal（可商用、可修改，无需署名）。下载日期：2026-12-30；原始文件保存在 `SourceAssets/DojoRefined/`。

| 素材 | 用途 | 来源 |
|---|---|---|
| japanese_stone_wall | 石墙、台阶与石构件表面 | https://polyhaven.com/a/japanese_stone_wall |
| concrete_floor_02 | 风化铺地石砖表面 | https://polyhaven.com/a/concrete_floor_02 |
| grey_roof_01 | 门楼灰瓦表面 | https://polyhaven.com/a/grey_roof_01 |
| old_wooden_floor_01 | 门扇、木构与红漆木底色（经染色） | https://polyhaven.com/a/old_wooden_floor_01 |
| bark_brown_02 | 松树树干 | https://polyhaven.com/a/bark_brown_02 |

许可证说明：https://polyhaven.com/license

## 自制几何

道场布局、分块铺地、台阶、鸟居、门楼、灯笼、竹篱、训练木桩、松树、远景地形与岩石由本项目的 Blender 脚本生成；参考图为用户提供的 `Reference/Dojo/dojo_refine_concept.png`。旧 `dojo_tutorial` 草图保持原样。

## 场外京都城区新增资源

以下 1K PBR 纹理同样来自 Poly Haven，许可证均为 CC0 1.0 Universal。原始文件保存在 `SourceAssets/KyotoBackdrop/`；游戏只导入颜色、法线和粗糙度，不导入位移贴图。

| 素材 | 用途 | 来源 |
|---|---|---|
| weathered_planks | 町屋深色木板、木格栅与窗框 | https://polyhaven.com/a/weathered_planks |
| painted_plaster_wall | 町屋二层米白灰泥墙面（经暖色调整） | https://polyhaven.com/a/painted_plaster_wall |
| clay_plaster | 町屋底层土墙与院墙 | https://polyhaven.com/a/clay_plaster |
| cobblestone_floor_01 | 场外街道与巷道铺地 | https://polyhaven.com/a/cobblestone_floor_01 |
| forest_ground_04 | 不可到达的远山地表 | https://polyhaven.com/a/forest_ground_04 |

灰瓦复用前述 `grey_roof_01`。町屋低面数几何、屋顶、出格子、虫笼窗、暖帘与虚构招牌均由本项目脚本生成，不复制照片中的现代标识。

## 建筑参考资料

- Wikipedia「Machiya」条目及条头町屋照片，仅作造型参考，不作为游戏贴图导入：https://en.wikipedia.org/wiki/Machiya
- Traditional Kyoto「Architectural Features」，用于核对虫笼窗、出格子与暖帘的形式：https://traditionalkyoto.com/architecture/architectural-features/
- 候选预览与来源记录保存在 `Reference/Kyoto/`；ambientCG 的 Plaster007 仅参与候选对比，未用于游戏。

## v08 精修补充

本轮没有新增外部资源。`SourceAssets/DojoRefinement/` 中的污渍、苔痕、训练磨痕、松针卡片、草席和可平铺脏污纹理均由本项目 Python 脚本生成；屋瓦端帽、铁箍、榫钉、武器架、落叶等几何由本项目 Blender 脚本生成。原始扫描纹理仍为上表中的 Poly Haven CC0 素材，生成纹理只作为颜色、遮罩和局部细节叠加。
