# UpMentorX Email System — Streamlit Cloud Build

Automates mentor outreach (First/Second email) using Google Sheets + Gmail API with a Streamlit UI:
- Preview & confirm recipients
- Batch send with progress
- Logs appended to a `Logs` sheet

## 1) Local one-time setup to get REFRESH_TOKEN

1. Create OAuth Client (Desktop) in Google Cloud for Gmail+Sheets.
2. Save as `scripts/client_secret.json`.
3. Run:

```bash
python scripts/get_refresh_token.py
=======


