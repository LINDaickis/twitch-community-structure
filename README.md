# Twitch Communities: Finding Structure in Unlabeled Viewer Behaviour

**[Interactive dashboard](https://twitch-community-structure.app.workbuddy.host/?sharecode=NZWHMAQ6ZJ)** — opens in English by default; the full analysis is in this repository.

[中文版见下方](#中文版)

From 3,051,733 chat-room observations in the public LiveRec Twitch 100K dataset, this project rebuilds how viewers move between channels and asks a question with no labels in the data:

> Which communities form naturally on the platform, and which channels hold those communities together?

Everything is read from who watched what, and when. The dataset contains no follower counts, category labels, pricing or conversion data — the structure below is recovered from viewing behaviour alone. This is an **unsupervised structure-discovery project**, not a business-decision system.

## Headline findings

1. **Two networks, two jobs.** A co-audience network (channels sharing at least five viewers, significance-tested) describes community structure: 69,545 edges, with 2,108 of 2,111 channels in one component. A transition network (where viewers go next) describes movement: 99,848 directed edges and 232,107 transition events.

2. **27 stable communities.** Leiden and Louvain were each run across 50 seeds. Mean within-method ARI is 0.8405 and 0.8512 — regrouping is reproducible across seeds. The chosen partition (Leiden, seed 1156) has modularity 0.8211; the largest community holds 319 channels.

3. **Core and bridge are different channels.** Within each community, "core" is ranked by internal weighted degree and "bridge" by cross-community transitions. Across 24 multi-community cases, only three have the same channel at the top of both lists. In community 0, koil is the core (17.82 internal strength) while shroud is the bridge (5,594 cross-community switches involving 3,688 viewers).

4. **Removing hubs breaks links before it breaks connectivity.** After removing 20% of nodes, degree-based, betweenness-based and random removal keep 79.2%, 78.0% and 79.9% of original nodes in the largest component — but only 36.7%, 44.2% and 64.1% of original edges. Targeted removal removes direct connections; most remaining channels still stay connected.

The common thread: the network is not uniform. It has stable internal groups, and within those groups the locally prominent channel is usually not the one connecting outward. Both facts are recovered without any labels, and both survive stability checks.

## Possible decision directions (not implemented)

The structure above can support several business questions, but each needs external data this dataset does not contain. These directions are **not delivered outputs**; the one exploratory experiment kept in the repository is listed first.

| Direction | What the structure supports | What is missing |
|---|---|---|
| Slot allocation | A 20-slot greedy de-duplication list reaches 27,518 of 46,748 held-out viewers versus 23,638 by popularity (+3,880, +8.30 points), and spans 13 communities instead of 6 | Real impressions, conversion, and channel cost. "20 slots" is a fixed count, not a budget |
| Creator tiering | Core and bridge are separable roles in 21 of 24 communities | Quotation, partnership willingness, and conversion by creator |
| New-viewer guidance | Community membership gives candidate entry and destination groups | Directional evidence — entry and exit distributions are nearly symmetric, so no "gateway community" is supported |
| Hub dependency | Node-removal experiment identifies channels whose loss breaks the most direct links | Actual churn probability and business impact of a channel stopping |

The slot-allocation experiment lives in `output/reach/` and `src/reach_analysis.py`. It is kept as an exploration and is **not** part of the headline findings: without pricing or exposure data it answers "who overlaps least", not "what should the platform do".

Two other questions were tested and set aside. Viewer activity-change prediction and cross-community migration both show only weak or mechanical signal in this dataset — behaviour here is dominated by repeat consumption, consistent with the source paper's finding that roughly 65% of later interactions already appeared earlier.

## Scope and boundaries

- Results apply to this sampled period and this candidate channel set only.
- Viewer records are chat-room observations; G2 direction is inferred from state rules, not observed identity.
- "No appearance" in a window is not equivalent to leaving the platform — the source paper reports daily and weekly cycles in repeat viewing.
- The structure is descriptive. No causal claim is made about making a channel more prominent changing audience behaviour.

## Repository layout

```
data/                       100k_a.csv (not committed; download from LiveRec)
src/                        analysis scripts + pipeline.py
output/network/             networks, viewer split, node and edge tables
output/communities/         community maps, stability tables, profiles
output/key_players/         core/bridge rankings, cases, node-removal results
output/reach/               exploratory slot-allocation outputs
REPORT.md                   original full report (in Chinese)
```

Cross-stage keys are `sid` (channel id) and `viewer_id`.

## Reproduce

Python 3.13, dependencies pinned in `requirements.txt`:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe src/pipeline.py
```

To rerun only the reach exploration using existing outputs: `python src/reach_analysis.py`. To rerun from a stage: `python src/pipeline.py --from-stage communities`. Scripts resolve data relative to the project root, so the folder can be moved.

Source data: [LiveRec Twitch 100K](https://github.com/JRappaz/liverec#datasets), the benchmark subset of the RecSys 2021 dataset (100k users, 3M interactions, 162.6k streamers, 43 days at 10-minute intervals). The local copy's SHA-256 is in `output/network/metadata.json`.

## Method appendix

- **G1**: undirected edge when two channels share at least 5 viewers and a one-sided hypergeometric test passes Bonferroni-corrected p<0.01. Edge weight = shared viewers / sqrt(|A|·|B|).
- **G2**: per-round channel state rebuilt from half-open intervals; direct or short-gap transitions between unambiguous single-channel states, plus short dual-channel overlaps of at most 3 rounds. Candidate endpoints filtered after state determination.
- **Communities**: Leiden and Louvain, cosine weights, resolution 1, 50 seeds each. Formal partition = Leiden run with highest mean ARI against other runs.
- **Core / bridge**: core = sum of internal cosine edge weights; bridge = cross-community switch count in G2, with share and distinct-viewer counts.
- **Stability**: ARI jackknife and subset means; node removal by degree, betweenness and random, tracking largest-component node and edge retention.

---

<a id="中文版"></a>

# Twitch 社区结构：从无标签的观众行为里找结构

**[交互式看板](https://twitch-community-structure.app.workbuddy.host/?sharecode=NZWHMAQ6ZJ&lang=zh)** — 完整分析见本仓库。

基于公开数据集 LiveRec Twitch 100K 的 3,051,733 条聊天室观测记录，重建观众在频道之间的流动，回答一个数据里没有标签的问题：

> 平台上自然形成了哪些圈子，哪些频道把这些圈子连接起来？

全部结论只来自"谁在什么时间看了哪个频道"。数据里没有粉丝数、内容分类、报价、转化率——下面所有结构都是从观看行为里反推出来的。这是一个**无监督的结构发现项目**，不是业务决策系统。

## 核心结论

1. **两张网络，各管一件事。** 共同观众网（两个频道共享至少 5 名观众，并通过显著性检验）描述社区结构：69,545 条边，2,111 个频道中 2,108 个在同一连通分量。转向网（观众下一步去哪）描述流动：99,848 条有向边、232,107 次转向事件。

2. **27 个稳定社区。** Leiden 和 Louvain 各跑 50 个种子，方法内平均 ARI 分别是 0.8405 和 0.8512——换种子后分组可复现。正式划分（Leiden，种子 1156）模块度 0.8211，最大社区 319 个频道。

3. **圈内核心和跨圈桥梁不是同一批频道。** 每个社区里，"核心"按圈内加权边权之和排名，"桥梁"按 G2 跨圈转向次数排名。24 个多人社区里只有 3 个的两个榜首是同一个频道。社区 0 里 koil 是核心（圈内强度 17.82），shroud 是桥梁（5,594 次跨圈转向，涉及 3,688 名观众）。

4. **移除枢纽先破坏连接，再破坏连通。** 移除 20% 节点后，按度、按介数、随机删除分别让最大连通分量保留原图节点的 79.2%、78.0%、79.9%——但原图边只保留 36.7%、44.2%、64.1%。定向移除打掉的是直接连接，大部分剩余频道仍然互通。

四条结论的共同点：网络不是均匀的一团。它内部有稳定的分组，分组里最显眼的频道通常不是对外连接的那个。这两件事都没有任何标签输入，且都通过了稳定性检验。

## 可能的决策方向（未实现）

上面的结构可以支撑几个业务问题，但每个都需要这份数据没有的外部信息。以下方向**不是已交付的结论**；仓库里保留的唯一探索性实验列在第一条。

| 方向 | 结构能支撑什么 | 缺什么 |
|---|---|---|
| 推荐位分配 | 固定 20 个名额，贪心去重覆盖 46,748 名留出观众中的 27,518 人，人数排名只覆盖 23,638 人（多 3,880 人、8.30 个百分点），名单分布 13 个社区而非 6 个 | 真实曝光、转化、频道成本。"20 个名额"是固定数量，不是预算 |
| 达人分层 | 24 个社区里有 21 个能把核心和桥梁分成两类角色 | 报价、合作意愿、分达人转化率 |
| 新观众引导 | 社区归属给出候选的入口圈和终点圈 | 方向性证据——入口和终点分布几乎对称，没有"入门圈"的结论 |
| 关键频道依赖 | 删点实验能定位"掉了之后断开最多直接连接"的频道 | 实际停播概率、停播的业务影响 |

推荐位实验的代码和输出在 `output/reach/` 与 `src/reach_analysis.py`。它作为探索被保留，**不进核心结论**：没有报价和曝光数据，它回答的是"谁和谁重叠最少"，不是"平台该怎么做"。

另两个问题试过并放下：活跃度变化预测和跨社区迁移路径。在这份数据里二者只有弱信号或机械相关——行为以重复消费为主，和源论文"约 65% 的后期交互在训练期已出现"的发现一致。

## 范围和边界

- 结果只适用于当前采样时期和候选频道集合。
- 观众记录来自聊天室观测；G2 的方向由状态规则推断，不是观察到的身份迁移。
- 某窗口内"没出现"不等于"离开平台"——源论文报告了重复观看的日周期和周周期。
- 结构是描述性的。不声称"让某个频道更显眼"会改变观众行为。

## 目录结构

```
data/                       100k_a.csv（不提交；从 LiveRec 下载）
src/                        分析脚本 + pipeline.py
output/network/             两张网络、观众分组、节点与边表
output/communities/         社区划分、稳定性表、社区画像
output/key_players/         核心/桥梁排名、案例、删点结果
output/reach/               探索性的推荐位分配输出
REPORT.md                   原始完整报告（中文）
```

跨阶段用 `sid`（频道编号）和 `viewer_id` 对齐。

## 复现

Python 3.13，依赖锁在 `requirements.txt`：

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe src/pipeline.py
```

只用已有输出重跑推荐位探索：`python src/reach_analysis.py`。从某阶段重跑：`python src/pipeline.py --from-stage communities`。脚本按项目根目录定位数据，整个文件夹可以移动。

数据来源：[LiveRec Twitch 100K](https://github.com/JRappaz/liverec#datasets)，RecSys 2021 数据集的 benchmark 子集（10 万用户、300 万交互、162.6k 主播、43 天、每 10 分钟采样一次）。本地副本的 SHA-256 在 `output/network/metadata.json`。

## 方法附录

- **G1**：两个频道共享至少 5 名观众，且单侧超几何检验通过 Bonferroni 校正后 p<0.01，则连无向边。边权 = 共享人数 / sqrt(|A|·|B|)。
- **G2**：按半开区间重建每轮频道状态；明确单频道起终点之间的直接或短空档转向，加上最多 3 轮的短双频道重叠。先判定全频道状态，再筛候选端点。
- **社区**：Leiden 与 Louvain，余弦权重，分辨率 1，各 50 个种子。正式划分取与其他运行平均 ARI 最高的 Leiden 结果。
- **核心 / 桥梁**：核心 = 圈内余弦边权之和；桥梁 = G2 跨圈转向次数，附跨圈占比与不同观众数。
- **稳定性**：ARI 的 jackknife 与子集均值；按度、介数和随机删点，跟踪最大连通分量的节点与边保留率。
