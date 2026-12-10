# v1.2 基线确定性重建核验（2026-12-08）

> 目的：固定「从零目录重建 v1.2 基线」的完整链路与预期数字，防止漏步导致误判快照退化。
> 环境：Windows 64 位，Python 3.10.8，PyMuPDF 1.28.2；代码基线 `e4f9c03`（干净 worktree）。

## 重建链路（四步，缺一不可）

1. `python mcp-server/seed.py --reset`
2. `python tools/ingest_all.py`
3. `python mcp-server/ontology_repair.py`（默认产出 v1.1）
4. `python mcp-server/ontology_release.py`（发布 v1.2）

## 结果

| 指标 | 实测 |
|---|---|
| 资产卡 | 72 张 |
| 本体关系 | v1.1 = 40 → v1.2 = 80 |
| `ontology_v1.2.jsonl` | 与提交版无差异，manifest_hash `3197833bf9b0b0ca` |
| 知识库段落 | 267（`kb_search` 报 `indexed_passages`，来自离线 FTS5 后端；Nexent 原生索引进验证另见发布提交记录，两者不同后端，不互证） |
| 资产卡内容 | 与提交版逐字一致，差异仅 CRLF 与文件末尾换行 |

## 关键坑：只跑到第 3 步只会得到 v1.1（40 条）

第 3 步 `ontology_repair.py` 默认产出的是 **v1.1（40 条三元组）**，不产出 v1.2；v1.2 由第 4 步 `ontology_release.py` 生成（80 条）。所以四步里少跑第 4 步，手上只有 v1.1 的 40 条，看上去就像"基线退化成 40 条"：

- 补入 2 张公开来源资产卡（`AST-PUBLIC-CMA-2012-ULCER`、`AST-PUBLIC-WHO-ICD10-2019`）
- 追加 40 条来源关系

即 **80 = 40（repair）+ 40（release）**。只跑 repair 就比对快照，会把正常基线误判为「退化成 40 条」。

另有连带现象：`tools/ingest_all.py` 不会重建两张公开卡（它们没有样本文件），release 阶段才落盘；因此中途 `git status` 会看到这两张卡被删除，属正常中间态。

## 锚点回读抽检

重建后经 MCP 工具回读，以下锚点均能返回正确原文：

| 资产 | 锚点 | 内容摘要 |
|---|---|---|
| AST-2026-0f9f8b | s2.p1.c1 / s3.p1.c1 | 肾结石科室；三项检查 |
| AST-2026-5c2a0d | s2.p1.c1 | 消化性溃疡 K27，消化内科 |
| AST-PUBLIC-WHO-ICD10-2019 | hierarchy | K25/K26/K27 层级定义 |
| AST-2026-000137 | s3.p1.c2 / s4.p1.c2 | 胃镜；NSAIDs 禁用 |
| AST-PUBLIC-CMA-2012-ULCER | required-exams | 必需检查清单 |
| AST-2026-510cda | p1.pre | 入院记录主诉 |
| AST-2026-833a2d | s2.p1.c1 | 高血压，心血管内科 |
| AST-2026-118938 | s2.p1.c1 / s3.p1.c1 | 肺炎科室；三项检查 |
| AST-2026-1ebfd0 | s2.p1.c1 / s3.p1.c1 | 高血压科室；三项检查 |

## 检索层的一个已知缺口

全文检索对「不存在的实体」会返回字面相近的无关路径，图查询则能正确报缺口：

| 通道 | 输入 | 结果 |
|---|---|---|
| `kb_search` | 胆囊炎 胆囊结石 该挂哪个科 | 返回肾结石路径标题段，rank -3.14 |
| `kg_query` | seed=胆囊炎 / 胆囊结石 | `ok=false`，`unresolved`，`reason=no_path` |

因此缺口识别应由本体层与工具契约承担，不能依赖字面检索；该缺口当前未修复。

## 端口说明

MCP 服务默认端口可被本机其他进程占用，实际部署应以 `MCP_PORT` 环境变量指定，不要硬编码。

## 与测试证据的关系

重建后跑全量测试得 193 collected → 192 passed / 1 skipped / 0 failed；无数据库时同套用例为 189 passed / 4 skipped。差异全部来自 `tests/test_trace_schema.py` 的前置数据条件，详见 `W5-T3-test-20261208.json`。
