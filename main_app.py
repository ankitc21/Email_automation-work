import streamlit as st
import pandas as pd
from google_utils import (
    read_sheet, overwrite_sheet,
    send_email, append_log_row, now_str
)

# -------- SETTINGS from Streamlit Secrets --------
SPREADSHEET_ID = st.secrets["SPREADSHEET_ID"]
FIRST_SHEET     = st.secrets.get("FIRST_SHEET", "First Email")
SECOND_SHEET    = st.secrets.get("SECOND_SHEET", "Second Email")
LOGS_SHEET      = st.secrets.get("LOGS_SHEET", "Logs")
DEFAULT_BCC     = st.secrets.get("BCC_EMAIL", None)

st.set_page_config("UpMentorX Email Control Center", layout="wide")
st.title("📨 UpMentorX Mentor Email Automation — Cloud Build")

st.caption("Reads Google Sheets, sends via Gmail API, logs to a Logs sheet — all from Streamlit Cloud.")

# --------- UTILITIES ---------

def load_template(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def to_dataframe(rows: list[dict], headers: list) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=headers)
    return pd.DataFrame(rows, columns=headers)

def df_to_rows(df: pd.DataFrame, headers: list) -> list[list]:
    # convert DataFrame to list-of-lists following headers order
    df2 = df.copy()
    # ensure all headers exist as columns
    for h in headers:
        if h not in df2.columns:
            df2[h] = ""
    return df2[headers].fillna("").astype(str).values.tolist()

def filter_first_email(df: pd.DataFrame) -> pd.DataFrame:
    # Email 1 not empty AND First Mail date empty
    cond = df["Email 1"].astype(str).str.strip().ne("") & df["First Mail date"].astype(str).str.strip().eq("")
    return df[cond].reset_index(drop=True)

def filter_second_email(df: pd.DataFrame) -> pd.DataFrame:
    # Email 1 not empty AND Approved/Not approved == 'y' AND Second Mail date empty
    cond = (
        df["Email 1"].astype(str).str.strip().ne("") &
        df["Approved/Not approved"].astype(str).str.lower().eq("y") &
        df["Second Mail date"].astype(str).str.strip().eq("")
    )
    return df[cond].reset_index(drop=True)

def log(spreadsheet_id, batch_type, email, status, details=""):
    append_log_row(spreadsheet_id, LOGS_SHEET, [now_str(), batch_type, email, status, details])

# --------- SENDER CORE ---------

def send_batch(df_full: pd.DataFrame, headers: list, sheet_name: str,
               candidates: pd.DataFrame, selected_emails: list[str],
               batch_type: str, template_path: str, subject: str):
    """
    Updates df_full in-memory and writes back to Google Sheets at the end.
    """
    if not selected_emails:
        st.warning("No recipients selected.")
        return

    html_template = load_template(template_path)
    prog = st.progress(0)
    status_area = st.empty()
    total = len(selected_emails)
    sent = 0

    # We write back once after sending to minimize API calls
    for idx, email in enumerate(selected_emails, start=1):
        # find row index in df_full where Email 1 == email
        matches = df_full.index[df_full["Email 1"] == email].tolist()
        if not matches:
            log(SPREADSHEET_ID, batch_type, email, "❌ FAILED", "Email not found in sheet after preview")
            status_area.error(f"❌ {email}: not found in main sheet anymore.")
            prog.progress(idx / total)
            continue

        rix = matches[0]
        name = df_full.at[rix, "Mentor Name"] if "Mentor Name" in df_full.columns else "Mentor"
        try:
            html = html_template.replace("{{name}}", str(name))
            send_email(email, subject, html, bcc=DEFAULT_BCC)

            date_col = "First Mail date" if batch_type == "First" else "Second Mail date"
            df_full.at[rix, date_col] = now_str()
            df_full.at[rix, "Follow up"] = "SENT"

            sent += 1
            log(SPREADSHEET_ID, batch_type, email, "✅ SENT", "")
            status_area.write(f"✅ Sent to {email}")
        except Exception as e:
            log(SPREADSHEET_ID, batch_type, email, "❌ FAILED", str(e))
            status_area.error(f"❌ Failed: {email} — {e}")

        prog.progress(idx / total)

    # Write back to Google Sheets
    rows_out = df_to_rows(df_full, headers)
    overwrite_sheet(SPREADSHEET_ID, sheet_name, headers, rows_out)

    st.success(f"🎉 {batch_type} emails sent: {sent}/{total}")

# ---------- UI TABS ----------

tab1, tab2, tab3 = st.tabs(["🚀 First Email", "🔥 Second Email", "📊 Logs"])

with tab1:
    st.subheader("First Email — Preview & Send")
    rows, headers = read_sheet(SPREADSHEET_ID, FIRST_SHEET)
    df = to_dataframe(rows, headers)
    if df.empty:
        st.info("No data found in First Email sheet.")
    else:
        # ensure required columns exist
        for col in ["Email 1", "First Mail date", "Follow up", "Mentor Name"]:
            if col not in df.columns:
                df[col] = ""

        cand = filter_first_email(df)
        st.write(f"Eligible: **{len(cand)}**")
        if len(cand) > 0:
            cand = cand[["Mentor Name", "Email 1", "Domain", "Current Role/Company"] if "Domain" in cand.columns and "Current Role/Company" in cand.columns else ["Mentor Name", "Email 1"]].copy()
            cand["Select"] = True
            edited = st.data_editor(cand, hide_index=True, use_container_width=True)
            selected = edited.loc[edited["Select"], "Email 1"].tolist()

            if st.button("📤 Send Selected First Emails"):
                send_batch(df, headers, FIRST_SHEET, cand, selected, "First",
                           "email_templates/first_email.html",
                           "Welcome to UpMentor-X")

with tab2:
    st.subheader("Second Email — Preview & Send")
    rows2, headers2 = read_sheet(SPREADSHEET_ID, SECOND_SHEET)
    df2 = to_dataframe(rows2, headers2)
    if df2.empty:
        st.info("No data found in Second Email sheet.")
    else:
        for col in ["Email 1", "Second Mail date", "Follow up", "Mentor Name", "Approved/Not approved"]:
            if col not in df2.columns:
                df2[col] = ""

        cand2 = filter_second_email(df2)
        st.write(f"Eligible: **{len(cand2)}**")
        if len(cand2) > 0:
            cols = ["Mentor Name", "Email 1", "Approved/Not approved"]
            existing = [c for c in cols if c in cand2.columns]
            cand2 = cand2[existing].copy()
            cand2["Select"] = True
            edited2 = st.data_editor(cand2, hide_index=True, use_container_width=True)
            selected2 = edited2.loc[edited2["Select"], "Email 1"].tolist()

            if st.button("📤 Send Selected Second Emails"):
                send_batch(df2, headers2, SECOND_SHEET, cand2, selected2, "Second",
                           "email_templates/second_email.html",
                           "Next Steps with UpMentor-X")

with tab3:
    st.subheader("Logs (last 50)")
    try:
        log_rows, log_headers = read_sheet(SPREADSHEET_ID, LOGS_SHEET)
        log_df = to_dataframe(log_rows, log_headers)
        if log_df.empty:
            st.info("No logs yet.")
        else:
            st.dataframe(log_df.tail(50), use_container_width=True)
            st.download_button("⬇️ Download all logs (CSV)",
                               data=log_df.to_csv(index=False),
                               file_name="upmentorx_logs.csv",
                               mime="text/csv")
    except Exception as e:
        st.error(f"Could not load logs: {e}")
