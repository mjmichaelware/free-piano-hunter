# Integrations

Every integration is optional and stays off until you configure it. Prefer environment variables over committing tokens. Replace placeholder values before you run a command.

This package is **not** published on PyPI. Install extras from the local checkout.

Assume the project is installed:

```sh
cd free-piano-hunter
./install.sh
source .venv/bin/activate
```

On Termux, `source .venv/bin/activate` still works after `./install.sh`. If you skip activation, prefix commands with `.venv/bin/`.

## ntfy.sh

High-priority push with photo and a clickable listing link.

1. Install the ntfy app and subscribe to a private topic name.
2. Enable it:

```sh
export FPH_NTFY_TOPIC="replace-with-a-private-topic"
# optional self-hosted server:
# export FPH_NTFY_SERVER="https://ntfy.example.com"
free-piano-hunter scan --craigslist-only
```

Or in `config.toml`:

```toml
[alerts.ntfy]
enabled = true
server = "https://ntfy.sh"
topic = "replace-with-a-private-topic"
priority = "high"
```

Manual test:

```sh
curl -H "Title: Free Piano Hunter test" -H "Priority: high" -H "Click: https://github.com/mjmichaelware/free-piano-hunter" \
  -d "Test alert from Free Piano Hunter" \
  "https://ntfy.sh/${FPH_NTFY_TOPIC}"
```

## Pushover

```sh
export PUSHOVER_TOKEN="your-app-token"
export PUSHOVER_USER="your-user-key"
free-piano-hunter scan --craigslist-only
```

```toml
[alerts.pushover]
enabled = true
token = ""   # prefer PUSHOVER_TOKEN
user = ""    # prefer PUSHOVER_USER
```

## Telegram

```sh
# Create a bot with @BotFather, then message the bot and read chat id from getUpdates.
export TELEGRAM_BOT_TOKEN="123456:ABC"
export TELEGRAM_CHAT_ID="123456789"
free-piano-hunter scan --craigslist-only
```

## Discord webhook

```sh
export DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/..."
free-piano-hunter scan --craigslist-only
```

## Slack webhook

```sh
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
free-piano-hunter scan --craigslist-only
```

## Generic webhook

```sh
export FPH_WEBHOOK_URL="https://example.com/hooks/piano"
free-piano-hunter scan --craigslist-only
```

The scanner POSTs JSON: `{"event":"piano_match","listing":{...}}`.

## Email via SMTP

```sh
export SMTP_HOST="smtp.example.com"
export SMTP_PORT="587"
export SMTP_USER="alerts@example.com"
export SMTP_PASSWORD="app-password"
export SMTP_FROM="alerts@example.com"
export SMTP_TO="you@example.com"
free-piano-hunter scan --craigslist-only
```

## Termux notifications

```sh
pkg install termux-api
# Install the Termux:API Android app, then:
```

```toml
[alerts.termux]
enabled = true
```

```sh
termux-notification --title "Free Piano Hunter" --content "Test" --priority high
free-piano-hunter scan --craigslist-only
```

Repeating scans on the phone need `crond` and `termux-wake-lock`. See [SCHEDULING.md](SCHEDULING.md#termux-on-android).

## SQLite

SQLite is always on. Default path: `data/hunter.db`.

```sh
free-piano-hunter status
free-piano-hunter list --status match
```

Optional inspection if the `sqlite3` CLI is installed (`pkg install sqlite` on Termux, or your distro package):

```sh
sqlite3 data/hunter.db "SELECT key, status, title FROM listings;"
```

## Google Sheets

Install the local extra from this checkout. The package is not published on PyPI.

```sh
.venv/bin/pip install -e '.[google]'
export GOOGLE_APPLICATION_CREDENTIALS="service-account.json"
export FPH_SHEETS_ID="your-spreadsheet-id"
# Share the sheet with the service account email.
free-piano-hunter scan --craigslist-only
```

```toml
[google]
credentials_file = "service-account.json"
sheets_enabled = true
sheets_id = "your-spreadsheet-id"
```

Keep `service-account.json` gitignored.

## Google Drive

```sh
.venv/bin/pip install -e '.[google]'
export GOOGLE_APPLICATION_CREDENTIALS="service-account.json"
export FPH_DRIVE_FOLDER_ID="your-folder-id"
free-piano-hunter scan --craigslist-only
```

```toml
[google]
drive_enabled = true
drive_folder_id = "your-folder-id"
```

The latest `candidates.json` is uploaded after each scan.

## GitHub issue on a match

```sh
export FPH_GITHUB_TOKEN="github_pat_..."
export FPH_GITHUB_REPO="mjmichaelware/free-piano-hunter"
free-piano-hunter scan --craigslist-only
```

Use a fine-scoped token with `issues: write` on that repository. In GitHub Actions, store it as a secret; the default `GITHUB_TOKEN` can work if `issues_enabled` is true and `FPH_GITHUB_REPO` is set.

## Optional LLM classifier

Off by default.

OpenAI:

```sh
export OPENAI_API_KEY="sk-..."
```

```toml
[classify]
llm_enabled = true
llm_provider = "openai"
llm_model = "gpt-6-luna"
```

OpenAI-compatible server:

```sh
export FPH_LLM_API_KEY="..."
```

```toml
[classify]
llm_enabled = true
llm_provider = "openai-compatible"
llm_base_url = "https://llm.example.com/v1"
llm_model = "your-model"
```

Gemini:

```sh
export GEMINI_API_KEY="..."
```

```toml
[classify]
llm_enabled = true
llm_provider = "gemini"
llm_model = "gemini-3.8-flash"
```

xAI:

```sh
export XAI_API_KEY="..."
```

```toml
[classify]
llm_enabled = true
llm_provider = "xai"
llm_model = "grok-4.7"
```

Ollama:

```sh
ollama serve
ollama pull llama3.2
```

```toml
[classify]
llm_enabled = true
llm_provider = "ollama"
llm_model = "llama3.2"
llm_base_url = "http://127.0.0.1:11434/v1"
```

## cron, systemd, Docker

See [SCHEDULING.md](SCHEDULING.md).

## GitHub Actions scheduled workflow

The workflow is disabled by default. Until the `schedule:` block is uncommented, it runs only from the Actions UI (`workflow_dispatch`).

On a phone, add secrets and enable the schedule from the GitHub website. Step-by-step instructions are in [SCHEDULING.md](SCHEDULING.md#enable-from-the-github-website-on-a-phone). Required secrets: `FPH_ZIP`, `FPH_STATE_KEY`, and any alert topic such as `FPH_NTFY_TOPIC`. Optional: `FPH_LAT`, `FPH_LON`, `FPH_RADIUS_MILES`, `FPH_TIMEZONE`.

Computer alternative:

```sh
gh auth login
gh secret set FPH_ZIP
gh secret set FPH_LAT
gh secret set FPH_LON
gh secret set FPH_RADIUS_MILES
gh secret set FPH_TIMEZONE
gh secret set FPH_NTFY_TOPIC
gh secret set FPH_STATE_KEY
# Then edit .github/workflows/scan.yml and uncomment the schedule block.
```

Each run restores encrypted `data/hunter.db.enc` from the Actions cache, decrypts it with `FPH_STATE_KEY`, scans, then encrypts and saves the history again. That listing history is what stops repeat alerts. Public logs redact ZIP, coordinates, and the ntfy topic. Do not upload `data/` as a workflow artifact.

## Google Cloud Run Jobs + Cloud Scheduler

These commands create cloud resources. Run them only when you intend to deploy. This project does not deploy itself.

The image is stored in Artifact Registry (`REGION-docker.pkg.dev`). The Dockerfile installs the `gcp` extra so the job can read and write Cloud Storage state.

```sh
export PROJECT_ID="your-gcp-project"
export REGION="us-central1"
export BUCKET="${PROJECT_ID}-free-piano-hunter"
export JOB="free-piano-hunter"
export REPO="free-piano-hunter"
export IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/hunter:latest"

gcloud config set project "$PROJECT_ID"
gcloud services enable \
  run.googleapis.com \
  cloudscheduler.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  storage.googleapis.com \
  firestore.googleapis.com \
  secretmanager.googleapis.com

export PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
export RUNTIME_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

gcloud artifacts repositories describe "$REPO" --location="$REGION" >/dev/null 2>&1 || \
  gcloud artifacts repositories create "$REPO" \
    --repository-format=docker \
    --location="$REGION" \
    --description="Free Piano Hunter"

gcloud storage buckets create "gs://${BUCKET}" --location="$REGION"

# Build and push the image (Dockerfile installs .[gcp])
gcloud builds submit --tag "$IMAGE"

# Store location and the alert topic in Secret Manager rather than the image.
# Replace YOUR_ZIP and the ntfy topic in your shell; do not commit real values.
printf '%s' "YOUR_ZIP" | gcloud secrets create fph-zip --data-file=-
printf '%s' "0.0" | gcloud secrets create fph-lat --data-file=-
printf '%s' "0.0" | gcloud secrets create fph-lon --data-file=-
printf '%s' "replace-with-a-private-topic" | gcloud secrets create fph-ntfy-topic --data-file=-

for SECRET in fph-zip fph-lat fph-lon fph-ntfy-topic; do
  gcloud secrets add-iam-policy-binding "$SECRET" \
    --member="serviceAccount:${RUNTIME_SA}" \
    --role="roles/secretmanager.secretAccessor"
done

gcloud run jobs create "$JOB" \
  --image "$IMAGE" \
  --region "$REGION" \
  --set-env-vars "FPH_GCS_BUCKET=${BUCKET},FPH_TIMEZONE=UTC,FPH_RADIUS_MILES=5,FPH_DATA_DIR=/data" \
  --set-secrets "FPH_ZIP=fph-zip:latest,FPH_LAT=fph-lat:latest,FPH_LON=fph-lon:latest,FPH_NTFY_TOPIC=fph-ntfy-topic:latest" \
  --command "free-piano-hunter" \
  --args "scan,--craigslist-only" \
  --max-retries 1 \
  --task-timeout 10m

# Allow the job to read/write state
gcloud storage buckets add-iam-policy-binding "gs://${BUCKET}" \
  --member "serviceAccount:${RUNTIME_SA}" \
  --role roles/storage.objectAdmin

# Allow Cloud Scheduler to start the job
gcloud run jobs add-iam-policy-binding "$JOB" \
  --region "$REGION" \
  --member "serviceAccount:${RUNTIME_SA}" \
  --role roles/run.invoker

# Daytime: every 30 minutes, 08:00-21:30
gcloud scheduler jobs create http free-piano-hunter-day \
  --location "$REGION" \
  --schedule "*/30 8-21 * * *" \
  --time-zone "UTC" \
  --uri "https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${JOB}:run" \
  --http-method POST \
  --oauth-service-account-email "${RUNTIME_SA}"

# Night: 00:00, 03:00, 06:00
gcloud scheduler jobs create http free-piano-hunter-night \
  --location "$REGION" \
  --schedule "0 0,3,6 * * *" \
  --time-zone "UTC" \
  --uri "https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${JOB}:run" \
  --http-method POST \
  --oauth-service-account-email "${RUNTIME_SA}"
```

To change a secret later without putting the value in git:

```sh
printf '%s' "YOUR_ZIP" | gcloud secrets versions add fph-zip --data-file=-
```

Enable Cloud Storage state in the job environment:

```sh
# already set above:
# FPH_GCS_BUCKET=${BUCKET}
```

```toml
[google]
gcs_enabled = true
gcs_bucket = "your-gcp-project-free-piano-hunter"
gcs_object = "free-piano-hunter/hunter.db"
```

Firestore alternative for last-run state:

```sh
.venv/bin/pip install -e '.[gcp]'
gcloud firestore databases create --location="$REGION"
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${RUNTIME_SA}" \
  --role="roles/datastore.user"
```

```toml
[google]
firestore_enabled = true
firestore_collection = "free_piano_hunter"
```

Replace every `YOUR_ZIP` / `0.0` secret with your real values in Secret Manager, not in git. Use a real IANA timezone in `FPH_TIMEZONE` if you do not want UTC.
