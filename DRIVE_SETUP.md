# Google Drive Setup and Usage

This guide covers Drive authentication and production usage with the `/ud` command path.

## Overview

Drive features support:

- Upload replied Telegram media to Drive
- List Drive folders/files
- Download files from Drive to Telegram
- Delete files and folders in Drive

Fast path command: `/ud <request>`
Fallback path: `/ai <request>`

## Prerequisites

- `PyDrive2` installed (already in `requirements.txt`)
- Google Cloud project with Drive API enabled
- OAuth Desktop client credentials

## 1. Create OAuth Credentials

1. Open Google Cloud Console: `https://console.cloud.google.com/`
2. Create/select a project.
3. Enable **Google Drive API**.
4. Configure OAuth consent screen (External is fine for personal use).
5. Create OAuth Client ID with type **Desktop app**.
6. Download client JSON.

## 2. Configure `settings.yaml`

Create `settings.yaml` in repo root:

```yaml
client_config_backend: settings
client_config:
  client_id: YOUR_CLIENT_ID
  client_secret: YOUR_CLIENT_SECRET

save_credentials: true
save_credentials_backend: file
save_credentials_file: credentials.json

get_refresh_token: true

oauth_scope:
  - https://www.googleapis.com/auth/drive
```

## 3. First Authentication

Start the bot:

```bash
python main.py
```

On first Drive action, OAuth flow runs and saves token data into `credentials.json`.

## 4. Security

Never commit these files:

- `client_secrets.json`
- `credentials.json`
- `settings.yaml`

## `/ud` Commands

`/ud` uses deterministic parsing first, then constrained LLM fallback.

### List

```text
/ud list folders
/ud list files
/ud list files in Photos
```

### Upload

Reply to a message that contains media/file:

```text
/ud upload this
/ud upload this to Photos
/ud upload this to Work
```

### Download

```text
/ud download report.pdf
/ud download report.pdf from Documents
```

### Delete file

```text
/ud delete report.pdf
/ud delete report.pdf from Documents
```

### Delete folder

```text
/ud delete folder Documents
/ud remove Photos folder
```

## Diagnostics

`/ud` replies include compact diagnostics:

```text
(diag: route=deterministic llm=0 run=!listfiles Photos)
```

Fields:

- `route`: `deterministic` or `llm_fallback`
- `llm`: fallback call count
- `run`: normalized command executed

## Folder Model

Drive operations are organized under a parent folder named `Telegram/`.
Subfolders are created automatically as needed.

## `/ai` Alternatives

All Drive tasks also work via `/ai`, for example:

```text
/ai upload this to Drive Photos
/ai list files in Drive Documents
/ai download report.pdf from Drive and send to @friend
```

Use `/ud` when you want faster and more deterministic behavior.

## Troubleshooting

### "Google Drive dependency unavailable"

Ensure `PyDrive2` is installed:

```bash
pip install PyDrive2
```

### "credentials.json not found"

OAuth has not completed yet. Trigger a Drive action and finish browser auth.

### "File not found"

- Check filename exact match.
- Check folder name and case.
- Use `/ud list files in <folder>` first.

### "Drive request is ambiguous"

Use explicit command forms shown above.
