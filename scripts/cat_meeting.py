import json
import os
from datetime import datetime, timezone, timedelta
from google import genai

STATE_PATH = "data/company_state.json"

# 2026 年免費額度正式模型（Flash-Lite 每日免費額度最闊綽）
MODELS_TO_TRY = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
]

TOPICS = [
    "發掘 3 個 $0 成本、歐美 Freelancer 最急需嘅英文免費微工具點子",
    "討論點樣唔使落廣告，靠 SEO 同 Dev.to 免費引流去我哋嘅工具站",
    "檢討我哋現時變現策略（PartnerStack SaaS 分潤 vs Ko-fi 打賞），點樣最快賺到首個 US$20",
    "為 2027 新年旺季構思 1 個低競爭高流量嘅 ADHD / 理財免費計算機",
]


def ask_gemini(client, prompt: str) -> str:
    errors = []
    for model_name in MODELS_TO_TRY:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            if resp and resp.text:
                print(f"✅ 成功使用模型：{model_name}")
                return resp.text.strip()
        except Exception as e:
            print(f"⚠️ 模型 {model_name} 暫時失敗：{e}")
            errors.append(f"{model_name}: {e}")
    raise RuntimeError("所有免費模型暫時無法回應：\n" + "\n".join(errors))


def main():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("搵唔到 GEMINI_API_KEY！請檢查 GitHub Secrets 設定。")

    # 明確指定 v1beta 介面，確保所有 3.5 / 3.8 Flash 模型穩定可用
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})

    with open(STATE_PATH, "r", encoding="utf-8") as f:
        state = json.load(f)

    state["day"] = state.get("day", 0) + 1
    hk_tz = timezone(timedelta(hours=8))
    now_str = datetime.now(hk_tz).strftime("%Y-%m-%d %H:%M HKT")
    topic = TOPICS[(state["day"] - 1) % len(TOPICS)]

    # 一次過完成「4 隻貓輪流接力討論 ＋ 1 張 CEO 批核單」，每日只消耗 1 次免費額度
    prompt = f"""你是 G-CORP 的 4 隻 AI 貓咪高層團隊，老闆是 CEO Fulvia，公司堅持 $0 額外成本建立全球自動化賺錢業務。

今日係 Day {state['day']} 每日自動早會，會議主題：「{topic}」。

請模擬 4 隻貓依序互相接力討論（後一隻要自然回應前一隻嘅意見），全部使用地道親切的香港廣東話，每隻貓發言限 65 字以內：
1. strategy (Marcus，橘白貓，策略研究主管：數據控、搵藍海市場與高佣金方向)
2. tech (Earl Earl，白色英短，全端開發主管：評估免費 GitHub Pages / 純前端網頁工具開發方案)
3. marketing (Grey Grey，美短，增長與 SEO 主管：提出 $0 自然流量、SEO、Dev.to 或社群引流方法)
4. qa (Holiday，布偶貓，品管及營運主管：嚴謹把關風險、鎖死 $0 成本並作總結)

最後，再根據呢場會議生成 1 張要交俾 CEO Fulvia 批核嘅行動方案。

請嚴格只輸出以下 JSON 格式（唔好加任何額外文字）：
{{
  "messages": [
    {{"agent": "strategy", "name": "Marcus", "text": "..."}},
    {{"agent": "tech", "name": "Earl Earl", "text": "..."}},
    {{"agent": "marketing", "name": "Grey Grey", "text": "..."}},
    {{"agent": "qa", "name": "Holiday", "text": "..."}}
  ],
  "approval": {{
    "agentId": "strategy",
    "deptLabel": "Marcus · 策略部",
    "title": "16字以內精簡提案標題",
    "desc": "45字以內具體 $0 執行說明"
  }}
}}"""

    raw = ask_gemini(client, prompt)
    cleaned = raw.replace("```json", "").replace("```", "").strip()
    start_idx = cleaned.find("{")
    end_idx = cleaned.rfind("}")
    if start_idx != -1 and end_idx != -1:
        cleaned = cleaned[start_idx : end_idx + 1]
    result = json.loads(cleaned)

    messages = result.get("messages", [])
    proposal = result.get("approval", {})

    badge_map = {
        "strategy": "bg-amber-500/20 text-amber-300 border-amber-400/40",
        "tech": "bg-cyan-500/20 text-cyan-300 border-cyan-400/40",
        "marketing": "bg-emerald-500/20 text-emerald-300 border-emerald-400/40",
        "qa": "bg-purple-500/20 text-purple-300 border-purple-400/40",
    }
    agent_id = proposal.get("agentId", "strategy")
    if agent_id not in badge_map:
        agent_id = "strategy"

    existing_ids = [a.get("id", 100) for a in state.get("approvals", [])]
    next_id = max(existing_ids, default=100) + 1
    new_approval = {
        "id": next_id,
        "agentId": agent_id,
        "deptLabel": proposal.get("deptLabel", "Marcus · 策略部"),
        "badgeCls": badge_map[agent_id],
        "title": proposal.get("title", f"Day {state['day']} 團隊提案"),
        "desc": proposal.get("desc", "4 隻貓同事開會擬定嘅最新 $0 執行方案，請 CEO 批核。"),
    }

    # 更新狀態檔（保留最近 10 場會議與最新 5 張批核單）
    state["last_updated"] = now_str
    state["activeMission"] = new_approval["title"]

    # 自動實數 tools/ 資料夾內真正已上線嘅微工具 .html 檔案數量（拒絕假數）
    tools_dir = "tools"
    if os.path.isdir(tools_dir):
        real_tools_count = len([f for f in os.listdir(tools_dir) if f.endswith(".html")])
    else:
        real_tools_count = 0
    state["toolsCount"] = real_tools_count

    # 確保訪客與收益維持真實紀錄（未對接統計前誠實保持 0）
    real_visitors = int(state.get("visitors", 0))
    state["visitors"] = real_visitors
    spark = state.get("sparkData", [0, 0, 0, 0, 0, 0, 0])
    spark = (spark + [real_visitors])[-7:]
    state["sparkData"] = spark

    state.setdefault("meeting_logs", []).insert(
        0,
        {
            "day": state["day"],
            "time": now_str,
            "topic": topic,
            "messages": messages,
        },
    )
    state["meeting_logs"] = state["meeting_logs"][:10]

    state.setdefault("approvals", []).insert(0, new_approval)
    state["approvals"] = state["approvals"][:5]

    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    print(f"✅ Day {state['day']} 貓咪會議完成！新提案：#{next_id} {new_approval['title']}")


if __name__ == "__main__":
    main()
