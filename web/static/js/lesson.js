/* lesson.js — 数据驱动的交互课播放器（v2）。
 * 读取课程 JSON → 四步走一遍；测验阶段用 lesson-core 的自尊保护反馈：答错=鼓励+归因+引导重试，绝不判错退出。 */
(function () {
  "use strict";
  var Core = window.LessonCore;
  var qs = new URLSearchParams(location.search);
  var LESSON_ID = qs.get("id") || "openai-agent-loop";

  var shell = document.getElementById("shell");
  var mastered = []; // 已掌握技能清单（答对累积），供反馈回指

  fetch("/lessons/" + LESSON_ID + ".json")
    .then(function (r) { if (!r.ok) throw new Error("找不到课程 " + LESSON_ID); return r.json(); })
    .then(start)
    .catch(function (e) { shell.innerHTML = '<div class="loading">⚠️ 加载失败：' + esc(e.message) + "</div>"; });

  function start(lesson) {
    document.title = lesson.title + " · Meno";
    // 扁平化：phases -> steps（带 phase 序号/名）
    var phaseTypes = [], steps = [];
    lesson.phases.forEach(function (ph, pi) {
      if (phaseTypes.indexOf(ph.name) === -1) phaseTypes.push(ph.name);
      ph.steps.forEach(function (s) { steps.push({ s: s, phaseIdx: phaseTypes.indexOf(ph.name), phaseName: ph.name }); });
    });

    shell.innerHTML =
      '<div class="crumb"><b>' + esc(lesson.course_zh) + "</b> · " + esc(lesson.module) + " " + esc(lesson.title) +
      ' · <span title="' + esc(lesson.source) + '">真实拆解语料</span></div>' +
      '<div class="phases" id="phases"></div><div class="prog"><i id="progfill"></i></div>' +
      '<div id="slot"></div>' +
      '<div class="nav"><button class="btn ghost" id="prev" style="visibility:hidden">← 上一步</button>' +
      '<span class="hint" id="hint"></span><button class="btn primary" id="next">开始 →</button></div>';

    var idx = 0, unlocked = {};
    var slot = document.getElementById("slot"), next = document.getElementById("next"),
        prev = document.getElementById("prev"), hint = document.getElementById("hint"),
        phasesEl = document.getElementById("phases"), progfill = document.getElementById("progfill");

    function unlock() { unlocked[idx] = true; next.disabled = false; }

    function renderPhases() {
      var cur = steps[idx].phaseIdx;
      var syms = ["①","②","③","④","⑤","⑥","⑦"];
      phasesEl.innerHTML = phaseTypes.map(function (n, i) {
        var cls = i === cur ? "active" : (i < cur ? "done" : "");
        return '<div class="ph ' + cls + '"><span class="pn">' + (syms[i] || (i + 1)) + "</span>" + esc(n) + "</div>";
      }).join("");
      progfill.style.width = Math.round(idx / (steps.length - 1) * 100) + "%";
    }

    function render() {
      var entry = steps[idx], s = entry.s;
      slot.innerHTML = renderStep(s);
      wire(s);
      prev.style.visibility = idx === 0 ? "hidden" : "visible";
      hint.textContent = "";
      var needGate = s.kind === "compare" || s.kind === "loop" || s.kind === "socratic" || s.kind === "quiz";
      next.disabled = needGate && !unlocked[idx];
      next.textContent = idx === steps.length - 1 ? "完成 🎉" : (idx === 0 ? "开始 →" : "继续 →");
      if (needGate && !unlocked[idx]) next.textContent = s.gate || "先完成上面的互动";
      renderPhases();
    }

    next.addEventListener("click", function () {
      if (next.disabled) return;
      if (idx < steps.length - 1) { idx++; render(); window.scrollTo({ top: 0, behavior: "smooth" }); }
      else { hint.textContent = "本模块完成 —— 掌握了：" + (mastered.join(" · ") || "Messages API 与 Agent Loop"); }
    });
    prev.addEventListener("click", function () { if (idx > 0) { idx--; render(); } });

    // ---------- 渲染各类型 ----------
    function renderStep(s) {
      if (s.kind === "compare") return renderCompare(s);
      if (s.kind === "loop") return renderLoop(s);
      if (s.kind === "socratic") return renderSocratic(s);
      if (s.kind === "quiz") return renderQuiz(s);
      if (s.kind === "project") return renderProject(s);
      if (s.kind === "coach") return renderCoach(s);
      return "";
    }
    function card(ekCls, eb, title, body) {
      return '<div class="card"><div class="eyebrow ' + ekCls + '">' + esc(eb) + "</div><h2>" + title + "</h2>" + body + "</div>";
    }
    function renderCompare(s) {
      return card("", s.eyebrow, esc(s.title),
        "<p>" + s.intro + "</p><div class='toggle-row' id='tgs'></div><div class='stage2' id='cstage'></div><div class='cnote' id='cnote'></div>");
    }
    function renderLoop(s) {
      return card("", s.eyebrow, esc(s.title),
        "<p>" + esc(s.intro) + "</p><div class='llog'><div class='goal'>" + esc(s.goal) +
        "</div><div id='lstep'><div class='step-t' style='color:var(--muted)'>点「下一步」开始 →</div></div></div>" +
        "<button class='mini-btn' id='loopnext'>下一步 ▶</button><div class='keyline' id='keyline' style='display:none'>💡 " + esc(s.keyline) + "</div>");
    }
    function renderSocratic(s) {
      return card("socr", s.eyebrow, esc(s.title),
        "<p>" + esc(s.prompt) + "</p>" + choicesHtml(s.options));
    }
    function renderQuiz(s) {
      return card("test", s.eyebrow, esc(s.title),
        "<p><b>" + esc(s.stem) + "</b></p>" + choicesHtml(s.options) +
        "<div class='feedback' id='fb'></div>");
    }
    function renderProject(s) {
      var steps_list = s.steps_list.map(function (x) { return "<li>" + x + "</li>"; }).join("");
      var ragAsks = s.rag.map(function (r, i) { return "<button class='rag-ask' data-i='" + i + "'>🔍 " + esc(r.q) + "</button>"; }).join("");
      return card("proj", s.eyebrow, esc(s.title),
        "<p>" + s.intro + "</p><div class='proj-brief'><h3>" + esc(s.brief_title) + "</h3><ol class='proj-steps'>" + steps_list + "</ol></div>" +
        "<p style='font-size:.86rem;color:var(--faint)'>" + esc(s.rag_hint) + "</p>" +
        "<div class='rag'><div class='rag-head'><span style='font-size:18px'>📚</span><div><div class='rt'>随身知识库</div>" +
        "<div class='rs'>做项目卡住时随时查</div></div><span class='p2'>第二部分 · RAG</span></div>" +
        "<div class='rag-body' id='ragbody'>" + ragAsks + "<div class='rag-answer' id='raga'></div></div></div>");
    }
    function renderCoach(s) {
      return card("proj", s.eyebrow, esc(s.title),
        "<p>" + s.intro + "</p>" +
        "<textarea id='coach-answer' class='coach-ta' placeholder='" + esc(s.placeholder) + "'></textarea>" +
        "<button class='mini-btn' id='coach-run'>" + esc(s.cta) + "</button>" +
        "<div class='coach-trace' id='coach-trace'></div>");
    }
    function choicesHtml(options) {
      return "<div class='choices' id='choices'>" + options.map(function (o, i) {
        return "<button class='choice' data-i='" + i + "'><span class='mk'>✓</span><span>" + esc(o.text) + "</span></button>";
      }).join("") + "</div>";
    }

    // ---------- 交互装配 ----------
    function wire(s) {
      if (s.kind === "compare") wireCompare(s);
      else if (s.kind === "loop") wireLoop(s);
      else if (s.kind === "socratic") wireSocratic(s);
      else if (s.kind === "quiz") wireQuiz(s);
      else if (s.kind === "project") wireProject(s);
      else if (s.kind === "coach") wireCoach(s);
    }
    function wireCoach(s) {
      unlock(); // 复盘不阻塞完成
      var runBtn = document.getElementById("coach-run"),
          traceEl = document.getElementById("coach-trace"),
          ta = document.getElementById("coach-answer");
      var ICON = { grade_answer: "📊 评分", search_knowledge: "🔍 查知识库", make_supplement: "📝 生成补充", finish: "🏁 收尾" };
      runBtn.addEventListener("click", function () {
        var answer = (ta.value || "").trim();
        if (!answer) { ta.focus(); return; }
        runBtn.disabled = true; runBtn.textContent = "Meno 在思考…";
        traceEl.innerHTML = "<div class='coach-thinking'>🧠 Meno agent 启动 think → act → observe 循环…</div>";
        fetch("/api/meno", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ concept: s.concept, answer: answer })
        }).then(function (r) { return r.json(); }).then(function (d) {
          traceEl.innerHTML = "<div class='coach-meta'>🎯 " + esc(d.goal) +
            " · 驱动：<b>" + (d.driver === "openai" ? "OpenAI 自主决策" : "离线 planner") +
            "</b> · 终点：<b>" + esc(d.outcome) + "</b></div>";
          var steps = d.steps || [];
          (function reveal(i) {
            if (i >= steps.length) {
              var tail = document.createElement("div");
              tail.className = "coach-done";
              tail.innerHTML = "✅ 循环结束 —— 这就是一个真 agent：<b>它自己决定调哪个工具、转了几圈、还检查了自己的判断</b>。";
              traceEl.appendChild(tail); return;
            }
            var st = steps[i], el = document.createElement("div");
            el.className = "ctrace"; el.style.animationDelay = "0s";
            el.innerHTML =
              "<div class='ct-n'>" + (i + 1) + "</div><div class='ct-body'>" +
              "<div class='ct-think'>🧠 " + esc(st.thought) + "</div>" +
              "<div class='ct-act'>🖐 " + (ICON[st.action] || esc(st.action)) + "</div>" +
              "<div class='ct-obs'>👀 " + esc(shortObs(st.observation)) + "</div>" +
              (st.reflection ? "<div class='ct-ref'>🔁 反思：" + esc(st.reflection) + "</div>" : "") +
              "</div>";
            traceEl.appendChild(el);
            traceEl.scrollIntoView({ block: "end", behavior: "smooth" });
            setTimeout(function () { reveal(i + 1); }, 850);
          })(0);
          runBtn.textContent = "再试一次（换个说法）"; runBtn.disabled = false;
        }).catch(function (e) {
          traceEl.innerHTML = "<div class='coach-thinking'>⚠️ Meno 调用失败：" + esc(e.message) + "</div>";
          runBtn.disabled = false; runBtn.textContent = s.cta;
        });
      });
    }
    function shortObs(o) {
      if (!o) return "";
      if (o.level) return "评为 " + o.level + "（" + o.score + " 分）" + (o.reflected ? " · 已自检" : "");
      if (o.passages) return "检索到 " + o.passages.length + " 段依据";
      if (o.supplement) return String(o.supplement).slice(0, 60);
      if (o.outcome) return o.outcome + "：" + (o.summary || "");
      return JSON.stringify(o).slice(0, 70);
    }
    function wireCompare(s) {
      var seen = {}, tgs = document.getElementById("tgs");
      s.toggle.forEach(function (t) {
        var b = document.createElement("button"); b.className = "tg"; b.textContent = t.label; b.dataset.k = t.key;
        b.addEventListener("click", function () {
          [].forEach.call(tgs.children, function (x) { x.classList.remove("on"); }); b.classList.add("on");
          var h = "<div class='flowline'>" + t.nodes.map(function (n) {
            return n === "→" ? "<span class='farrow'>→</span>" : "<span class='fnode" + (t.key === "api" ? " hl" : "") + "'>" + esc(n) + "</span>";
          }).join("") + "</div>";
          document.getElementById("cstage").innerHTML = h;
          document.getElementById("cnote").innerHTML = t.note;
          seen[t.key] = true;
          if (Object.keys(seen).length >= s.toggle.length) unlock();
        });
        tgs.appendChild(b);
      });
    }
    function wireLoop(s) {
      var i = -1, btn = document.getElementById("loopnext");
      btn.addEventListener("click", function () {
        i++; if (i >= s.sequence.length) return;
        var st = s.sequence[i];
        document.getElementById("lstep").innerHTML = "<div class='step-k'>" + esc(st.label) + "</div><div class='step-t'>" + esc(st.text) + "</div>";
        if (i === s.sequence.length - 1) { btn.textContent = "循环完成 ✓"; btn.classList.add("ghost"); document.getElementById("keyline").style.display = "block"; unlock(); }
        else btn.textContent = "下一步 ▶ (" + (i + 2) + "/" + s.sequence.length + ")";
      });
    }
    function wireSocratic(s) {
      var wrap = document.getElementById("choices");
      [].forEach.call(wrap.children, function (btn, i) {
        btn.addEventListener("click", function () {
          if (wrap.dataset.done) return;
          var opt = s.options[i];
          btn.classList.add(opt.correct ? "correct" : "notyet");
          if (opt.correct) { wrap.dataset.done = "1"; [].forEach.call(wrap.children, function (b) { b.disabled = true; }); unlock(); }
          hint.textContent = ""; // 反馈用内联 why
          showInlineWhy(btn, opt.why);
        });
      });
    }
    function showInlineWhy(btn, why) {
      var ex = btn.querySelector(".why"); if (ex) return;
      var d = document.createElement("div"); d.className = "why fb-line"; d.style.flexBasis = "100%"; d.innerHTML = why;
      btn.appendChild(d);
    }

    // ---- 测验：自尊保护反馈流 ----
    function wireQuiz(s) {
      var wrap = document.getElementById("choices"), fb = document.getElementById("fb");
      var priorWrong = 0, solved = false;
      [].forEach.call(wrap.children, function (btn, i) {
        btn.addEventListener("click", function () {
          if (solved) return;
          var res = Core.evaluate(s, i, priorWrong);
          clearMarks(wrap);
          if (res.correct) {
            solved = true;
            btn.classList.add("correct");
            [].forEach.call(wrap.children, function (b) { b.disabled = true; });
            Core.recordMastery(mastered, s);
            fb.className = "feedback success show";
            fb.innerHTML = "<div class='fb-lead'>✅ " + res.feedback.title + "</div><div class='fb-line'>" + res.feedback.body + "</div>" +
              (res.feedback.mastered ? "<div class='mastered-tag'>✓ 已掌握：" + esc(res.feedback.mastered) + "</div>" : "");
            unlock();
          } else if (res.action === "retry") {
            priorWrong++;
            btn.classList.add("notyet");
            renderEncourage(fb, res.feedback);
          } else { // reveal —— 温和揭示，仍允许继续，不算失败
            priorWrong++;
            solved = true;
            renderReveal(fb, res.feedback, wrap);
            [].forEach.call(wrap.children, function (b) { b.disabled = true; });
            unlock();
          }
        });
      });
    }
    function clearMarks(wrap) { [].forEach.call(wrap.children, function (b) { b.classList.remove("notyet"); }); }
    function renderEncourage(fb, f) {
      fb.className = "feedback encourage show";
      fb.innerHTML =
        "<div class='fb-lead'>🌱 " + esc(f.lead) + "</div>" +
        (f.normalize ? "<div class='fb-line'>" + f.normalize + "</div>" : "") +
        (f.why ? "<div class='fb-line'>你选的这个：" + f.why + "</div>" : "") +
        (f.affirm ? "<div class='fb-affirm'>" + f.affirm + "</div>" : "") +
        (f.hint ? "<div class='fb-hint'>💡 提示：" + f.hint + "</div>" : "") +
        "<button class='fb-retry' id='retrybtn'>再试一次 →</button>";
      var rb = document.getElementById("retrybtn");
      if (rb) rb.addEventListener("click", function () { fb.className = "feedback"; fb.innerHTML = ""; });
    }
    function renderReveal(fb, f, wrap) {
      if (f.revealIdx != null && wrap.children[f.revealIdx]) wrap.children[f.revealIdx].classList.add("reveal-correct");
      fb.className = "feedback support show";
      fb.innerHTML =
        "<div class='fb-lead'>🤝 " + esc(f.title) + "</div>" +
        (f.normalize ? "<div class='fb-line'>" + f.normalize + "</div>" : "") +
        (f.affirm ? "<div class='fb-affirm'>" + f.affirm + "</div>" : "") +
        "<div class='fb-line'>正解：<b>" + esc(f.reveal) + "</b></div>" +
        (f.revealWhy ? "<div class='fb-line'>" + f.revealWhy + "</div>" : "") +
        "<div class='fb-hint'>下次遇到类似的，你已经知道往哪想了。继续 →</div>";
    }

    function wireProject(s) {
      var body = document.getElementById("ragbody"), a = document.getElementById("raga");
      [].forEach.call(body.querySelectorAll(".rag-ask"), function (btn) {
        btn.addEventListener("click", function () {
          var r = s.rag[+btn.dataset.i];
          a.className = "rag-answer show";
          a.innerHTML = "<div class='ra-t'>" + esc(r.a) + "</div><div class='rag-cites'>" +
            r.cites.map(function (c) { return "<span class='c'>" + esc(c) + "</span>"; }).join("") + "</div>";
        });
      });
    }

    render();
  }

  function esc(s) { return (s == null ? "" : String(s)).replace(/[&<>]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]; }); }
})();
