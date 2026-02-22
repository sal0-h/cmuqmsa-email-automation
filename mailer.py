#!/usr/bin/env python3
"""Send personalized HTML emails with inline images via Gmail API.

Reads config from config.json. See config.example.json and README.md for setup.
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import time
from pathlib import Path

from email.message import EmailMessage
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
CONFIG_PATH = Path(__file__).parent / "config.json"
DEFAULT_CONFIG = {
    "sender_email": "",
    "sender_name": "",
    "subject": "",
    "recipients_csv": "recipients.csv",
    "template_html": "template.html",
    "image_file": "banner.png",
    "image_cid": "banner_image",
    "name_column": "Cleaned_Full_Name",
    "email_column": "email",
    "test_rank_column": "Rank",
    "test_rank_value": "0",
    "delay_seconds": 1.5,
}


def load_config() -> dict:
    """Load config from config.json. Exits if missing."""
    if not CONFIG_PATH.exists():
        print("❌ config.json not found.")
        print("   Copy config.example.json to config.json and fill in your values.")
        raise SystemExit(1)
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = json.load(f)
    return {**DEFAULT_CONFIG, **cfg}


def get_gmail_service(credentials_path: str, token_path: str):
    """OAuth flow for Gmail API."""
    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                credentials_path, SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def render_html(html_template: str, **context) -> str:
    """Replace {{key}} placeholders. Keys can match CSV column names."""
    final = html_template
    for key, value in context.items():
        placeholder = f"{{{{{key}}}}}"
        if placeholder in final:
            final = final.replace(placeholder, str(value or ""))
    return final


def row_to_context(row: dict, name_col: str, email_col: str) -> dict:
    """Build placeholder context from CSV row. All columns become {{ColName}}.
    Also adds: name (from name_col), email (from email_col)."""
    ctx = {}
    for col, val in row.items():
        key = col.strip()
        if key:
            ctx[key] = (val or "").strip()
    ctx["name"] = ctx.get(name_col, "")
    ctx["email"] = ctx.get(email_col, "")
    return ctx


def create_embedded_message(
    to_email: str,
    subject: str,
    html_body: str,
    image_data: bytes,
    image_cid: str,
    sender_email: str,
    sender_name: str,
) -> dict:
    """Build raw message for Gmail API with HTML body and inline image."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{sender_name} <{sender_email}>" if sender_name else sender_email
    msg["To"] = to_email
    msg.set_content(html_body, subtype="html")
    msg.add_related(
        image_data,
        maintype="image",
        subtype="png",
        cid=f"<{image_cid}>",
    )
    return {"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Send personalized HTML emails via Gmail API."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Save previews, send ONLY to test recipients (config: test_rank_column/test_rank_value), print summary.",
    )
    parser.add_argument(
        "--preview",
        type=int,
        default=5,
        metavar="N",
        help="With --dry-run: save N sample HTML previews (default: 5).",
    )
    args = parser.parse_args()

    base = Path(__file__).parent
    cfg = load_config()

    credentials_path = base / "credentials.json"
    token_path = base / "token.json"
    if not credentials_path.exists():
        print("❌ credentials.json not found. See README.md for setup.")
        raise SystemExit(1)

    service = get_gmail_service(str(credentials_path), str(token_path))

    template_path = base / cfg["template_html"]
    if not template_path.exists():
        print(f"❌ Template not found: {template_path}")
        raise SystemExit(1)
    html_content = template_path.read_text(encoding="utf-8")

    image_path = base / cfg["image_file"]
    if not image_path.exists():
        print(f"❌ Image not found: {image_path}")
        raise SystemExit(1)
    image_data = image_path.read_bytes()
    print(f"✅ Loaded image '{cfg['image_file']}' ({len(image_data)} bytes).")

    csv_path = base / cfg["recipients_csv"]
    if not csv_path.exists():
        print(f"❌ Recipients CSV not found: {csv_path}")
        raise SystemExit(1)

    with open(csv_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("❌ No rows in recipients CSV.")
        raise SystemExit(1)

    name_col = cfg["name_column"]
    email_col = cfg["email_column"]
    test_col = cfg["test_rank_column"]
    test_val = cfg["test_rank_value"]
    subject = cfg["subject"]
    delay = cfg.get("delay_seconds", 1.5)

    if name_col not in rows[0] or email_col not in rows[0]:
        print(f"❌ CSV must have columns: {name_col}, {email_col}")
        raise SystemExit(1)

    # --- DRY RUN ---
    if args.dry_run:
        preview_dir = base / "dry_run_previews"
        preview_dir.mkdir(exist_ok=True)
        indices = set()
        for i, row in enumerate(rows):
            if i < args.preview:
                indices.add(i)
            if str(row.get(test_col, "")).strip() == str(test_val).strip():
                indices.add(i)
        indices.add(len(rows) - 1)

        for i in indices:
            if i >= len(rows):
                continue
            row = rows[i]
            ctx = row_to_context(row, name_col, email_col)
            preview_html = render_html(html_content, **ctx)
            preview_html = preview_html.replace(
                f'src="cid:{cfg["image_cid"]}"',
                f'src="{cfg["image_file"]}"',
                1,
            )
            safe_name = "".join(
                c if c.isalnum() or c in " -_" else "_" for c in (row.get(name_col) or "")
            )
            rank = row.get(test_col, "")
            filename = f"preview_{test_col}{rank}_{safe_name}.html"
            filepath = preview_dir / filename
            filepath.write_text(preview_html, encoding="utf-8")
            print(f"📄 Saved preview: {filepath.relative_to(base)}")

        print()
        print("=" * 60)
        print("🔒 DRY RUN")
        print("=" * 60)
        print(f"Subject: {subject}")
        print()

        # Send only to test recipients
        test_rows = [r for r in rows if str(r.get(test_col, "")).strip() == str(test_val).strip()]
        if test_rows:
            print(f"📤 Sending to test recipients ({test_col}={test_val}):")
            for row in test_rows:
                name = (row.get(name_col) or "").strip()
                email = (row.get(email_col) or "").strip()
                ctx = row_to_context(row, name_col, email_col)
                final_html = render_html(html_content, **ctx)
                raw = create_embedded_message(
                    to_email=email,
                    subject=subject,
                    html_body=final_html,
                    image_data=image_data,
                    image_cid=cfg["image_cid"],
                    sender_email=cfg["sender_email"],
                    sender_name=cfg["sender_name"],
                )
                try:
                    service.users().messages().send(userId="me", body=raw).execute()
                    print(f"  ✅ Sent to {name} <{email}>")
                    time.sleep(delay)
                except HttpError as e:
                    print(f"  ❌ Failed {email}: {e}")
                except Exception as e:
                    print(f"  ❌ Unexpected error {email}: {e}")
            print()

        others = len(rows) - len(test_rows)
        print(f"Would send to {others} other recipients.")
        print()
        print("Recipients:")
        for row in rows:
            print(f"  • {row.get(name_col)} <{row.get(email_col)}> ({test_col}={row.get(test_col)})")
        print()
        print("👉 Open files in dry_run_previews/ to verify in your browser.")
        print()
        print("When ready, run without --dry-run to send to everyone.")
        return

    # --- REAL SEND ---
    print("🚀 Sending emails...")
    for row in rows:
        name = (row.get(name_col) or "").strip()
        email = (row.get(email_col) or "").strip()
        ctx = row_to_context(row, name_col, email_col)
        final_html = render_html(html_content, **ctx)
        raw = create_embedded_message(
            to_email=email,
            subject=subject,
            html_body=final_html,
            image_data=image_data,
            image_cid=cfg["image_cid"],
            sender_email=cfg["sender_email"],
            sender_name=cfg["sender_name"],
        )
        try:
            service.users().messages().send(userId="me", body=raw).execute()
            print(f"✅ Sent to {name} <{email}>")
            time.sleep(delay)
        except HttpError as e:
            print(f"❌ Failed {email}: {e}")
            continue
        except Exception as e:
            print(f"❌ Unexpected error {email}: {e}")
            continue


if __name__ == "__main__":
    main()
