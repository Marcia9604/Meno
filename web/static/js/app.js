// 苏格拉底式对话前端。三种交互：引导问答(SSE) / 掌握度评分 / 实战任务，
// 外加进度面板与到期复习提醒——把掌握度闭环接进界面。
const $ = (s) => document.querySelector(s);
const messagesEl = $("#messages");
const inputEl = $("#input");
const formEl = $("#composer");
const sendBtn = $("#send");
const gradeBtn = $("#grade-btn");
const projectBtn = $("#project-btn");
const courseSel = $("#course-select");
const moduleInput = $("#module-input");
const conceptInput = $("#concept-input");
const phaseListEl = $("#phase-list");
const progressPanel = $("#progress-panel");
const reviewBanner = $("#review-banner");

let currentPhase = "socratic";
let phaseMeta = [];
const history = []; // {role, content}

const LEVEL_CLASS = { A: "lv-a", B: "lv-b", C: "lv-c" };

// ---------- 初始化 ----------
async function init() {
  try {
    const health = await fetch("/api/health").then((r) => r.json());
    setStatus(
      health.index_ready ? "ok" : "err",
      health.index_ready
        ? health.openai ? "就绪 · OpenAI 已启用" : "就绪 · 离线演示模式"
        : "索引未构建，请先运行 build_index.py"
    );

    const data = await fetch("/api/courses").then((r) => r.json());
    (data.courses || []).forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c.name;
      opt.textContent = `${c.name} (${c.chunks})`;
      courseSel.appendChild(opt);
    });

    phaseMeta = data.phases || [{ key: "socratic", name: "苏格拉底引导" }];
    phaseMeta.forEach((p) => {
      const btn = document.createElement("button");
      btn.className = "phase-btn" + (p.key === currentPhase ? " active" : "");
      btn.textContent = p.name;
      btn.dataset.key = p.key;
      btn.onclick = () => selectPhase(p.key);
      phaseListEl.appendChild(btn);
    });

    await refreshProgress();
  } catch (e) {
    setStatus("err", "无法连接后端");
  }
}

function selectPhase(key) {
  currentPhase = key;
  [...phaseListEl.children].forEach((b) =>
    b.classList.toggle("active", b.dataset.key === key)
  );
}

function setStatus(kind, text) {
  $("#status-dot").className = "dot " + (kind === "ok" ? "ok" : kind === "err" ? "err" : "");
  $("#status-text").textContent = text;
}

// ---------- 进度面板 + 复习提醒 ----------
async function refreshProgress() {
  const p = await fetch("/api/progress").then((r) => r.json()).catch(() => null);
  if (!p) return;

  // 到期复习横幅
  if (p.due_reviews && p.due_reviews.length) {
    const names = p.due_reviews.map((d) => `${d.course} · ${d.title}`).join("；");
    reviewBanner.textContent = `⏰ 有 ${p.due_reviews.length} 个模块到期需要复习：${names}`;
    reviewBanner.classList.remove("hidden");
  } else {
    reviewBanner.classList.add("hidden");
  }

  // 模块进度
  if (!p.modules || !p.modules.length) {
    progressPanel.innerHTML = '<span class="muted-note">还没有学习记录</span>';
    return;
  }
  progressPanel.innerHTML = "";
  p.modules.forEach((m) => {
    const row = document.createElement("div");
    row.className = "prog-row";
    const lv = m.mastery ? `<span class="lvl ${LEVEL_CLASS[m.mastery] || ""}">${m.mastery}</span>` : "";
    const done = m.completed ? " ✅" : "";
    row.innerHTML = `<div class="prog-top">${m.module_id}${done} ${lv}</div>
      <div class="prog-sub">${phaseName(m.phase)} · 最高 ${m.best_score}</div>`;
    progressPanel.appendChild(row);
  });
}

function phaseName(key) {
  const p = phaseMeta.find((x) => x.key === key);
  return p ? p.name : key;
}

// ---------- 消息渲染 ----------
function addMessage(role, text = "") {
  const wrap = document.createElement("div");
  wrap.className = "msg " + role;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  wrap.appendChild(bubble);
  messagesEl.appendChild(wrap);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return bubble;
}

function addCard(html) {
  const wrap = document.createElement("div");
  wrap.className = "msg tutor";
  const bubble = document.createElement("div");
  bubble.className = "bubble card";
  bubble.innerHTML = html;
  wrap.appendChild(bubble);
  messagesEl.appendChild(wrap);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function renderCitations(bubble, citations) {
  if (!citations || !citations.length) return;
  const box = document.createElement("div");
  box.className = "citations";
  box.innerHTML = "📚 依据：";
  citations.forEach((c) => {
    const el = document.createElement("span");
    el.className = "cite";
    el.innerHTML = `<b>${c.course}</b> · ${c.heading} (${c.score})`;
    box.appendChild(el);
  });
  bubble.parentElement.appendChild(box);
}

function esc(s) {
  return (s || "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
}
function ctx() {
  return { course: courseSel.value || null, module: moduleInput.value.trim(), concept: conceptInput.value.trim() };
}

// ---------- 1) 苏格拉底问答（SSE） ----------
async function send(text) {
  history.push({ role: "user", content: text });
  addMessage("user", text);
  const bubble = addMessage("tutor", "");
  bubble.classList.add("cursor");
  disableAll(true);

  try {
    const resp = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history, course: courseSel.value || null, phase: currentPhase }),
    });
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "", acc = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop();
      for (const evt of events) {
        const ev = parseSSE(evt);
        if (ev.event === "meta") renderCitations(bubble, JSON.parse(ev.data).citations);
        else if (ev.event === "token") {
          acc += JSON.parse(ev.data).text;
          bubble.textContent = acc;
          messagesEl.scrollTop = messagesEl.scrollHeight;
        }
      }
    }
    history.push({ role: "assistant", content: acc });
  } catch (e) {
    bubble.textContent = "⚠️ 请求失败：" + e.message;
  } finally {
    bubble.classList.remove("cursor");
    disableAll(false);
  }
}

// ---------- 2) 提交评分 ----------
async function submitGrade(answer) {
  const c = ctx();
  if (!c.course || !c.concept) {
    return flashHint("评分需要先选择「课程」并填写「当前概念」");
  }
  addMessage("user", "【提交评分】" + answer);
  disableAll(true);
  try {
    const r = await fetch("/api/grade", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        concept: c.concept, answer, course: c.course,
        module_id: c.module || "M00", phase: currentPhase,
      }),
    }).then((x) => x.json());

    const g = r.grade;
    const actionText = {
      advance: "✅ 达标，翻页进入下一阶段",
      supplement: "🟡 基本掌握，生成补充后重测",
      backtrack: "🔴 有偏差，回溯上一阶段",
      remedial: "⛔ 硬失败，完整重修",
    }[g.action] || g.action;

    let html = `<div class="grade-head">掌握度评估
      <span class="lvl ${LEVEL_CLASS[g.level] || ""}">${g.level} · ${g.score}分</span></div>
      <div class="grade-action">${actionText} → 下一阶段：<b>${phaseName(r.next_phase)}</b></div>`;
    if (g.rationale) html += `<div class="grade-note">${esc(g.rationale)}</div>`;
    if (g.missing && g.missing.length)
      html += `<div class="grade-note">遗漏点：${g.missing.map(esc).join("、")}</div>`;
    if (r.review) html += `<div class="grade-note">🔁 已排复习：${r.review.next_review}</div>`;
    if (g.approximate) html += `<div class="grade-note approx">（离线近似评分，配置 OPENAI_API_KEY 获得真实评估）</div>`;
    addCard(html);

    selectPhase(r.next_phase);
    await refreshProgress();
  } catch (e) {
    addCard("⚠️ 评分失败：" + esc(e.message));
  } finally {
    disableAll(false);
  }
}

// ---------- 3) 实战任务 ----------
async function makeProject() {
  const c = ctx();
  const concept = c.concept;
  if (!concept) return flashHint("生成实战任务需要先填写「当前概念」");
  addMessage("user", "【实战任务】" + concept);
  disableAll(true);
  try {
    const r = await fetch("/api/project", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ concept, course: c.course }),
    }).then((x) => x.json());
    const p = r.project;
    const list = (arr) => (arr || []).map((s) => `<li>${esc(s)}</li>`).join("");
    let html = `<div class="proj-title">🛠 ${esc(p.title)} <span class="proj-kind">${p.kind}</span></div>
      <div class="proj-scenario">${esc(p.scenario)}</div>`;
    if (p.steps?.length) html += `<div class="proj-h">步骤</div><ol>${list(p.steps)}</ol>`;
    if (p.starter_hints?.length) html += `<div class="proj-h">起步提示</div><ul>${list(p.starter_hints)}</ul>`;
    if (p.success_criteria?.length) html += `<div class="proj-h">验收标准</div><ul>${list(p.success_criteria)}</ul>`;
    if (p.stretch) html += `<div class="proj-h">进阶（选做）</div><div>${esc(p.stretch)}</div>`;
    if (p.approximate) html += `<div class="grade-note approx">（离线模板，配置 OPENAI_API_KEY 得到扎根课程依据的具体任务）</div>`;
    addCard(html);
  } catch (e) {
    addCard("⚠️ 生成失败：" + esc(e.message));
  } finally {
    disableAll(false);
  }
}

// ---------- 工具 ----------
function parseSSE(block) {
  const out = { event: "message", data: "" };
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) out.event = line.slice(6).trim();
    else if (line.startsWith("data:")) out.data += line.slice(5).trim();
  }
  return out;
}
function disableAll(v) {
  [sendBtn, gradeBtn, projectBtn].forEach((b) => (b.disabled = v));
}
function flashHint(msg) {
  addCard(`💡 ${esc(msg)}`);
}

// ---------- 事件绑定 ----------
formEl.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = inputEl.value.trim();
  if (!text) return;
  inputEl.value = "";
  inputEl.style.height = "auto";
  send(text);
});
gradeBtn.addEventListener("click", () => {
  const text = inputEl.value.trim();
  if (!text) return flashHint("请先在输入框写下你对这个概念的理解，再提交评分");
  inputEl.value = "";
  inputEl.style.height = "auto";
  submitGrade(text);
});
projectBtn.addEventListener("click", () => makeProject());

inputEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    formEl.requestSubmit();
  }
});
inputEl.addEventListener("input", () => {
  inputEl.style.height = "auto";
  inputEl.style.height = Math.min(inputEl.scrollHeight, 160) + "px";
});

init();
