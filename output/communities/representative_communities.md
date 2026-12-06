# 两个代表社区

选取规则：规模最大的社区，以及主播数不少于 20 的社区中跨圈占比最高的社区。
社区编号来自 `communities.csv`。

## 社区 0 · 规模最大

- 主播数：319
- 观众数：中位数 200，范围 87–11,011（`nodes.csv`）
- G1 内部密度：0.122
- 圈内切换 17,621 次，跨圈流出 15,967 次，跨圈流入 15,845 次（G2）
- 跨圈占比：按事件计 64.4%；按端点计 47.4%（与逐主播口径一致）
- 跨圈流出前三：社区 2（4,200 次）、社区 3（3,861 次）、社区 9（1,870 次）
- 跨圈流入前三：社区 2（4,240 次）、社区 3（3,824 次）、社区 9（1,780 次）
- 主要连接社区：社区 2（流入流出合计 8,440 次）
- 观众数前五：shroud（11,011）、summit1g（5,243）、drdisrespect（3,888）、lirik（3,076）、cohhcarnage（1,946）
- 圈内加权度前五：koil（17.82）、moonmoon_ow（17.41）、anthonyz（16.18）、lord_kebun（16.15）、summit1g（15.58）
- 划分稳定性：在其余 49 次 Leiden 中有 73% 能较好重现（Jaccard ≥ 0.75），在 50 次 Louvain 中为 76%

频道资料：

| 频道 | 社区内观众数排名 | 可核实的资料 | 来源 |
|---|---:|---|---|
| shroud | 1 | 前职业 CS:GO 与 Valorant 选手，主播 | [维基百科](https://en.wikipedia.org/wiki/Shroud_%28gamer%29)（2026-12-01 核对） |
| summit1g | 2 | 前职业 CS:GO 选手，直播多种游戏 | [维基百科](https://en.wikipedia.org/wiki/Summit1g)（2026-12-01 核对） |
| drdisrespect | 3 | 以大逃杀类游戏直播知名 | [维基百科](https://en.wikipedia.org/wiki/Dr_Disrespect)（2026-12-01 核对） |
| lirik | 4 | 多游戏综合主播 | [维基百科](https://en.wikipedia.org/wiki/Lirik_%28gamer%29)（2026-12-01 核对） |

## 社区 10 · 跨圈占比最高

- 主播数：82
- 观众数：中位数 187.5，范围 80–2,838（`nodes.csv`）
- G1 内部密度：0.340
- 圈内切换 3,016 次，跨圈流出 5,214 次，跨圈流入 5,528 次（G2）
- 跨圈占比：按事件计 78.1%；按端点计 64.0%（与逐主播口径一致）
- 跨圈流出前三：社区 0（1,161 次）、社区 2（945 次）、社区 9（865 次）
- 跨圈流入前三：社区 0（1,283 次）、社区 2（1,089 次）、社区 9（805 次）
- 主要连接社区：社区 0（流入流出合计 2,444 次）
- 观众数前五：playhearthstone（2,838）、thijs（1,832）、nl_kripp（1,761）、disguisedtoast（1,403）、dogdog（1,283）
- 圈内加权度前五：dogdog（9.84）、playhearthstone（8.78）、thijs（8.44）、bmkibler（7.71）、asmodaitv（7.63）
- 划分稳定性：在其余 49 次 Leiden 中有 84% 能较好重现（Jaccard ≥ 0.75），在 50 次 Louvain 中为 72%

频道资料：

| 频道 | 社区内观众数排名 | 可核实的资料 | 来源 |
|---|---:|---|---|
| nl_kripp | 3 | 2014 年 Blizzard Stream Awards“最受喜爱的炉石传说直播” | [维基百科](https://en.wikipedia.org/wiki/Kripparrian)（2026-12-01 核对） |
| disguisedtoast | 4 | 以炉石传说视频起步 | [维基百科](https://en.wikipedia.org/wiki/Disguised_Toast)（2026-12-01 核对） |
| bmkibler | 9 | 长期直播炉石传说，2015、2016 年 ChallengeStone 冠军 | [维基百科](https://en.wikipedia.org/wiki/Brian_Kibler)（2026-12-01 核对） |
| thijs | 2 | 炉石传说选手 ThijsNL | [维基百科](https://en.wikipedia.org/wiki/Stanislav_Cifka)（2026-12-01 核对） |

## 解释范围

频道资料只说明所列频道，不外推到整个社区。资料描述频道主的公开经历，不等于数据采集期间直播的内容。
