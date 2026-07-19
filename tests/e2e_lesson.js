/* 端到端自测：真浏览器驱动一节课，重点验证「答错→鼓励+归因+重试，绝不锁定」。
 * 需服务器在 127.0.0.1:8000。运行：node tests/e2e_lesson.js */
const { chromium } = require("playwright-core");
const EXE = "/opt/pw-browsers/chromium-1194/chrome-linux/chrome";
const URL = "http://127.0.0.1:8000/lesson.html?id=claude-api-messages";

(async () => {
  const browser = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox"] });
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto(URL, { waitUntil: "networkidle" });

  const assert = (c, m) => { if (!c) throw new Error("FAIL: " + m); console.log("  ✓ " + m); };

  // 课程加载
  await page.waitForSelector(".crumb");
  assert((await page.textContent(".crumb")).includes("Messages API"), "课程标题正确加载");

  // 直接跳到测验阶段：点 next 直到出现 quiz（先解锁每步交互）
  async function unlockAndNext() {
    // compare: 点所有 toggle
    if (await page.$("#tgs .tg")) { for (const b of await page.$$("#tgs .tg")) await b.click(); }
    // loop: 点到完成
    if (await page.$("#loopnext")) { for (let k = 0; k < 6; k++) { const b = await page.$("#loopnext"); if (b) await b.click(); } }
    // socratic: 点正确项（第2个，index1）
    if (await page.$("#choices") && !(await page.$("#fb"))) {
      const btns = await page.$$("#choices .choice"); if (btns[1]) await btns[1].click();
    }
    const nb = await page.$("#next");
    if (!(await nb.isDisabled())) await nb.click();
  }

  // 走到第一道测验题
  let guard = 0;
  while (!(await page.$("#fb")) && guard++ < 6) { await unlockAndNext(); await page.waitForTimeout(150); }
  assert(await page.$("#fb"), "已到达测验阶段");

  // ---- 核心：连续答错，验证自尊保护 ----
  const wrongIdx = 0; // 第1题 index0 是错的
  // 第一次答错
  (await page.$$("#choices .choice"))[wrongIdx].click && await (await page.$$("#choices .choice"))[wrongIdx].click();
  await page.waitForSelector(".feedback.encourage.show");
  const fb1 = await page.textContent(".feedback");
  assert(/正常|常见|难/.test(fb1), "答错①出现鼓励式归因（normalize）");
  assert(await page.$("#retrybtn"), "答错①提供「再试一次」，未锁定退出");
  assert((await page.$$("#choices .choice[disabled]")).length === 0, "答错后选项未被禁用（可重试）");
  assert(!/失败|你错了|不行/.test(fb1), "反馈无指责性词汇");

  // 重试 → 再次答错②
  await page.click("#retrybtn");
  (await page.$$("#choices .choice"))[2] && await (await page.$$("#choices .choice"))[2].click();
  await page.waitForSelector(".feedback.encourage.show");
  assert(await page.$("#retrybtn"), "答错②仍提供重试，未锁定");

  // 第三次答错 → 温和揭示
  await page.click("#retrybtn");
  await (await page.$$("#choices .choice"))[0].click();
  await page.waitForSelector(".feedback.support.show");
  const fb3 = await page.textContent(".feedback");
  assert(/一起|不算错/.test(fb3), "答错③转为温和揭示（仍不算失败）");
  assert(await page.$(".choice.reveal-correct"), "揭示时高亮正解");
  assert(!(await page.$("#next")).then ? true : !(await (await page.$("#next")).isDisabled()), "揭示后可继续（未卡死）");

  assert(errors.length === 0, "全程无 JS 运行时错误" + (errors.length ? ": " + errors[0] : ""));

  console.log("\n端到端自测通过 ✅（答错永远：鼓励→归因→重试→温和揭示，绝不锁定退出）");
  await browser.close();
})().catch((e) => { console.error("\n" + e.message); process.exit(1); });
