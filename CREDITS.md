# 第三方资源与授权

## 本轮实际使用：Quaternius Universal Animation Library 2

- 作者／发布方：Quaternius。
- 官方页面：https://quaternius.itch.io/universal-animation-library-2
- 官方资源页：https://quaternius.com/packs/universalanimationlibrary2.html
- 本地源包：`SourceAssets/Animations/Quaternius/UAL2/Universal_Animation_Library_2_Standard.zip`
- SHA-256：`4008ea208a604773a2b2177d965f0f5d3195498b5bf838c3f5785d68e95f2a68`
- 授权：压缩包内 `License.txt` 标明 **CC0 1.0 Universal**。授权原文随源包保留。
- 使用方式：导入官方 `Unity/UAL2_Standard.fbx`，通过 UE IK Retarget 重定向到现有角色；未自行绘制或改编动作。

实际重定向片段：

- `Sword_Regular_A`、`Sword_Regular_B`、`Sword_Regular_C`
- `Sword_Regular_Combo`
- `Sword_Heavy_Combo`
- `Sword_Dash`
- `Sword_Block`
- `A_TPose`（重定向参考）

当前轻攻击使用 `Sword_Regular_A`、`Sword_Regular_B`、`Sword_Regular_C` 单击续段，重击和突进分别使用 `Sword_Heavy_Combo`、`Sword_Dash`。这些是通用剑击样片，不是专业日本刀道、居合或武士动捕。冲刺斩采用非 `_RM` 版本，不额外驱动胶囊体突进。

## 已下载核验、本轮未使用：Universal Animation Library 1

- 官方页面：https://quaternius.itch.io/universal-animation-library
- 本地源包：`SourceAssets/Animations/Quaternius/UAL1/Universal_Animation_Library_Standard.zip`
- SHA-256：`cc73fc4e495b82958207316596317a3f40b9fa38065bde1027937452da537724`
- 授权：压缩包内 `License.txt` 标明 **CC0 1.0 Universal**。
- 已核验包内存在 `Sword_Idle`、`Sword_Attack`，但当前游戏预览未引用 UAL1 资产。

## 角色、佩刀和场景

沿用本仓库现有 Onislayer Demo 资源。手持佩刀 `SM_HeroKatana_Drawn` 仅提取现有角色中已绑定到 `weapon_sword` 的几何，不改变刀身比例或材质；攻击预览结束后恢复原来的鞘内佩刀显示。
