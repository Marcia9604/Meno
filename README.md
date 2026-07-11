# Systematic Learning for AI

基于 **RAG** 的**苏格拉底式交互学习系统**，用于系统学习 AI 专业课程与最新资料
（AIE 大会视频、论文等）。语料是 [`deep-learning-data`](https://github.com/Marcia9604/deep-learning-data)
中**已深度拆解的结构化 markdown**，不是原文/原视频。教学思路借鉴 deeplearning.ai 的 agent 引导式教学。

> 📐 完整架构设计见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)

---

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

# 3) 启动服务
python -m app.server.app
#   → 打开 http://127.0.0.1:8000
```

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
