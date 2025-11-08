# Run locally once to print a refresh_token for Gmail + Sheets APIs
# Usage: python scripts/get_refresh_token.py

import json
import os
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/gmail.send"
]

def main():
    path = os.path.join("scripts", "client_secret.json")
    if not os.path.exists(path):
        raise FileNotFoundError("Place your downloaded OAuth client as scripts/client_secret.json")
    flow = InstalledAppFlow.from_client_secrets_file(path, SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline", include_granted_scopes="true")
    # creds.refresh_token is what we need for Cloud
    print("\n=== Copy these into Streamlit Secrets ===\n")
    print("CLIENT_ID =", creds.client_id)
    print("CLIENT_SECRET =", creds.client_secret)
    print("REFRESH_TOKEN =", creds.refresh_token)
    print("TOKEN_URI =", "https://oauth2.googleapis.com/token")
    print("\n(Keep them private.)\n")

if __name__ == "__main__":
    main()
