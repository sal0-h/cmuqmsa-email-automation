# MSA Email Mailer

Send personalized HTML emails with inline images via the Gmail API. Built for student organizations (e.g. MSA) to batch-send announcements, challenge results, or newsletters.

**Quick start (if you already have `credentials.json`):**
```bash
cp config.example.json config.json
# Edit config.json with your sender, subject, CSV path
.venv/bin/python mailer.py --dry-run   # Preview + send to test recipients only
.venv/bin/python mailer.py             # Send to everyone
```

**Features:**
- HTML templates with `{{placeholder}}` substitution from CSV
- Inline banner images
- Dry-run mode: preview in browser + send only to test recipients before going live
- Configurable columns and test recipients

---

## Prerequisites

- Python 3.10+
- A Google Cloud project with Gmail API enabled
- OAuth 2.0 credentials (Desktop app)
- Access to the organization email (for "Send mail as" delegation)

---

## Step 1: Google Cloud Project Setup

### 1.1 Create a Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click the project dropdown (top left) → **New Project**
3. Name it (e.g. `MSA Email Mailer`) → **Create**

### 1.2 Enable Gmail API

1. In the Cloud Console, go to **APIs & Services** → **Library**
2. Search for **Gmail API**
3. Click it → **Enable**

### 1.3 Create OAuth Credentials

1. Go to **APIs & Services** → **Credentials**
2. Click **+ Create Credentials** → **OAuth client ID**
3. If prompted, configure the **OAuth consent screen**:
   - User Type: **External** (for personal/org use) or **Internal** (Google Workspace only)
   - App name: e.g. `MSA Email Mailer`
   - User support email: your email
   - Developer contact: your email
   - Scopes: add `https://www.googleapis.com/auth/gmail.send`
   - Save
   - **If you chose External:** Go to **APIs & Services → OAuth consent screen** and add your email (and any other users who will run the script) under **Test users**. External apps in Testing mode only allow whitelisted users to sign in; otherwise you'll get `403 Access blocked`.
4. Back to **Credentials** → **Create Credentials** → **OAuth client ID**
5. Application type: **Desktop app**
6. Name: e.g. `MSA Mailer Desktop`
7. Click **Create**
8. Download the JSON: click the download icon (⬇) next to your new credential
9. Rename the file to `credentials.json` and place it in this project folder

---

## Step 2: Send From Your Organization Email

### 2.1 Prerequisite: Configure Gmail

Before running the script, ensure your personal account can send as the organization:

1. In Gmail (web): **Settings** (gear) → **Accounts and Import**
2. Under **Send mail as**, add the organization email (e.g. `msa@andrew.cmu.edu`) if it's not listed
3. Complete any verification steps Gmail requires

### 2.2 Authenticating the Script

When you run the script for the first time:

1. A browser window will open
2. **Log in with your personal account** (the one that has "Send mail as" for the org email)
3. Grant the requested permissions
4. The script stores `token.json` and will use this account for all future sends

Ensure `config.json` has `sender_email` set to the org address (e.g. `msa@andrew.cmu.edu`).

*Note: If your organization email is a Shared Mailbox or Google Group, you cannot log in with it directly. You must use the method above — a real user account with "Send mail as" permission.*

---

## Step 3: Local Setup

### 3.1 Clone and Install

```bash
git clone <repo-url>
cd msa-10-day  # or your repo name
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3.2 Config File

```bash
cp config.example.json config.json
```

Edit `config.json`:

```json
{
  "sender_email": "msa@andrew.cmu.edu",
  "sender_name": "Muslim Students Association",
  "subject": "Congratulations on completing the 10-Day Challenge!",
  "recipients_csv": "recipients.csv",
  "template_html": "template.html",
  "image_file": "banner.png",
  "image_cid": "banner_image",
  "name_column": "Cleaned_Full_Name",
  "email_column": "email",
  "test_rank_column": "Rank",
  "test_rank_value": "0",
  "delay_seconds": 1.5
}
```

- **sender_email** / **sender_name**: Shown in the "From" field
- **recipients_csv**: CSV with recipients (must have `name_column` and `email_column`)
- **template_html**: HTML file with `{{placeholder}}` tokens
- **image_file**: Banner image (e.g. PNG)
- **image_cid**: Must match `src="cid:banner_image"` in your template
- **name_column** / **email_column**: CSV headers for name and email
- **test_rank_column** / **test_rank_value**: Rows with this value get emails in dry-run; others are skipped until you run without `--dry-run`

### 3.3 Required Files

| File               | Source                        | Notes                    |
|--------------------|-------------------------------|--------------------------|
| `credentials.json`| Downloaded from Cloud Console | Never commit             |
| `config.json`     | Copy from `config.example.json`| Never commit             |
| `token.json`      | Created on first run          | Never commit             |
| `template.html`   | Your HTML template            | Customize per campaign   |
| `banner.png`      | Your banner image             | Or any filename in config|
| `recipients.csv`  | Copy from `recipients.example.csv` or export from Sheets | Must include name, email columns |

---

## Step 4: Recipients CSV

Create `recipients.csv` (or set `recipients_csv` in config to your preferred filename, e.g. `merged_leaderboard.csv`). You can copy `recipients.example.csv` as a starting point.

Your CSV must have at least:

- A column for the recipient's **name** (e.g. `Cleaned_Full_Name`)
- A column for **email** (e.g. `email`)

Any other columns (e.g. `Rank`, `Total_Challenge_Score`) become `{{ColumnName}}` in the template.

**Test recipients:** Set `test_rank_column` and `test_rank_value` so dry-run only sends to those rows (e.g. `Rank` = `0`).

Example:

```csv
Rank,Cleaned_Full_Name,email
1,Jane Doe,jane@example.edu
2,John Smith,john@example.edu
0,Test User,test@example.edu
```

---

## Step 5: Template

Use `{{placeholder}}` for values from the CSV. Placeholders are **case-sensitive** and must match the CSV column header exactly (e.g. if your column is `Rank`, use `{{Rank}}`). Convenience placeholders that always work regardless of column name:

- `{{name}}` — value from your `name_column`
- `{{email}}` — value from your `email_column`

For the banner image:

```html
<img src="cid:banner_image" alt="Banner" />
```

`banner_image` must match `image_cid` in config.

---

## Usage

### Dry Run (preview + send only to test recipients)

```bash
.venv/bin/python mailer.py --dry-run
```

- Saves HTML previews to `dry_run_previews/` (open in browser)
- Sends **only** to rows where `test_rank_column` = `test_rank_value`
- Use this to verify layout and content before sending to everyone

### Send to Everyone

```bash
.venv/bin/python mailer.py
```

### Optional: More Preview Samples

```bash
.venv/bin/python mailer.py --dry-run --preview 10
```

---

## Security

- **Do not commit:** `credentials.json`, `token.json`, `config.json`
- These are listed in `.gitignore`
- Rotate credentials if they are ever exposed

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `credentials.json not found` | Download OAuth client JSON from Cloud Console and save as `credentials.json` |
| `config.json not found` | Copy `config.example.json` to `config.json` and fill in values |
| Emails from wrong address | Ensure you logged in (OAuth) with an account that has "Send mail as" for the org email |
| `Access blocked` / consent screen | Add your email as a test user in OAuth consent screen, or use Internal app |
| Banner not showing in preview | Open preview HTML from the project folder so `banner.png` resolves |

---

## License

MIT or as desired by the organization.
