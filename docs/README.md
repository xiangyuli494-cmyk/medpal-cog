# 文档地图

按「我要干什么」找，不按目录结构找。

| 我要… | 看 |
| --- | --- |
| 弄懂这题到底要做什么 | [赛题3-方案-v1.2.md](赛题3-方案-v1.2.md)（747 行，**历史快照**：只读技术判断；排期与阈值以冲刺计划为准） |
| 开工第一天照着做 | [开工检查单.md](开工检查单.md)（克隆→跑绿→认领任务→提 PR，30 分钟） |
| T1（队长）自己每周干什么、做成什么样算过 | [T1-任务与验收.md](T1-任务与验收.md)（12 项任务 + 验收标准 + 证据位） |
| 环境怎么搭、起不来怎么查 | [env.md](env.md)（v2.7.0 实测：冷启 61 秒 / 13 容器 / 端口表） |
| 调工具 / 加工具 | [mcp-contract.md](mcp-contract.md) |
| 改本体 / 加三元组 | [ontology-schema.md](ontology-schema.md) |
| 看两版本体差了什么（v0.9 → v1.0） | `python tools/onto_diff.py --from v0.9 --to v1.0`（不传路径，按版本号） |
| 改决策链结构 | [trace-schema.md](trace-schema.md) |
| 知道这周干什么、几号交 | [冲刺计划-1130.md](冲刺计划-1130.md)（总排期 + 闸门 + 风险） |
| 一项算不算做完 | [冲刺计划-1130.md §10](冲刺计划-1130.md)；最终验收先按根 README 建库及修复，再运行 `python tools/acceptance.py --stage final --with-eval --no-seed`，当前仍有 3 项 FAIL |
| 开分支、请人 approve、合并卡住了 | [git-flow.md](git-flow.md)（保护规则 + 谁审谁 + 常见卡点） |
| 知道自己那几项怎么算过 | [任务卡-三人版.md](任务卡-三人版.md) |
| 提交前自查 | [rules.md](rules.md) |
| 评审怎么讲 | [judge-guide.md](judge-guide.md) |
| 看 70 张资产卡的台账 | [../web/ledger.html](../web/ledger.html)（双击可开，生成与校验 `python tools/gen_ledger.py --check`；本次一致性检查通过） |
| 交接给下一个人 | [handoff/TEMPLATE.md](handoff/TEMPLATE.md)；已填样例：[handoff/W1-T2-本体差分与两跳抽检.md](handoff/W1-T2-本体差分与两跳抽检.md) |
| 看这周到底交了啥、数字对不对得上 | [handoff/W1-周报-2026-11-08.md](handoff/W1-周报-2026-11-08.md)（数字看板 + R1–R5 对照 + 返工教训） |
| 这个仓怎么来的 | [adr/ADR-001-仓库拆分与历史迁移.md](adr/ADR-001-仓库拆分与历史迁移.md)、[migration.md](migration.md)（含第二批：旧仓未合并分支怎么搬的） |
| 为什么这么排、为什么不回旧仓 | [adr/ADR-002-对齐旧仓与分支保护.md](adr/ADR-002-对齐旧仓与分支保护.md) |
| 主智能体怎么接进 Nexent | [../agent/README.md](../agent/README.md)（提示词、工具白名单、3 份会话样例、故障表） |
| 本周审核、联调进度与阻塞 | [handoff/W3-周报-2026-11-22.md](handoff/W3-周报-2026-11-22.md)（11/16 起持续更新）与 [T1 执行单](handoff/W3-T1-PR审核与联调.md) |
| 30 条评测集、六项真值与证据召回缺口分解 | [handoff/W3-T3-评测30条.md](handoff/W3-T3-评测30条.md)（题库口径：3 个去重锚点缺失、4 个卡有未入图；三方案估算） |
| 容器化资产与云端待回传证据 | [handoff/W3-T3-容器运行.md](handoff/W3-T3-容器运行.md)（探活/守卫/持久化探针；M-1/M-2/M-3 待 T1 云端实跑回传） |
| 每周闸门收在哪、结论是什么 | [handoff/W2-周报-2026-11-15.md](handoff/W2-周报-2026-11-15.md)（W2；W1 见 `W1-周报-2026-11-08.md`） |
| 最新集成数字、升级步骤及业务验收缺口 | [handoff/W4-T1-集成复审-2026-12-01.md](handoff/W4-T1-集成复审-2026-12-01.md)（169 passed；22 PASS / 3 FAIL / 3 MANUAL） |
| 封版前逐项核对 R1–R5 与材料清单 | [release-checklist-v1.0.md](release-checklist-v1.0.md)（W4 T3-2） |
| 演示视频怎么录、分镜与开拍预检 | [w4-video-storyboard.md](w4-video-storyboard.md)（W4 T3-1） |
| 封版前文档定稿要扫哪些过期数字 | [w4-doc-finalization-notes.md](w4-doc-finalization-notes.md)（W4 T3-2） |

## 目录约定

- 方案、契约、schema、规则：直接放 `docs/` 根，文件名即主题。
- 决策记录：`docs/adr/`，一个决策一个文件，编号递增，**只增不改**（改了写新 ADR 并标注取代关系）。
- 交接单：`docs/handoff/`，命名 `W{周}-T{编号}-{模块}.md`。
- 周报：`docs/handoff/`，命名 `W{周}-周报-YYYY-MM-DD.md`（周日闸门判定后写，§5 四行格式开头）。
- 一次性分析、草稿：不进仓，放 `tmp/`（已 gitignore）。
- 排期与任务卡：`docs/冲刺计划-1130.md`（权威）、`docs/任务卡-三人版.md`；旧六人任务卡保留但标停用。

## 写文档的三条硬规矩

1. **数字必须能被命令复现**。写「37 三元组」，旁边就得有 `python mcp-server/seed.py --reset && python tools/ingest_all.py`。
2. **不写没跑通的东西**。计划中的能力写在「待办」，不要混进「已完成」。
3. **改了实现当天改文档**。文档过期比没文档更贵。
