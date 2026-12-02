# 赛题三封版材料核对表

本表保留 W4 的 R1–R5 判定口径，状态对应 [2026-12-02 赛题三发布包](https://github.com/xiangyuli494-cmyk/medpal-cog/releases/tag/contest3-2026-12-02)。发布基线为 `713fe36`、本体 v1.2。状态和数字以旁边的复现命令或证据文件为准。

## 0 干净目录复现

在新克隆的目录执行。种子初始化会重建默认数据库。

```bash
git fetch origin tag contest3-2026-12-02
git switch --detach contest3-2026-12-02
python -m pip install -r requirements.txt -r requirements-dev.txt
python mcp-server/seed.py --reset
python tools/ingest_all.py
python mcp-server/ontology_repair.py
python mcp-server/ontology_release.py
python skeleton.py
python -m pytest tests -o addopts="" -q -rs
python -m ruff check .
python tools/acceptance.py --stage final --with-eval --no-seed
```

干净目录已复现 80 条活跃关系，基础冒烟、188 项工程测试和 Ruff 均通过。原规则验收保留 23 PASS、2 FAIL、3 MANUAL，原始记录见「附件/核验记录/acceptance-original.txt」。

## 1 R1–R5 逐项核对

| 项 | W4 判定口径 | v1.2 发布证据与当前状态 | 责任人 |
| --- | --- | --- | --- |
| R1 多模态资产 | ≥61 张卡，三类样本各 ≥20，必填字段齐全 | 72 份文件资产卡、268 个锚点。数据库另有 1 项项目编码映射。原生知识库为 71 份资料、267 段。查资产卡、数据说明及全新目录复现记录。 | T3 |
| R2 本体与对齐 | ≥50 条关系，锚点覆盖 100%，ICD-10 对齐率 ≥90%，版本递增并留 changelog | v0.9、v1.0、v1.1、v1.2 分别为 37、44、40、80 条有效关系，A-07 数量项已达标。查 v1.2 快照、80 条来源审核及 A-08/A-09 原始记录。编码冲突修复见 [#43](https://github.com/xiangyuli494-cmyk/medpal-cog/issues/43)。 | T2 / T1 |
| R3 MCP + Skill | 10 工具、3 Skill，Nexent 内可调用 | 已有本机容器协议验证、平台调试截图及原生 Agent 导入记录。现场可达性以演示环境实测为准。 | T1 / T3 |
| R4 多跳与溯源 | 三跳、记录完整率 ≥0.85、决策链回放和 Skill 导出 | 四条预设路径均达到指定终点。指定三跳含分类边。独立 Agent 复用 Skill 生成新决策链 `TR-20261201-B828`。历史自动验收的 B-05 和 B-08 仍未达标，相关原始报告保留。 | T1 / T2 |
| R5 Nexent 可运行 | 连续运行并记录科室、检查与证据链 | 本机 Nexent 4 道预设题均完成独立原生核验。另有 40 次自然问题平台运行，正式 Agent 执行的 8 次均有决策链。待核留出题和导出引用见 [#44](https://github.com/xiangyuli494-cmyk/medpal-cog/issues/44)。 | T1 / T3 |

历史主分支工程提交 `8acc221` 为 70 份文件资产卡、264 个锚点、v1.1 的 40 条有效关系。复跑回传应注明提交号、标签或补丁状态。

## 2 材料核对

| 材料 | 当前状态 | 责任人 |
| --- | --- | --- |
| 两份 Word | 开发设计采用赛题三官方模板，智能体配置说明附原生界面和示例。可在发布包根目录核对。 | T1 |
| Nexent、数据与 MCP | 发布包含 Agent JSON 与原生导出、三份 Skill、知识数据、源码和复现说明。 | T1 / T2 |
| 答辩 PPT 与 PDF | 已纳入发布包。16 页，含 14 页主讲和 2 页备查。 | T1 |
| 模拟业务验证 | 报告、冻结题本、40 次运行、逐题核对与本体候选实验均已随包发布。延迟为平台响应时间。 | T1 / T3 |
| 演示视频 | 暂缓。队内初版作为备份，见 [视频分镜](w4-video-storyboard.md)。 | T3 |
| 发布与复现 | [发布标签](https://github.com/xiangyuli494-cmyk/medpal-cog/releases/tag/contest3-2026-12-02) 对应固定源码提交，下载资产提供 SHA-256。源码集成状态见 [#45](https://github.com/xiangyuli494-cmyk/medpal-cog/pull/45)。 | T1 |

## 3 交付复核

- [ ] 逐条核对展示数字的提交号、日期、分母与原始记录。
- [ ] 在目标环境复跑：核对 MCP 接入、原文锚点、决策链和引用导出。
- [ ] 为留出题和本体修复保留失败案例，沿用原验收阈值。
- [ ] 复核下载文件完整性，排查凭据、私有会话及个人数据。
- [ ] 更新发布包时重新核对官方文件名、版本和材料 SHA-256。

现场讲解顺序见 [评审动线](judge-guide.md)。
