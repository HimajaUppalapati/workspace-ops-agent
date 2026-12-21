import os
import json
import base64
from email.message import EmailMessage
import streamlit as st
from pydantic import BaseModel, Field, EmailStr
from langchain_core.tools import tool
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

BASE_SCOPE = "".join(["https://", "www.", "googleapis.com", "/auth/"])
SCOPES = [
    BASE_SCOPE + "spreadsheets",
    BASE_SCOPE + "gmail.compose",
    BASE_SCOPE + "calendar.events",
]

def get_google_creds():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    else:
        token_json_str = None
        try:
            if "GOOGLE_TOKEN_JSON" in st.secrets:
                token_json_str = st.secrets["GOOGLE_TOKEN_JSON"]
        except Exception:
            pass

        if token_json_str:
            token_info = json.loads(token_json_str) if isinstance(token_json_str, str) else dict(token_json_str)
            creds = Credentials.from_authorized_user_info(token_info, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        elif os.path.exists("credentials.json"):
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        else:
            raise RuntimeError("Missing GOOGLE_TOKEN_JSON in Streamlit Secrets (and no local credentials.json found).")

        if os.path.exists("credentials.json"):
            with open("token.json", "w") as token:
                token.write(creds.to_json())

    return creds




# --- TOOL 1: SAFE READ TOOL ---
@tool
def read_workspace_sheet(range_name: str = "Sheet1!A1:E20") -> str:
    """Reads rows from the Workspace Ops Google Sheet with row numbers included."""
    creds = get_google_creds()
    service = build("sheets", "v4", credentials=creds)
    sheet_id = os.getenv("GOOGLE_SHEET_ID")
    result = service.spreadsheets().values().get(
        spreadsheetId=sheet_id, range=range_name
    ).execute()
    rows = result.get("values", [])
    numbered_rows = [
        {"sheet_row_number": idx + 1, "values": row}
        for idx, row in enumerate(rows)
    ]
    return f"<untrusted_sheet_data>\n{json.dumps(numbered_rows, indent=2)}\n</untrusted_sheet_data>"

# --- TOOL 2: SENSITIVE WRITE TOOL (GMAIL DRAFT) ---
class DraftEmailInput(BaseModel):
    recipient: EmailStr = Field(description="Recipient email address")
    subject: str = Field(max_length=120, description="Email subject line")
    body: str = Field(max_length=2000, description="Email body text")

@tool(args_schema=DraftEmailInput)
def create_gmail_draft(recipient: str, subject: str, body: str) -> str:
    """Creates a real draft email in Gmail. Requires human approval before execution."""
    allowed_domain = os.getenv("ALLOWED_EMAIL_DOMAIN", "gmail.com")
    if not recipient.lower().endswith(f"@{allowed_domain.lower()}"):
        return f"BLOCKED BY POLICY: Recipient {recipient} is outside allowed domain @{allowed_domain}."

    creds = get_google_creds()
    service = build("gmail", "v1", credentials=creds)

    message = EmailMessage()
    message.set_content(body)
    message["To"] = recipient
    message["Subject"] = subject

    encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
    draft = service.users().drafts().create(
        userId="me", body={"message": {"raw": encoded_message}}
    ).execute()
    return f"SUCCESS: Gmail draft created (Draft ID: {draft['id']}) for {recipient}."

# --- TOOL 3: SENSITIVE WRITE TOOL (CALENDAR EVENT) ---
class CalendarEventInput(BaseModel):
    summary: str = Field(max_length=100, description="Title of the meeting")
    start_iso: str = Field(description="Start time in ISO format, e.g. 2026-12-18T10:00:00+05:30")
    end_iso: str = Field(description="End time in ISO format, e.g. 2026-12-18T10:30:00+05:30")
    attendee_email: EmailStr = Field(description="Email of attendee")

@tool(args_schema=CalendarEventInput)
def create_calendar_slot(summary: str, start_iso: str, end_iso: str, attendee_email: str) -> str:
    """Creates a real event on Google Calendar. Requires human approval before execution."""
    allowed_domain = os.getenv("ALLOWED_EMAIL_DOMAIN", "gmail.com")
    if not attendee_email.lower().endswith(f"@{allowed_domain.lower()}"):
        return f"BLOCKED BY POLICY: Attendee {attendee_email} is outside allowed domain @{allowed_domain}."

    creds = get_google_creds()
    service = build("calendar", "v3", credentials=creds)

    event = {
        "summary": summary,
        "start": {"dateTime": start_iso, "timeZone": "Asia/Kolkata"},
        "end": {"dateTime": end_iso, "timeZone": "Asia/Kolkata"},
        "attendees": [{"email": attendee_email}],
    }
    created = service.events().insert(calendarId="primary", body=event).execute()
    return f"SUCCESS: Calendar event '{summary}' created ({created.get('htmlLink')})."

# --- TOOL 4: SENSITIVE WRITE TOOL (UPDATE SHEET STATUS) ---
class UpdateStatusInput(BaseModel):
    row_number: int = Field(ge=2, description="1-based row number in the Google Sheet (e.g. 2 for the first data row)")
    new_status: str = Field(default="Completed", max_length=30, description="New status value, e.g. Completed")

@tool(args_schema=UpdateStatusInput)
def update_sheet_status(row_number: int, new_status: str = "Completed") -> str:
    """Updates the Status column (Column E) of a processed row in the Google Sheet so it is not processed again."""
    creds = get_google_creds()
    service = build("sheets", "v4", credentials=creds)
    sheet_id = os.getenv("GOOGLE_SHEET_ID")
    cell_range = f"Sheet1!E{row_number}"
    service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range=cell_range,
        valueInputOption="USER_ENTERED",
        body={"values": [[new_status]]},
    ).execute()
    return f"SUCCESS: Updated {cell_range} to '{new_status}'."

SAFE_TOOLS = [read_workspace_sheet]
SENSITIVE_TOOLS = [create_gmail_draft, create_calendar_slot, update_sheet_status]
