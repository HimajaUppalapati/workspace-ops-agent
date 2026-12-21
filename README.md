# 🛡️ Tool-Using Agent for Workspace Ops

An AI-powered Workspace Operations agent built with **LangGraph**, **Groq (`openai/gpt-oss-120b`)**, **Google Workspace APIs**, and **Streamlit**. It reads pending tasks from Google Sheets, prepares Gmail drafts, schedules Google Calendar slots, and enforces a **mandatory human-in-the-loop (HITL) approval gate** before any write action executes.

🎥 **2-Minute Demo Video:** [Paste your Google Drive or YouTube Unlisted link here]

## 🔒 Threat Model & Defenses
- **Indirect Prompt Injection:** External sheet data is wrapped inside `<untrusted_sheet_data>` XML delimiters and treated strictly as passive data.
- **Approval Bypass Prevention:** LangGraph compiles with `interrupt_before=["sensitive_tools"]`, halting execution until a human clicks **Approve & Execute**.
- **Domain Allowlist & Pydantic Validation:** Enforces `EmailStr`, field length limits, and `ALLOWED_EMAIL_DOMAIN` in Python before calling Google APIs.
- **Audit Logging:** Every approval and rejection is logged with timestamps to `audit_log.json`.

## 🤖 AI Tools Disclosure
- **AI Assistant Used:** Used an AI coding assistant to scaffold the LangGraph workflow, Streamlit UI styling, and README documentation.
- **Human Engineering:** Configured Google Cloud OAuth APIs, structured the Workspace Sheet, debugged model selection (`openai/gpt-oss-120b`), and tested real Gmail, Calendar, and prompt-injection flows end-to-end.
