"""自测：学习教练 Agent 的 think→act→observe 循环 + 工具调用 + 反思。
运行：python tests/test_coach_agent.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.tutor.coach_agent import CoachAgent


# ---- 假依赖：可控评估器/检索器，让测试确定性 ----
class FakeGrade:
    def __init__(self, score, level, missing): self.score, self.level, self.missing, self.rationale = score, level, missing, ""

class FakeEvaluator:
    def __init__(self, score, level, missing): self._g = FakeGrade(score, level, missing)
    def grade(self, concept, answer, ctx): return self._g

class FakeHit:
    class C:
        course = "Claude Platform 101"; heading = "Messages API"; text = "messages 数组就是对话状态的载体。"
    chunk = C(); score = 0.7

class FakeRetriever:
    def search(self, q, k=3): return [FakeHit()]


passed = 0
def check(name, cond):
    global passed
    assert cond, "FAIL: " + name
    print("  ✓ " + name); passed += 1

print("coach-agent 自测：")

# 场景 1：未达标 → agent 应走完 评分→检索→补充→收尾 的完整循环
a = CoachAgent(retriever=FakeRetriever(), evaluator=FakeEvaluator(55, "C", ["messages 是状态"]))
r = a.run("Messages API 与状态", "不知道")
actions = [s["action"] for s in r["steps"]]
check("未达标：循环调用了多个工具(不是单次)", len(actions) >= 3)
check("#2 工具调用：包含 grade_answer / search_knowledge / make_supplement",
      set(["grade_answer", "search_knowledge", "make_supplement"]).issubset(set(actions)))
check("#3 循环：以 finish 收尾", actions[-1] == "finish")
check("离线时 driver 标记正确", r["driver"] == "offline-planner")
check("终点产出补充材料", r["outcome"] == "remediation_ready")

# 场景 2：达标 → 应尽快收尾（评分→finish）
a2 = CoachAgent(retriever=FakeRetriever(), evaluator=FakeEvaluator(95, "A", []))
r2 = a2.run("Messages API", "messages 数组就是对话状态，append 回去 Claude 才记得。")
check("达标：短路收尾(mastered)", r2["outcome"] == "mastered" and r2["final_level"] == "A")

# 场景 3：#4 反思 —— 答案有实质推理却被判 C，反思应上调为 B
a3 = CoachAgent(retriever=FakeRetriever(), evaluator=FakeEvaluator(50, "C", ["gap"]))
r3 = a3.run("梯度下降", "因为损失函数是往下走的，所以每一步沿梯度反方向更新，导致最后收敛到最低点。")
grade_step = next(s for s in r3["steps"] if s["action"] == "grade_answer")
check("#4 反思：对评分做了自检(reflection 非空)", grade_step["reflection"])
check("#4 反思：把过严的 C 上调为 B", grade_step["observation"]["level"] == "B")

# 场景 4：反思收紧 —— 答案过短却被判 A，应下调
a4 = CoachAgent(retriever=FakeRetriever(), evaluator=FakeEvaluator(95, "A", []))
r4 = a4.run("概念", "对")
gs4 = next(s for s in r4["steps"] if s["action"] == "grade_answer")
check("#4 反思：把过短的 A 下调为 C", gs4["observation"]["level"] == "C")

print(f"\n全部通过：{passed}/8 ✅")
