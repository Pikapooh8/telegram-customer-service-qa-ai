# Telegram Group Behavioural Analytics
Local-first, consent-based group communication statistics. Python 3.12, SQLite, Streamlit, Plotly, optional Ollama. No Telegram user API or external AI service required.

## Windows quick start
1. Install Python 3.12 from python.org (include the Python launcher).
2. Extract this archive. Double-click install.bat.
3. Open .env in Notepad. Set DASHBOARD_PASSWORD to a strong unique password (12+ characters). Keep .env private.
4. Double-click demo.bat to try synthetic records. Browse http://localhost:8501. Demo database is separate.
5. For live operation, create a bot via @BotFather /newbot. Put the token in BOT_TOKEN in .env. Never share it.
6. Set ALLOWED_GROUPS to comma-separated numeric IDs of groups you administer, and ADMIN_IDS to numeric Telegram user IDs of designated administrators. Obtain these IDs through your authorized group administration records or a trusted Telegram client/API workflow. Group IDs may be negative.
7. Inform members of collection and obtain administrator permission. Configure the bot to receive group messages (BotFather /setprivacy Disable; re-add if necessary). Add it only to authorized groups. Telegram may require bot administrator status for reliable membership lookup.
8. Run start_bot.bat and start_dashboard.bat in separate windows. In each authorized group a designated Telegram admin sends /analytics_on. Each participating member sends /optin. Only new opted-in messages are recorded. /privacy displays collection details, /optout removes that member's records, /analytics_off disables collection and deletes that group's records.
9. Sign in at http://localhost:8501. Keep the dashboard local. Do not expose the port publicly.

## Docker
Copy .env.example to .env and configure as above. Run docker compose up --build. Dashboard is bound to localhost. Run docker compose down to stop. The database persists in ./data. For local Ollama on Windows Docker Desktop use OLLAMA_URL=http://host.docker.internal:11434 and ensure Ollama is reachable only from trusted local clients.

## Optional sentiment
Default is a tiny multilingual English/Malay/Tamil keyword heuristic, not a validated model; unknown is used for unmatched messages. It does not reliably handle Tamil morphology, slang, sarcasm or Manglish. For local Ollama install a multilingual model using Ollama, then set OLLAMA_MODEL to its installed name. Set OLLAMA_URL to localhost (default) or Docker host. Only local endpoints permitted. Message content is processed transiently, never written by this application; Ollama's own logging/privacy configuration is your responsibility. Inform members if local AI is enabled.

## Methods and limitations
- Pseudonymous labels are stable per group and password; changing password changes labels. Dashboard operator has access to all configured groups. Do not share credentials. The local SQLite database contains numeric Telegram IDs, not real names. Restrict filesystem access to the operator.
- Explicit reply latency = timestamp of reply minus referenced message timestamp, only if both records are opted-in and retained, from distinct members, and nonnegative. It is not time-to-read or an estimate of unobserved replies. No history retrieval, last-seen tracking, private chat monitoring or deleted-message recovery.
- Interaction graph counts explicit replies. Activity heatmaps use configured timezone (Malaysia by default). Anomalies use preceding seven daily counts; zero variance excluded. These are descriptive patterns, not psychological or forensic conclusions.
- Retention defaults to 30 days; cleanup runs on ingestion and dashboard reads. If neither process accesses records, they remain until next access. SQLite file backups may retain deleted information. Delete backups separately according to policy.
- Reports are downloaded only after dashboard login; exports remain sensitive and are not automatically revoked. Use local disk encryption, strong Windows account security and limited access. This is a single-operator local dashboard, not an internet-facing multi-tenant service.
- No live Telegram connection or Windows/Docker runtime is required for the included standard-library unit tests. Run .venv\Scripts\python -m unittest discover -s tests -v.

## Version 2.0
Seven dashboard tabs: overview, reply behaviour, interactions, sessions, trends and changes, tone, reports. The adjustable minimum sample (10–50) suppresses latency statistics for small samples. Percentiles use linear interpolation; IQR and sample standard deviation summarize spread, not confidence intervals. Reciprocity uses directional reply counts, and engagement uses observed reply proportion and share of collected messages. Session boundaries use configurable observed inactivity gaps. Weekly/monthly totals may include partial periods. Seven-day comparisons and exploratory adjacent-window standardized change screens exclude first observed and current local day, but cannot detect missing capture or outages. No hypothesis significance or causal claims. Tone heuristic recognizes a small English/Malay/Tamil/Manglish vocabulary, with unknown on ambiguity; optional local Ollama remains experimental. Excel contains detailed tables; PDF is a summary. No identity mapping or raw message text is exported. Existing v1 database schema is compatible; no migration needed. Back up your own database before upgrading, and preserve your .env privately. Demo defaults to a separate database and uses synthetic records. Run tests with python -m unittest discover -s tests -v.
