# Daily Current Affairs Telegram Quiz Bot (Lifelong Free)

Sends **20 sequential interactive MCQs** every morning at **7:35 AM IST (`02:05 UTC`)** for **OPSC & Government Teaching exam** preparation, using **GitHub Actions** at **$0 cost forever** (no server, no credit card, no paid APIs).

## How It Works
- Questions are stored in `data/questions.json` (generated from the 368-page 2026 Current Affairs PDF).
- Progress is tracked in `data/state.json` (`next_index`).
  - Day 1 → Q1 to Q20
  - Day 2 → Q21 to Q40
  - …continues sequentially until all questions finish.
- When finished, the bot sends: `no question, we done` (once by default; set `REPEAT_DONE_MESSAGE: "true"` in `.github/workflows/daily_quiz.yml` if you want it repeated daily).
- Each day sends:
  1. Good Morning header message
  2. 20 native **Telegram Quiz Polls** (tap an option for instant right/wrong feedback + explanation)
  3. Compact **Detailed Study Notes** digest with extra OPSC/teaching-exam static GK context (`SEND_NOTES: "true"` — change to `"false"` if you only want polls)

## Free Setup (5 Minutes)

### 1. Start the Bot on Telegram
Both you (`7695772994`) and your friend (`8070930921`) must open your bot in Telegram and click **Start** once. (Telegram blocks bots from messaging users who haven't started them.)

### 2. Push This Folder to GitHub
Create a **new GitHub repository** (Public = unlimited free minutes; Private = 2,000 free min/month, and this bot only uses ~15 min/month).

```powershell
git init
git add .
git commit -m "Initial Telegram CA quiz bot"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
git push -u origin main
```

> Note: `.gitignore` keeps `*.pdf` and `.env` out of GitHub so the repo stays tiny and your token stays secret.

### 3. Add Encrypted GitHub Secrets
Go to your repo on GitHub → **Settings → Secrets and variables → Actions → New repository secret**, and add:

- `TELEGRAM_BOT_TOKEN` → your bot token from `@BotFather`
- `TELEGRAM_CHAT_IDS` → `7695772994,8070930921`

> **Security Tip:** Since you shared your bot token in chat earlier, consider regenerating it via `@BotFather` → `/revoke` and putting the new token into GitHub Secrets.

### 4. Enable Workflow Write Permission
Go to **Settings → Actions → General → Workflow permissions** → choose **Read and write permissions** → click **Save**. (Needed so the bot can update `data/state.json` automatically every morning.)

### 5. Test Immediately
Go to the **Actions** tab → **Daily Current Affairs Telegram Quiz** → **Run workflow** → pick `dry_run: false` (or `true` to preview logs without sending).

## Want Exact 7:35 AM IST Delivery? (Optional, Also Free)
GitHub Actions' built-in cron can occasionally slip by 5–20 minutes during peak hours. To trigger at **exact 7:35 AM IST**:
1. Create a free account at [cron-job.org](https://cron-job.org).
2. Create a GitHub fine-grained Personal Access Token with **Actions: Read and write** permission on just this repo.
3. Schedule a daily `POST` request at `07:35` (`Asia/Kolkata`) to:
   ```
   https://api.github.com/repos/<YOUR_USERNAME>/<YOUR_REPO>/actions/workflows/daily_quiz.yml/dispatches
   ```
   with header `Authorization: Bearer <YOUR_PAT>` and JSON body `{"ref":"main"}`.

## Resetting Progress Later
Edit `data/state.json` back to `"next_index": 0, "done": false` whenever you load a new `data/questions.json`.
