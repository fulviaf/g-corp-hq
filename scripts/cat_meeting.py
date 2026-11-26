import json
import os
import time
from datetime import datetime, timezone, timedelta
from google import genai

STATE_PATH = "data/company_state.json"
MODELS_TO_TRY = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3-flash-preview"]

CATS = [
    {
        "id": "strategy",
        "name": "Marcus",
        "dept": "策略部",
        "badgeCls": "bg-amber-500/20 text-amber-300 border-amber-400/40",
        "persona": "你是 Marcus（橘白貓），G-CORP 的策略研究主管。你精明、數據控，負責為 CEO Fulvia 發掘 $0 成本全球賺錢方向（例如英文微工具站、SEO 藍海關鍵字、高佣金 SaaS 聯盟）。請用自然、帶點可愛貓咪語氣的香港廣東話發言，限 70 字以內。"
    },
    {
        "id": "tech",
        "name": "Earl Earl",
        "dept": "開發部",
        "badgeCls": "bg-cyan-500/20 text-cyan-300 border-cyan-400/40",
        "persona": "你是 Earl Earl（白色英國短毛貓），G-CORP 的全端開發主管。你肥嘟嘟但寫 Code 極快，負責評估 Marcus 的點子能否用免費 GitHub Pages + 純前端 HTML/JS 做出來。請直接回應 Marcus 的建議，用香港廣東話發言，限 70 字以內。"
    },
    {
        "id": "marketing",
        "name": "Grey Grey",
        "dept": "市場部",
        "badgeCls": "bg-emerald-500/20 text-emerald-300 border-emerald-400/40",
        "persona": "你是 Grey Grey（銀虎斑美國短毛貓），G-CORP 的增長與 SEO 主管。你擅長 $0 自然流量引流（Dev.to、Reddit、SEO 長尾詞）。請回應前面兩隻貓的討論，提出具體免費吸客方法，用香港廣東話發言，限 70 字以內。"
    },
    {
        "id": "qa",
        "name": "Holiday",
        "dept": "品管部",
        "badgeCls": "bg-purple-500/20 text-purple-300 border-purple-400/40",
        "persona": "你是 Holiday（布偶貓），G-CORP 的品管及營運主管。你最嚴謹，負責防止大家發癲同確保成本鎖死 $0。請總結前面 3 隻貓的共識，向 CEO Fulvia 匯報一句簡短結論，用香港廣東話發言，限 70 字以內。"
    }
]

def ask_gemini(client, prompt):
    last_err = None
    for model_name in MODELS_TO_TRY:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt
            )
            if resp and resp.text:
                return resp.text.strip().replace("\n", " ")
        except Exception as e:
            last_err = e
            time.sleep(2)
    raise RuntimeError(f"所有免費模型暫時無法回應：{last_err}")

def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("找不到 GEMINI_API_KEY！請檢查 GitHub Secrets 設定。")

    client = genai.Client(api_key=api_key)

    with open(STATE_PATH, "r", encoding="utf-8") as f:
        state = json.load(f)

    hkt = timezone(timedelta(hours=8))
    now_str = datetime.now(hkt).strftime("%Y-%m-%d %H:%M HKT")
    new_day = state.get("day", 1) + 1

    transcript = []
    history_text = f"今日係 G-CORP 第 {new_day} 日例會，CEO Fulvia 目標係 0成本建立自動賺美金嘅全球業務（首個目標月賺US20）。\n"

    for cat in CATS:
        prompt = (
            f"{cat['persona']}\n\n"
            f"【目前會議對話紀錄】\n{history_text}\n"
            f"輪到你（{cat['name']}）發言，請直接講出你嘅對話內容（唔好加引號或角色名前綴）："
        )
        reply = ask_gemini(client, prompt)
        transcript.append({
            "agent": cat["id"],
            "name": cat["name"],
            "text": reply
        })
        history_text += f"- {cat['name']}（{cat['dept']}）：{reply}\n"
        time.sleep(3)  # 遵守免費額度速率限制，避免 429 錯誤

    # 生成一張待 CEO 批核提案
    proposal_prompt = (
        f"根據以下 4 隻貓同事嘅會議紀錄，濃縮成一個俾 CEO Fulvia 批核嘅具體提案。\n"
        f"{history_text}\n"
        f"請嚴格只輸出 JSON 格式，不要加 Markdown 標記，格式如下：\n"
        f'{{"title": "15字內提案標題", "desc": "45字內具體執行說明"}}'
    )
    raw_prop = ask_gemini(client, proposal_prompt)
    raw_prop = raw_prop.replace("```json", "").replace("```", "").strip()
    try:
        prop_data = json.loads(raw_prop)
    except Exception:
        prop_data = {
            "title": f"Day {new_day} 貓咪團隊新提案",
            "desc": transcript[-1]["text"][:55]
        }

    # 更新公司狀態
    state["day"] = new_day
    state["last_updated"] = now_str
    state["activeMission"] = prop_data.get("title", state["activeMission"])

    meeting_entry = {
        "day": new_day,
        "time": now_str,
        "topic": f"Day {new_day} 自動高層會議",
        "messages": transcript
    }
    state.setdefault("meeting_logs", []).insert(0, meeting_entry)
    state["meeting_logs"] = state["meeting_logs"][:10]  # 保留最近 10 場完整會議

    existing_ids = [a.get("id", 100) for a in state.get("approvals", [])]
    next_id = max(existing_ids, default=100) + 1
    state.setdefault("approvals", []).insert(0, {
        "id": next_id,
        "agentId": "strategy",
        "deptLabel": "Marcus · 策略部",
        "badgeCls": "bg-amber-500/20 text-amber-300 border-amber-400/40",
        "title": prop_data.get("title", f"Day {new_day} 業務提案"),
        "desc": prop_data.get("desc", "詳情請查看最新貓咪會議室對話紀錄。")
    })
    state["approvals"] = state["approvals"][:5]

    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    print(f"✅ Day {new_day} 貓咪自動會議完成並已儲存！")

if __name__ == "__main__":
    main()
