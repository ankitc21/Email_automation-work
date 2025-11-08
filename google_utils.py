import base64
import streamlit as st
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from datetime import datetime

# Build OAuth credentials purely from Streamlit secrets
def _google_creds():
    required = ["CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN", "TOKEN_URI"]
    missing = [k for k in required if k not in st.secrets]
    if missing:
        raise RuntimeError(f"Missing secrets: {missing}. Set in Streamlit Cloud → Settings → Secrets.")

    return Credentials(
        token=None,  # will be fetched via refresh token
        refresh_token=st.secrets["REFRESH_TOKEN"],
        token_uri=st.secrets["TOKEN_URI"],
        client_id=st.secrets["CLIENT_ID"],
        client_secret=st.secrets["CLIENT_SECRET"],
        scopes=[
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/gmail.send",
        ],
    )

def sheets_service():
    creds = _google_creds()
    return build("sheets", "v4", credentials=creds, cache_discovery=False)

def gmail_service():
    creds = _google_creds()
    return build("gmail", "v1", credentials=creds, cache_discovery=False)

# ------------- SHEETS HELPERS -------------

def read_sheet(spreadsheet_id: str, sheet_name: str):
    """
    Returns rows as list-of-dicts. First row is header.
    """
    svc = sheets_service()
    rng = f"{sheet_name}"
    res = svc.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range=rng).execute()
    values = res.get("values", [])
    if not values:
        return []
    headers = values[0]
    rows = []
    for row in values[1:]:
        row_dict = {headers[i]: (row[i] if i < len(row) else "") for i in range(len(headers))}
        rows.append(row_dict)
    return rows, headers

def overwrite_sheet(spreadsheet_id: str, sheet_name: str, headers: list, rows: list):
    """
    Overwrites the given sheet with headers + rows (list of lists ordered by headers).
    """
    svc = sheets_service()
    body = {"values": [headers] + rows}
    svc.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=sheet_name,
        valueInputOption="RAW",
        body=body,
    ).execute()

def append_log_row(spreadsheet_id: str, logs_sheet: str, log_row: list):
    """
    Append a single log row: [timestamp, batch_type, email, status, details]
    """
    svc = sheets_service()
    svc.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range=f"{logs_sheet}!A:E",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [log_row]},
    ).execute()

# ------------- GMAIL HELPERS -------------

def send_email(to: str, subject: str, html: str, bcc: str | None = None):
    """
    Sends an HTML email via Gmail API using RFC822 raw message.
    """
    svc = gmail_service()
    headers = [
        f"To: {to}",
        f"Subject: {subject}",
        "Content-Type: text/html; charset=utf-8",
    ]
    if bcc:
        headers.insert(1, f"Bcc: {bcc}")
    raw_msg = "\r\n".join(headers) + "\r\n\r\n" + html
    encoded = base64.urlsafe_b64encode(raw_msg.encode("utf-8")).decode("utf-8")
    svc.users().messages().send(userId="me", body={"raw": encoded}).execute()

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
