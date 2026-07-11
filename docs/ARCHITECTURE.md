# Systematic Learning for AI — 架构设计

> 一个基于 RAG 的**苏格拉底式交互学习系统**，用于系统学习 AI 专业课程与最新资料
> （AIE 大会视频、论文等）。所有语料都是**深度拆解后的结构化 markdown**，而非原文/原视频。

---

## 1. 设计目标

| # | 目标 | 说明 |
|---|------|------|
| G1 | **RAG 驱动** | 回答与出题都基于 `deep-learning-data` 中已拆解的语料检索，不凭空生成、不幻觉 |
| G2 | **苏格拉底式教学** | 借鉴 deeplearning.ai 的 agent 思路 + 本仓库 `CLAUDE.md` 的 Phase 0–8 教学闭环：引导提问 → 压力测试 → 费曼评估，而非直接授课 |
| G3 | **中文优先** | 语料以中文为主，检索用本地多语言 embedding（bge-m3），生成用 Claude |
| G4 | **本地可离线索引** | embedding 全程本地，零 API 成本；只有生成环节调用 Claude |
| G5 | **HTML 前端** | 轻量对话式界面，无需前端构建链 |
| G6 | **数据与应用分离** | 语料在 `deep-learning-data` repo，应用在本 repo，通过路径配置解耦 |

---

## 2. 系统总览

```
┌─────────────────────────────────────────────────────────────┐
│                        浏览器 (web/)                          │
│   苏格拉底对话式 UI · 课程侧栏 · 引用来源展示 · SSE 流式渲染    │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTP / SSE
┌───────────────────────────▼─────────────────────────────────┐
│                    FastAPI 后端 (app/server)                  │
│   /api/courses   /api/search   /api/chat(SSE)   /api/health   │
└──────────┬──────────────────────────────┬────────────────────┘
           │                              │
┌──────────▼───────────┐      ┌───────────▼────────────────────┐
│   RAG 检索层 (app/rag)│      │  教学 Agent (app/tutor)         │
│  ┌────────────────┐  │      │  ┌──────────────────────────┐  │
│  │ chunker        │  │      │  │ Phase 0–8 状态机          │  │
│  │ embeddings     │  │◄─────┤  │ (Socratic loop)          │  │
│  │ store (向量)    │  │ 检索 │  │ Claude 生成 + 引用注入    │  │
│  │ retriever      │  │      │  └──────────────────────────┘  │
│  └────────────────┘  │      └────────────────────────────────┘
└──────────┬───────────┘
           │ 离线构建
┌──────────▼───────────────────────────────────────────────────┐
│              indexer (scripts/build_index.py)                 │
│   遍历 deep-learning-data → 分块 → 本地 embedding → 持久化      │
└──────────┬───────────────────────────────────────────────────┘
           │ 读取
┌──────────▼───────────────────────────────────────────────────┐
│         语料库：../deep-learning-data (独立 repo)              │
│   Content Analysis/{课程}/*.md   ·   learning_path/{课程}/*.md │
└───────────────────────────────────────────────────────────────┘
```

---

## 3. 技术选型

| 层 | 选型 | 理由 |
|----|------|------|
| 后端 | **FastAPI + Uvicorn** | 异步、SSE 友好、与 Python 数据/ML 生态一致 |
| Embedding | **BAAI/bge-m3**（sentence-transformers） | 多语言、中文效果好、可本地离线、零成本 |
| 向量存储 | **本地 numpy 余弦检索**（`.npz` + `.jsonl`） | 骨架阶段零外部依赖、透明可读；语料规模（数千 chunk）下毫秒级。规模变大时可平替 LanceDB / Chroma（见 §8） |
| 生成 | **Claude（anthropic SDK）** | 中文生成质量高、指令跟随强；无 key 时降级为 stub |
| 前端 | **原生 HTML/CSS/JS** | 无构建链、直接由后端托管静态文件 |

> **可插拔原则**：embedding 与生成两端都定义了抽象接口，均带**离线降级实现**（哈希伪 embedding / stub 生成），因此**没有模型和 API key 也能把整条链路跑通**，便于验证架构。

---

## 4. 数据流

### 4.1 离线索引（build 时，一次性/增量）
```
deep-learning-data/Content Analysis/**/*.md
  → chunker：按 markdown 标题层级切块，保留 (课程, 文件, 标题路径) 元数据
  → embeddings：本地 bge-m3 编码为向量
  → store：向量矩阵存 index.npz，元数据+原文存 chunks.jsonl
```

### 4.2 在线问答（运行时）
```
用户消息 + 当前课程/模块上下文
  → retriever：query embedding → top-k 余弦检索（可按课程过滤）
  → tutor.agent：根据当前 Phase 组装 Prompt（检索片段作为"依据"注入）
  → Claude 流式生成苏格拉底式引导 / 压力测试题 / 费曼评估
  → SSE 推送到前端，附带引用来源（课程/文件/标题）
```

---

## 5. 目录结构

```
Systematic-Learning-for-AI/
├── docs/ARCHITECTURE.md          # 本文档
├── README.md                     # 快速上手
├── requirements.txt
├── .env.example                  # 配置样例
├── app/
│   ├── config.py                 # 集中配置（数据路径、模型名、端口）
│   ├── rag/
│   │   ├── chunker.py            # markdown 标题感知分块
│   │   ├── embeddings.py        # 本地 bge-m3 + 离线降级
│   │   ├── store.py             # numpy 向量库（存/取/检索）
│   │   ├── indexer.py           # 语料遍历 → 分块 → 编码 → 持久化
│   │   └── retriever.py         # 查询检索（top-k + 课程过滤）
│   ├── tutor/
│   │   ├── phases.py            # Phase 0–8 定义与每阶段 system prompt
│   │   └── agent.py             # 苏格拉底 Agent：状态 + Claude 调用 + 引用
│   └── server/
│       └── app.py               # FastAPI：路由 + 静态托管 + SSE
├── web/
│   ├── index.html
│   └── static/{css/style.css, js/app.js}
├── scripts/build_index.py        # CLI：构建/重建索引
└── data/index/                   # 生成物：index.npz + chunks.jsonl（gitignore）
```

---

## 6. 教学 Agent 设计（借鉴 deeplearning.ai agent 思路）

复用 `deep-learning-data/CLAUDE.md` 已定义的**七阶技能闭环**，落成一个轻量状态机。每个 Phase 对应
一段 system prompt 前缀，Agent 依据学生状态推进或回溯：

| Phase | 名称 | Agent 行为 |
|-------|------|-----------|
| 1 | 认知探测 | 3–5 个梯度问题，确定起点 |
| 3 | 苏格拉底引导 | **先给类比、严禁直接给定义**；每次解释 ≤500 字 |
| 4 | 压力测试 | 出**变式题**（换行业/加边界），检索语料佐证 |
| 5 | 费曼评估 | 让学生"教 10 岁小孩"，检测逻辑断层 |
| 6 | 应用迁移 | 强制连接真实商业/社会案例 |
| 7 | 传播测试 | 3 句话向外行解释 |

**RAG 在其中的角色**：每个 Phase 生成前，先检索该模块相关的拆解片段作为"事实依据"注入 prompt，
确保引导问题、变式题、评估标准都**扎根于真实课程内容**，而非模型臆想。

### 6.1 掌握度闭环（已实现）

教学不再是无状态单轮，而是一个带记忆的闭环：

```
学生回答 → mastery 评估（Claude 对照检索依据打分 / 离线启发式降级）
         → A(≥90) 翻页  ·  B(70-89) 补充重测  ·  C(<70) 回溯  ·  <60 完整重修
         → progress 持久化（每模块 phase/mastery/评分历史）
         → A 级则 scheduler 按艾宾浩斯间隔写入复习计划（+1/+3/+7/+14/+30 天）
```

对应模块：
- `app/tutor/mastery.py` — 评分 + A/B/C 评级 + 下一步动作（R2 90% 翻页门槛）
- `app/tutor/progress.py` — 学习者进度持久化 + 阶段推进/回溯状态机
- `app/tutor/scheduler.py` — 艾宾浩斯复习调度（写 `review_schedule.json`）

> `SCHEDULE_PATH` 可指向 `deep-learning-data` 的同名文件，与既有教学系统共用一份复习计划。

### 6.2 落地到真实应用（已实现）

学习目标不是"听懂"，而是"能用"。`app/tutor/application.py` 在概念学完后，基于检索依据
生成一个**可动手的小项目/代码任务**（真实场景 + 步骤 + 起步提示 + 可自查的验收标准），
而非空泛的"想一个案例"。前端 `🛠 实战` 按钮直接触发。

### 6.3 前端交互（已接掌握度闭环）

前端把三种交互 + 进度闭环接进同一界面：
- **发送** → 苏格拉底 SSE 引导问答
- **📝 评分** → 提交理解 → 掌握度评级 + 阶段自动推进/回溯 + 复习排期
- **🛠 实战** → 生成落地任务
- **侧栏进度面板** + **到期复习横幅** → 学习者随时看到自己的进度与待复习

---

## 7. API 契约

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查（含索引是否就绪） |
| GET | `/api/courses` | 列出已索引课程及模块数 |
| POST | `/api/search` | `{query, course?, k?}` → 检索片段（调试用） |
| POST | `/api/chat` | `{messages, course?, phase?}` → **SSE** 流式苏格拉底回复 + 引用 |
| POST | `/api/grade` | `{concept, answer, course, module_id, phase}` → 掌握度评级 + 阶段推进 + 复习排期 |
| GET | `/api/progress` | `?learner_id` → 各模块进度 + 到期复习清单 |
| POST | `/api/project` | `{concept, course?}` → 可动手的实战任务（把概念落到真实应用） |

---

## 8. 演进路线（骨架之后）

1. **向量库平替**：语料超万级 chunk 时，`store.py` 换 LanceDB/Chroma（接口已隔离）。
2. **前端接掌握度**：把 `/api/grade` `/api/progress` 接进前端（阶段进度条、评级反馈、到期复习提醒）。
3. **增量索引**：按文件 mtime 只重编变更块。
4. **多模态来源**：AIE 视频转写稿接入同一分块流水线（已兼容 `AI_Engineer_WorldsFair_2026`）。
5. **NotebookLM 联动**：按 `CLAUDE.md` §8 用 `nlm` 生成测验/闪卡回灌语料。
6. **知识输出（Phase 8）**：A 级模块产出直投 Business 内容流水线。

> ✅ 已实现：掌握度闭环（90% 翻页门槛）、进度持久化、艾宾浩斯复习调度（见 §6.1）。
