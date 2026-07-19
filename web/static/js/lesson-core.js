/*
 * lesson-core.js — 自尊保护型反馈内核 (self-esteem-preserving feedback)
 *
 * v2 核心机制。设计依据（教育心理学）：
 *  - 归因再训练 (Weiner)：把失败归因到「任务难度 / 策略」而非「能力」，避免习得性无助。
 *  - 成长型思维 (Dweck)：强调「还没掌握」而不是「不行」。
 *  - 自尊/留存：答错时先肯定已掌握的部分，再引导重试 —— 绝不判错退出。
 *
 * 铁律（invariant）：任何路径都 **不锁定、不退出、不评"失败"**。locked 恒为 false。
 * 纯函数，无 DOM，可在浏览器与 node 中运行（便于单测）。
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.LessonCore = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var REVEAL_AFTER = 3; // 连续答错到第几次，转为「陪你一起看一遍」的温和揭示（仍不算失败）

  var ENCOURAGE = [
    "这步难是正常的",
    "会卡在这里很常见",
    "别急，这个点确实绕",
    "踩过这个坑的人都是这样学会的"
  ];

  /**
   * 评估一次作答，返回该显示什么反馈、下一步做什么。
   * @param {Object} q            题目对象（含 options / attribution / perOptionWhy / onCorrect...）
   * @param {number} chosenIdx    选了第几个选项
   * @param {number} priorWrong   本题此前已答错的次数（0 = 第一次作答）
   * @returns {Object} { correct, action, locked, tone, feedback }
   *   action: 'advance' | 'retry' | 'reveal'
   *   locked: 恒 false（铁律）
   */
  function evaluate(q, chosenIdx, priorWrong) {
    priorWrong = priorWrong || 0;
    var opt = q.options[chosenIdx];
    var correct = !!(opt && opt.correct);

    if (correct) {
      return {
        correct: true,
        action: "advance",
        locked: false,
        tone: "success",
        feedback: { title: "答对了", body: q.onCorrect || "", mastered: q.onCorrectAffirm || null }
      };
    }

    var attempt = priorWrong + 1; // 这是第几次答错
    var attr = q.attribution || {};
    var why = (q.perOptionWhy && q.perOptionWhy[String(chosenIdx)]) || "";

    // 到达揭示阈值：温和地一起看答案，仍然肯定、仍不算失败，允许继续
    if (attempt >= REVEAL_AFTER) {
      var correctIdx = firstCorrectIndex(q);
      return {
        correct: false,
        action: "reveal",
        locked: false,
        tone: "support",
        feedback: {
          title: "我们一起过一遍 —— 这不算错，只是还没到",
          normalize: attr.normalize || "",
          affirm: attr.affirm || "",
          reveal: correctIdx != null ? q.options[correctIdx].text : "",
          revealWhy: q.onCorrect || "",
          revealIdx: correctIdx
        }
      };
    }

    // 前几次答错：归因 + 肯定已掌握 + 给策略提示 + 引导重试（不锁定）
    return {
      correct: false,
      action: "retry",
      locked: false,
      tone: "encourage",
      feedback: {
        lead: pickEncourage(attempt),
        normalize: attr.normalize || "",
        affirm: attr.affirm || "",
        why: why,
        hint: attr.hint || "",
        attempt: attempt
      }
    };
  }

  function firstCorrectIndex(q) {
    for (var i = 0; i < q.options.length; i++) if (q.options[i].correct) return i;
    return null;
  }

  // 用轮换的鼓励语开头，避免每次都一样（按 attempt 取，保证可预测/可测）
  function pickEncourage(attempt) {
    return ENCOURAGE[(attempt - 1) % ENCOURAGE.length];
  }

  /** 累积「已掌握」技能清单：答对题会把 onCorrectAffirm 记进档案，供后续题在 affirm 里回指。 */
  function recordMastery(masteredList, q) {
    if (q.onCorrectAffirm && masteredList.indexOf(q.onCorrectAffirm) === -1) {
      masteredList.push(q.onCorrectAffirm);
    }
    return masteredList;
  }

  return {
    evaluate: evaluate,
    recordMastery: recordMastery,
    firstCorrectIndex: firstCorrectIndex,
    REVEAL_AFTER: REVEAL_AFTER
  };
});
