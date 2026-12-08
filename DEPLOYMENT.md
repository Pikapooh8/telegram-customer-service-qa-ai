# Telegram Group Behavioural Analytics 2.1 — Server Edition
For a Linux VPS (including Hostinger VPS) running an existing Python system. Not an automatic installation into a live site. Shared hosting plans may not provide Docker or persistent background workers; confirm your plan before deployment. Docker Compose, SQLite, FastAPI, Streamlit and optional local Ollama.

## Installation
1. Upload and extract the ZIP on the VPS into a new dedicated directory, e.g. /opt/telegram-analytics. Do not overwrite your existing app. Install Docker Engine + Compose v2 and Python 3 if absent using your VPS administrator's standard package workflow.
2. Run bash deploy/setup.sh. Edit .env with a unique 12+ character dashboard password, generated 32+ character API key, real BotFather token, comma-separated ALLOWED_GROUPS and ADMIN_IDS, and API_ALLOWED_GROUPS (a subset of ALLOWED_GROUPS). Choose unused DASHBOARD_PORT and API_PORT. Keep .env private (chmod 600).
3. Run sudo chown -R 10001:10001 data (only the new application's data directory). Keep directory permissions restrictive. DATABASE must point to data/analytics.db inside the container.
4. Run docker compose up -d --build. Check docker compose ps, docker compose logs --tail=50 bot, and curl http://127.0.0.1:8502/health (adjust port if changed).
5. Add the bot to authorized groups and inform members. Designated group admin runs /analytics_on; members individually /optin. /optout deletes their records. /analytics_off deletes group records and disables collection. No historical messages retrieved.
6. Dashboard and API host ports listen only on localhost. For a dashboard subdomain, configure DNS, obtain a TLS certificate through your existing certificate manager, and add a separate Nginx virtual host using deploy/nginx-dashboard.conf.example (adjust port and paths). Validate with nginx -t before your normal reload. Do not replace your existing site's configuration or expose port 8501/8502 directly. If using another reverse proxy, configure equivalent HTTPS and WebSocket support.
7. Sign in to the dashboard using the separate administrator password. Link the dashboard subdomain from the authenticated admin menu of your existing site. The dashboard uses its own login; single sign-on and iframe embedding are not implemented.

## Integrate with existing Python system
Copy integration/client.py into your backend, or import it from the extracted folder. Set ANALYTICS_API_URL=http://127.0.0.1:8502 and ANALYTICS_API_KEY to the same API_KEY on your existing backend only. For an existing Docker app, use a dedicated private Docker network linking the API and existing backend (not automatically created); use http://api:8502 with a unique service alias. Do not embed the API key in HTML, browser JS, URLs, or logs. Existing application must enforce its own admin authorization before calling these endpoints and not forward responses to unauthorized users. API key is a read-only integration credential scoped to explicitly listed groups, not a per-user SSO token.

Example:
    from integration.client import AnalyticsClient
    client = AnalyticsClient()
    groups = client.groups()
    stats = client.summary(-1001234567890)

Endpoints (Bearer token required except health):
- GET /health
- GET /v1/groups
- GET /v1/groups/{group_id}/summary
- GET /v1/groups/{group_id}/members
- GET /v1/groups/{group_id}/interactions
- GET /v1/groups/{group_id}/sessions
- GET /v1/groups/{group_id}/trends

Group endpoints accept optional start/end dates in YYYY-MM-DD, maximum 91 days. Default last 30 calendar days. Unauthorized group returns 404. Dashboard provides PDF and Excel downloads; API returns JSON only. API is read-only; consent and group activation happen through Telegram. No raw message text, username or member Telegram ID is returned. Keep API access server-to-server; if remote, use HTTPS and private network/firewall policy rather than open Internet exposure.

## Operations
docker compose logs --tail=50 bot
docker compose restart bot
docker compose down (stops services, retains bind-mounted data)
Back up SQLite consistently using its backup API or stop services before copying the database. Secure backups and delete them per retention policy. Avoid running multiple bot instances with same token. Protect host accounts and patch Docker and dependencies. SQLite is appropriate for a modest single-server deployment; PostgreSQL and distributed scaling are not implemented. Retention cleanup occurs during ingestion and reads.

## Analytics
All v2 metrics remain: latency percentiles and minimum sample indicators, sessions, reciprocity, heatmaps, weekly/monthly trends, baseline and exploratory shift screening, estimated multilingual tone, Excel/PDF reports. See V2_ANALYTICS_REFERENCE.md for methods; use these server instructions rather than its old Windows installation steps. Optional Ollama is disabled by default. To use it on Linux deploy a local Ollama service, privately expose its endpoint to the bot and explicitly review/configure sentiment.py local endpoint allowlist. Do not send raw messages to external AI; notify members about processing. No psychological inference or covert tracking.

## Tests
python -m unittest discover -s tests -v
python -m compileall -q .
After installing requirements, test health, authenticated and unauthenticated API requests and the dashboard in staging before production. Live Telegram credentials, VPS, HTTPS and existing app are not provided, so actual integration/deployment is not performed here.

# Version 3.0 customer service QA and institutional knowledge
This edition extends the above server setup. On your VPS, use a new app directory and back up the existing SQLite database before copying it. The schema adds separate QA tables. It does not overwrite v2 records. The existing Telegram bot collects consented timing metadata only. Your existing Python ticket/customer service backend is the source of case events; mapping from Telegram customer messages to tickets and actual sending must be implemented in that backend. No covert raw chat learning, person impersonation or employee ranking/termination prediction.

## Configure
In .env set CSQA_ALLOWED_GROUPS (subset of ALLOWED_GROUPS) and three distinct random 32+ character keys: CSQA_AGENT_KEY, CSQA_SUPERVISOR_KEY, CSQA_INTEGRATION_KEY. Generate each with python3 -c 'import secrets; print(secrets.token_urlsafe(48))'. Never expose keys in frontend source or logs. The QA page at /qa accepts a supervisor key in memory; all data endpoints enforce role and group access. This is role-key authorization, not named individual accounts or SSO. Enforce actual authenticated user roles in your existing backend. For QA dashboard access configure a dedicated HTTPS subdomain with deploy/nginx-qa.conf.example; keep API loopback and firewall closed. Do not expose on plain HTTP except localhost. Restrict dashboard to trusted supervisors (VPN or existing private access where possible).

## Cases and service metrics
Use integration/csqa_client.py to open an explicitly consented case, send request/reply/resolve/reopen/escalate events at the time they occur, and record verified customer rating via integration. SLA defaults Mon-Fri 9–18 local time, 5-minute first reply, 15-minute follow-up, 120-minute resolution, configurable holidays and opening/closing hour; choose continuous for 24/7. No shift-specific attribution. Rates have explicit denominators; unanswered overdue separately shown. Cases are team-level, not linked to employee identity. First-contact resolution is not inferred; resolution is recorded by human/backend. Case review scores come exclusively from a human supervisor applying a rubric to a service case, not automated employee decisions. Use company SOP and actual conversation context in your existing system. QA notes must be de-identified. Do not enter customer names, IDs, account numbers or credentials; regex redaction is limited and cannot guarantee anonymization. Team reports return averages of human case reviews and service metrics, not employee composite scores.

## Knowledge, RAG and local AI
Submit authorized, manually de-identified generic Q&A candidates to /knowledge. Supervisor approves or rejects; retired knowledge is excluded from retrieval. Submit a replacement candidate to improve knowledge. SQLite stores sparse hashed lexical vectors and cosine similarity (local vector store, not a semantic embedding database such as Qdrant). Retrieval is scoped to group and role. Local Ollama optionally extracts candidate Q&A from explicitly authorized redacted examples and generates multilingual copilot drafts grounded in approved reference; all model output requires human review. No unattended self-training or model fine-tuning.
For Ollama set OLLAMA_URL=http://ollama:11434 and OLLAMA_MODEL to a model installed on the server, run docker compose --profile local-ai up -d --build, then docker compose exec ollama ollama pull YOUR_MODEL. Check available CPU/RAM first. No publicly exposed AI port. Model downloads need network access; inference stays local. Local model accuracy and hardware performance require your own staging tests.
Manual draft release uses approved fixed Q&A, never model free text. Optional supervised automatic release requires approved routine role and exact normalized question, explicitly enabled automation, at least three supervisor-passed evaluations with no fails, and no previously released answer for the case. This gate is a conservative demonstration, not a validated accuracy guarantee. Integration receives approved text and must deliver it using your existing authorized customer channel and record a reply event; nothing sends automatically from the package. Sensitive, ambiguous or unmatched requests need human review. Do not use the release endpoint for high-risk or financial decisions. Customer should know when communicating with AI.

## QA API
All paths under /v3/groups/{g}. Agent/supervisor/integration keys have case read/create and lifecycle endpoints; only integration records customer ratings and requests exact-match automatic release. Supervisor alone reviews knowledge, evaluates, releases manual drafts, records case QA, views metrics/audit and downloads reports.
GET /cases, POST /cases, GET /cases/{cid}, POST /cases/{cid}/event, POST /cases/{cid}/qa
POST /knowledge, GET /knowledge, POST /knowledge/{kid}/review, POST /knowledge/{kid}/evaluate
POST /extract (authorized text), POST /cases/{cid}/copilot (question, language)
POST /cases/{cid}/draft (question), POST /drafts/{did}/release, POST /cases/{cid}/automatic (question)
GET /metrics, GET /audit, GET /reports/pdf, GET /reports/xlsx.
QA/UI supports case lifecycle, human rubric, knowledge review/evaluation and draft release. Local extraction/copilot are API features. Metrics include counts by role/category, response and resolution SLA, CSAT, QA dimensions, approved knowledge and evaluation pass counts. No validated automation-readiness percentage, individual shift schedule, SSO, agent-specific coaching or a complete CRM integration is provided.
CSQA_RETENTION_DAYS defaults to 90, cleans case events/QA/drafts and audits/evaluations during QA access. Generic approved knowledge retained until retirement or group disable; retirement excludes reuse but retains record. /analytics_off purges group QA data. Existing /optout purges opted-in Telegram message metadata, not anonymous case records (no customer identifier stored); backend must manage customer privacy requests and map IDs if needed. Restrict access to database, secrets and backups. Do not treat shared role credentials as named audit identities.

## Synthetic QA smoke demo
In a separate staging directory set DATABASE=data/demo.db, ALLOWED_GROUPS=-999000, CSQA_ALLOWED_GROUPS=-999000, configure role keys and run python seed_csqa.py. Start uvicorn api:app --host 127.0.0.1 --port 8502, open /qa. The demo resets only the synthetic group in demo.db. Never run against production. Run python -m unittest discover -s tests -v. Live Telegram, Ollama, Docker and production reverse proxy require staging validation.
