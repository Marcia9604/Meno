/* 自测：自尊保护反馈内核 (lesson-core)。运行：node tests/test_lesson_core.js */
const assert = require("assert");
const path = require("path");
const LessonCore = require(path.join(__dirname, "..", "web", "static", "js", "lesson-core.js"));

const Q = {
  options: [
    { text: "错的 A", correct: false },
    { text: "对的 B", correct: true },
    { text: "错的 C", correct: false }
  ],
  onCorrect: "对了！",
  onCorrectAffirm: "谁存状态",
  attribution: { normalize: "这步难是正常的…", affirm: "你已经掌握了 X", hint: "回想第 4 步…" },
  perOptionWhy: { "0": "A 不对因为…", "2": "C 不对因为…" }
};

let pass = 0;
function ok(name, fn) { fn(); console.log("  ✓ " + name); pass++; }

console.log("lesson-core 自测：");

ok("答对 → advance，标记已掌握", () => {
  const r = LessonCore.evaluate(Q, 1, 0);
  assert.strictEqual(r.correct, true);
  assert.strictEqual(r.action, "advance");
  assert.strictEqual(r.locked, false);
  assert.strictEqual(r.feedback.mastered, "谁存状态");
});

ok("第一次答错 → retry，含归因/肯定/提示，且不锁定", () => {
  const r = LessonCore.evaluate(Q, 0, 0);
  assert.strictEqual(r.correct, false);
  assert.strictEqual(r.action, "retry");
  assert.strictEqual(r.locked, false);
  assert.ok(r.feedback.normalize.length > 0, "应有归因(normalize)");
  assert.ok(r.feedback.affirm.length > 0, "应肯定已掌握(affirm)");
  assert.ok(r.feedback.hint.length > 0, "应给策略提示(hint)");
  assert.strictEqual(r.feedback.why, "A 不对因为…");
});

ok("第二次答错 → 仍 retry，仍不锁定", () => {
  const r = LessonCore.evaluate(Q, 2, 1);
  assert.strictEqual(r.action, "retry");
  assert.strictEqual(r.locked, false);
  assert.strictEqual(r.feedback.why, "C 不对因为…");
});

ok("第三次答错 → 温和揭示(reveal)，指出正解，仍不算失败/不锁定", () => {
  const r = LessonCore.evaluate(Q, 0, 2);
  assert.strictEqual(r.action, "reveal");
  assert.strictEqual(r.locked, false);
  assert.strictEqual(r.feedback.revealIdx, 1);
  assert.strictEqual(r.feedback.reveal, "对的 B");
  assert.ok(!/失败|错误|不行/.test(r.feedback.title), "揭示话术不得含指责词");
});

ok("铁律：任何路径 locked 恒为 false", () => {
  for (let choice = 0; choice < 3; choice++)
    for (let prior = 0; prior < 6; prior++)
      assert.strictEqual(LessonCore.evaluate(Q, choice, prior).locked, false);
});

ok("recordMastery 累积且去重", () => {
  let m = [];
  LessonCore.recordMastery(m, Q);
  LessonCore.recordMastery(m, Q);
  assert.deepStrictEqual(m, ["谁存状态"]);
});

console.log(`\n全部通过：${pass}/6 ✅`);
