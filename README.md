# Systematic Learning for AI

基于 **RAG** 的**苏格拉底式交互学习系统**，用于系统学习 AI 专业课程与最新资料
（AIE 大会视频、论文等）。语料是 [`deep-learning-data`](https://github.com/Marcia9604/deep-learning-data)
中**已深度拆解的结构化 markdown**，不是原文/原视频。教学思路借鉴 deeplearning.ai 的 agent 引导式教学。

> 📐 完整架构设计见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)

---

## v2 · 交互式课程 + 自尊保护反馈（新）

在 RAG/苏格拉底后端之上，新增**数据驱动的交互课**与**自尊保护型反馈**：

- **四步交互课**：理解（微交互）→ 苏格拉底 → 测验（引导式解析）→ 实操。课程内容为 JSON，
  首个真实模块《Building with the Claude API · Messages API 与 Agent Loop》取自 `deep-learning-data`
  的深度拆解（非占位）。
- **自尊保护反馈**（`web/static/js/lesson-core.js`）：答错时**不判错退出**，而是
  鼓励 + 归因（把难度归到「任务/策略」而非「能力」）+ 肯定已掌握 + 引导重试；连续几次后转为
  **温和揭示**（仍不算失败）。铁律：任何路径 `locked` 恒为 `false`。
  - 理论依据：归因再训练（Weiner）、成长型思维（Dweck）、留存优先。
- **入口**：`/lesson.html?id=claude-api-messages`；课程目录 `GET /api/lessons`。
- **自测**：`npm run test:core`（逻辑单测，6/6）、`npm run test:e2e`（真浏览器驱动答错流；需先起服务 + `npm i`）。

## v2.1 · 学习教练 Agent（真正的 agent loop）

课程大纲仍写死（#1 可控），但把「教一个概念」升级为**自主 agent**，补齐 agent 四要素中的 2/3/4：

- **#2 工具调用**：`app/tutor/coach_agent.py` 定义工具（`search_knowledge` / `grade_answer` /
  `make_supplement` / `finish`），由 **LLM 自己决定何时调哪个**（有 `ANTHROPIC_API_KEY` 时走 Claude
  tool-use；无 key 时确定性 planner 兜底，跑同一循环）。
- **#3 think→act→observe 循环**：不停「想→调工具→看结果→再想」直到达标或收尾——正是本课程教的
  Messages API agent loop。
- **#4 反思**：对自己的评分做自检，判得过严/过宽会自动修正（如「答案有实质推理却判 C → 上调 B」）。
- **入口**：`POST /api/coach {concept, answer}` → 返回完整 think/act/observe 轨迹。
- **自测**：`python tests/test_coach_agent.py`（9 项：多步循环 / 工具调用 / 收尾 / 反思上调下调）。

> 与之前诊断的对照：系统整体仍是「固定课程 + RAG」混合架构；**教练 agent 是其中一处货真价实的 agent**。

## 特性

- **RAG 驱动**：回答与出题都基于检索到的拆解语料，扎根事实、不幻觉。
- **苏格拉底式教学**：Phase 认知探测 → 引导 → 压力测试 → 费曼评估 → 应用迁移 → 传播测试。
- **本地 embedding**：`bge-m3` 全程离线索引，零 API 成本。
- **优雅降级**：没有模型 / 没有 API key 也能把整条链路跑通（哈希伪 embedding + stub 生成）。
- **HTML 前端**：对话式界面，流式渲染 + 引用来源展示，无前端构建链。

---

## 快速上手

```bash
# 0) 确保 deep-learning-data 与本 repo 同级克隆（或设 DATA_REPO 指向它）

# 1) 装依赖（可先只装 fastapi/uvicorn/numpy 用离线模式验证链路）
pip install -r requirements.txt

# 2) 构建索引（遍历语料 → 分块 → 本地 embedding → 持久化到 data/index/）
python scripts/build_index.py
#   首次会自动下载 bge-m3 神经 embedding 模型（约 2GB，需联网一次，之后离线可用）
#   想在真模型加载失败时直接报错（而非静默降级哈希）：加 --strict

# 3) 启动服务
python -m app.server.app
#   → 打开 http://127.0.0.1:8000
```

### 关于 embedding 模型（检索质量的关键）

- **默认 `bge-m3`（神经 embedding）**：真正"按意思找"，是能日常使用的前提。首次
  构建索引时从 HuggingFace 下载一次（约 2GB），之后完全本地、离线、零成本。
- **哈希降级**：若未安装模型或网络受限，系统自动降级为非语义的哈希 embedding —— 能跑通
  全链路，但检索按字面匹配、质量低，**仅用于开发/演示**。日志会明确提示当前用的是哪种。
- **网络受限时**：在不受限网络首次下载；或设 `HF_ENDPOINT=https://hf-mirror.com` 走镜像；
  或手动下载后把 `EMBED_MODEL` 指向本地目录。见 `.env.example`。

配置项见 [`.env.example`](.env.example)。要启用 Claude 生成，设置 `ANTHROPIC_API_KEY` 即可；
否则前端会进入"离线演示模式"，仍展示真实检索结果。

---

## 目录

```
app/rag/     RAG 检索层（分块 / embedding / 向量库 / 检索）
app/tutor/   苏格拉底教学 Agent（Phase 状态机 + Claude 生成）
app/server/  FastAPI（课程 / 检索 / SSE 对话 / 静态托管）
web/         对话式前端（HTML/CSS/JS）
scripts/     索引构建 CLI
docs/        架构文档
```

## API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查（含索引/Claude 状态） |
| GET | `/api/courses` | 已索引课程 + 教学阶段 |
| POST | `/api/search` | 检索调试 |
| POST | `/api/chat` | SSE 流式苏格拉底对话 |
