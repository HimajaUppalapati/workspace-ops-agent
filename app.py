import os
import json
from datetime import datetime
import pandas as pd
import streamlit as st
from langchain_core.messages import HumanMessage, ToolMessage
from agent import graph

st.set_page_config(
    page_title="Workspace Ops AI Agent",
    page_icon="🛡️",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    [data-testid="stSidebar"] {display: none;}
    [data-testid="stToolbar"] {display: none;}
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stBottom"] {
        background-color: #FFEDD5 !important;
    }
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 860px;
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFFFF;
        border-radius: 0.6rem;
    }
    .hero-title {
        background: linear-gradient(90deg, #7C3AED 0%, #2563EB 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 2.2rem;
        font-weight: 800;
        margin-bottom: 0.2rem;
    }
    .status-pill {
        display: inline-block;
        background-color: #EFF6FF;
        color: #1D4ED8;
        border: 1px solid #93C5FD;
        padding: 0.3rem 0.85rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #7C3AED 0%, #6D28D9 100%);
        color: #FFFFFF;
        border: none;
        border-radius: 0.5rem;
        font-weight: 600;
    }
    div.stButton > button[kind="primary"]:hover {
        background: linear-gradient(90deg, #6D28D9 0%, #5B21B6 100%);
        color: #FFFFFF;
    }
    div.stButton > button[kind="secondary"] {
        background-color: #E2E8F0;
        color: #1E293B;
        border: 1px solid #2563EB;
        border-radius: 0.5rem;
        font-weight: 600;
    }
    div[data-testid="column"]:nth-of-type(2) div.stButton > button[kind="secondary"] {
        background-color: #FEE2E2;
        color: #B91C1C;
        border: 1px solid #DC2626;
    }
    div[data-testid="column"]:nth-of-type(2) div.stButton > button[kind="secondary"]:hover {
        background-color: #DC2626;
        color: #FFFFFF;
    }
    textarea, input, [data-testid="stChatInput"] textarea {
        background-color: #E2E8F0 !important;
        color: #0F172A !important;
        border: 1px solid #94A3B8 !important;
        border-radius: 0.5rem !important;
    }
    .approval-banner {
        background-color: #FEF2F2;
        border-left: 5px solid #DC2626;
        border-top: 1px solid #FECACA;
        border-right: 1px solid #FECACA;
        border-bottom: 1px solid #FECACA;
        color: #991B1B;
        padding: 0.85rem 1rem;
        border-radius: 0.5rem;
        font-weight: 600;
        margin-bottom: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "thread_id" not in st.session_state:
    st.session_state.thread_id = f"session-{datetime.now().strftime('%H%M%S')}"

config = {"configurable": {"thread_id": st.session_state.thread_id}}

def clean_text(text: str) -> str:
    return text.replace("\\n", "\n").strip() if text else ""

def log_audit(action: str, details: dict, status: str):
    target = details.get("recipient") or details.get("attendee_email") or (f"Row {details.get('row_number')}" if details.get("row_number") else "N/A")
    summary = details.get("subject") or details.get("summary") or (f"Status -> {details.get('new_status')}" if details.get("new_status") else "N/A")
    entry = {"Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "Action": action, "Target": target, "Summary": summary, "Status": status}
    with open("audit_log.json", "a") as f:
        f.write(json.dumps(entry) + "\n")

h1, h2 = st.columns([3, 1.4])
with h1:
    st.markdown("<div class='hero-title'>🛡️ Workspace Ops Agent</div>", unsafe_allow_html=True)
with h2:
    st.markdown("<div style='text-align:right; padding-top:0.8rem;'><span class='status-pill'>● HITL Guardrails Active</span></div>", unsafe_allow_html=True)

st.caption("Safely reads Google Sheets and enforces human approval before creating Gmail drafts, Calendar slots, or status updates.")

b1, b2, _ = st.columns([1.4, 1, 2])
quick_run = b1.button("▶ Process Pending Rows", type="primary", use_container_width=True)
if b2.button("🔄 New Session", use_container_width=True, help="Clears current chat and starts a fresh agent thread"):
    st.session_state.thread_id = f"session-{datetime.now().strftime('%H%M%S')}"
    st.rerun()

st.divider()

user_prompt = st.chat_input("Ask the agent (e.g., Read the workspace sheet and schedule pending tasks)")
if quick_run:
    user_prompt = "Read the workspace sheet, prepare drafts and calendar slots for pending rows, and mark them Completed."

if user_prompt:
    with st.spinner("Reading Google Sheet & preparing actions..."):
        graph.invoke({"messages": [HumanMessage(content=user_prompt)]}, config=config)
    st.rerun()

state = graph.get_state(config)

if state.values and "messages" in state.values:
    for msg in state.values["messages"]:
        if msg.type == "human":
            with st.chat_message("user", avatar="👤"):
                st.markdown(msg.content)
        elif msg.type == "ai" and msg.content:
            with st.chat_message("assistant", avatar="🤖"):
                st.markdown(msg.content)

if state.next and "sensitive_tools" in state.next:
    last_msg = state.values["messages"][-1]
    sensitive_names = {"create_gmail_draft", "create_calendar_slot", "update_sheet_status"}
    completed_count = sum(1 for m in state.values["messages"][:-1] if getattr(m, "tool_calls", None) for tc in m.tool_calls if tc["name"] in sensitive_names)

    st.markdown("<div class='approval-banner'>⚠️ Human Approval Required Before Executing External Write Action</div>", unsafe_allow_html=True)

    for idx, tc in enumerate(last_msg.tool_calls, start=completed_count + 1):
        args = tc["args"]
        tool_name = tc["name"]
        with st.container(border=True):
            if tool_name == "create_gmail_draft":
                st.markdown(f"**:violet[✉️ Action #{idx}: Create Gmail Draft]**")
                st.markdown(f"**:blue[Recipient:]** {args.get('recipient')}")
                st.markdown(f"**:blue[Subject:]** {args.get('subject')}")
                st.text_area("Email Message Preview", value=clean_text(args.get("body", "")), height=115, disabled=True, key=f"body_{idx}_{tc['id']}")
            elif tool_name == "create_calendar_slot":
                st.markdown(f"**:blue[📅 Action #{idx}: Schedule Google Calendar Slot]**")
                st.markdown(f"**:violet[Meeting Title:]** {args.get('summary')}")
                st.markdown(f"**:violet[Attendee:]** {args.get('attendee_email')}")
                st.markdown(f"**:blue[Scheduled Time (IST):]** {args.get('start_iso')} to {args.get('end_iso')}")
            elif tool_name == "update_sheet_status":
                st.markdown(f"**:violet[📊 Action #{idx}: Update Google Sheet Status]**")
                st.markdown(f"**:blue[Target Cell:]** Row {args.get('row_number')}, Column E (Status)")
                st.markdown(f"**:blue[New Value:]** `{args.get('new_status', 'Completed')}`")
            else:
                st.markdown(f"**🔧 Action #{idx}: `{tool_name}`**")

            with st.expander("View Action Summary"):
                if tool_name == "create_gmail_draft":
                    st.write(f"The agent will save a Gmail draft addressed to **{args.get('recipient')}** with the subject **\"{args.get('subject')}\"**.")
                elif tool_name == "create_calendar_slot":
                    st.write(f"The agent will create a Google Calendar event titled **\"{args.get('summary')}\"** for **{args.get('attendee_email')}** from **{args.get('start_iso')}** to **{args.get('end_iso')}**.")
                elif tool_name == "update_sheet_status":
                    st.write(f"The agent will update Row **{args.get('row_number')}** in your Google Sheet to **{args.get('new_status', 'Completed')}** so it will not be processed again.")

    c1, c2, _ = st.columns([1.2, 1.2, 2])
    if c1.button("✅ Approve & Execute", type="primary", use_container_width=True):
        for tc in last_msg.tool_calls:
            log_audit(tc["name"], tc["args"], "APPROVED")
        with st.spinner("Executing approved action..."):
            graph.invoke(None, config=config)
        st.rerun()

    if c2.button("❌ Reject Action", use_container_width=True):
        for tc in last_msg.tool_calls:
            log_audit(tc["name"], tc["args"], "REJECTED")
        reject_msgs = [ToolMessage(tool_call_id=tc["id"], content="Rejected by human operator.") for tc in last_msg.tool_calls]
        graph.update_state(config, {"messages": reject_msgs}, as_node="sensitive_tools")
        graph.invoke(None, config=config)
        st.rerun()

st.divider()
with st.expander("Audit Log", expanded=True):
    records = []
    if os.path.exists("audit_log.json"):
        with open("audit_log.json", "r") as f:
            records = [json.loads(line) for line in f if line.strip()]
    if records:
        normalized = []
        for r in records:
            if "Timestamp" in r:
                normalized.append(r)
            else:
                d = r.get("details", {})
                normalized.append({"Timestamp": r.get("timestamp", "")[:19].replace("T", " "), "Action": r.get("action", ""), "Target": d.get("recipient") or d.get("attendee_email") or "N/A", "Summary": d.get("subject") or d.get("summary") or "N/A", "Status": r.get("status", "")})
        st.dataframe(pd.DataFrame(normalized).iloc[::-1], use_container_width=True, hide_index=True)
    if not records:
        st.caption("No actions logged yet.")
