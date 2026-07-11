// 苏格拉底式对话前端。与后端 SSE 对接，展示流式回复 + 引用来源。
const $ = (s) => document.querySelector(s);
const messagesEl = $("#messages");
const inputEl = $("#input");
const formEl = $("#composer");
const sendBtn = $("#send");
const courseSel = $("#course-select");
const phaseListEl = $("#phase-list");

let currentPhase = "socratic";
const history = []; // {role, content}

// ---------- 初始化：拉课程 + 阶段 + 健康 ----------
async function init() {
  try {
    const health = await fetch("/api/health").then((r) => r.json());
    setStatus(
      health.index_ready ? "ok" : "err",
      health.index_ready
        ? health.claude ? "就绪 · Claude 已启用" : "就绪 · 离线演示模式"
        : "索引未构建，请先运行 build_index.py"
    );

    const data = await fetch("/api/courses").then((r) => r.json());
    (data.courses || []).forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c.name;
      opt.textContent = `${c.name} (${c.chunks})`;
      courseSel.appendChild(opt);
    });

    const phases = data.phases || [{ key: "socratic", name: "苏格拉底引导" }];
    phases.forEach((p) => {
      const btn = document.createElement("button");
      btn.className = "phase-btn" + (p.key === currentPhase ? " active" : "");
      btn.textContent = p.name;
      btn.onclick = () => {
        currentPhase = p.key;
        [...phaseListEl.children].forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
      };
      phaseListEl.appendChild(btn);
    });
  } catch (e) {
    setStatus("err", "无法连接后端");
  }
}

function setStatus(kind, text) {
  $("#status-dot").className = "dot " + (kind === "ok" ? "ok" : kind === "err" ? "err" : "");
  $("#status-text").textContent = text;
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

// ---------- 发送 + SSE 流 ----------
async function send(text) {
  history.push({ role: "user", content: text });
  addMessage("user", text);

  const bubble = addMessage("tutor", "");
  bubble.classList.add("cursor");
  sendBtn.disabled = true;

  try {
    const resp = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history, course: courseSel.value || null, phase: currentPhase }),
    });

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let acc = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop();
      for (const evt of events) {
        const ev = parseSSE(evt);
        if (ev.event === "meta") {
          renderCitations(bubble, JSON.parse(ev.data).citations);
        } else if (ev.event === "token") {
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
    sendBtn.disabled = false;
  }
}

function parseSSE(block) {
  const out = { event: "message", data: "" };
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) out.event = line.slice(6).trim();
    else if (line.startsWith("data:")) out.data += line.slice(5).trim();
  }
  return out;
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
