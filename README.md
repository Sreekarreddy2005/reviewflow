# Reviewflow

Reviewflow is a self-hosted review workspace for small internal teams. A reviewer assigns a GitHub repository and acceptance tests. The assigned team member submits evidence and a source revision. A background worker checks the submission, computes a score when coverage permits, records a decision and prepares feedback. The reviewer can inspect each version, override a nonfinal recommendation or request a discussion.

## 1. Try the disposable demo

Use macOS or Linux with Python 3.12 and a terminal. The first launch needs internet access for Python packages. No service account or API key is needed for the demo.

Extract the ZIP. In Terminal, type `cd `, drag the extracted reviewflow folder into the window, then press Return. Run the following command from that folder.

```bash
bash start.sh demo
```

Open [Reviewflow on this computer](http://127.0.0.1:8000). The terminal prints two temporary passwords. Use one browser profile for the reviewer and another private window for the team member. Click the initials at the top right to sign out or change a password.

1. Sign in as the reviewer. Open **Invoice IQ → Analysis**. The zero-value test is blocked and there is no screenshot. Open Tests to see what the team reported.
2. Choose **Request changes**, edit the suggested corrections and confirm. Look in Email to see the draft. The demo never sends email.
3. Sign in as the team member. Open **Submit revision**. Correct the test results only after checking them. The included sample can be run with the commands below. Change the current outcome and clear the blocker when appropriate.
4. Attach the supplied **example.zip** at the ZIP field and a screenshot of the test results. Submit. Refresh the reviewer tab to load the new version. Use the version menu to compare it with the original.
5. The offline demo keeps AI and Docker disabled. A complete submission requires manual review. Confirm an approval only after verifying the result yourself. **Report** exports the structured assessment. **Insights** summarizes the most recent version of each project.

```bash
echo 10000 | .venv/bin/python example/main.py
echo 0 | .venv/bin/python example/main.py
(cd example && ../.venv/bin/python -m unittest discover -s tests -v)
```

Expected outputs are 11800 and 0. The test suite contains two checks. The sample repository URL is fictional. The demo reads uploaded ZIPs only. Press Control+C in Terminal to stop the server. Demo data is temporary and separate from the persistent workspace.

## 2. Start your persistent workspace

Run these commands from the extracted folder. Copy the configuration once. Do not overwrite an existing configuration.

```bash
cp -n .env.example .env
chmod 600 .env
bash start.sh serve
```

The first launch prompts for the reviewer email, password and name. Choose a unique password of 12–200 characters. The server listens on 127.0.0.1 port 8000. Visit [the workspace](http://127.0.0.1:8000). Local HTTP is suitable for the loopback demo and single-computer evaluation. For shared access, follow section 6.

- **Team** creates a submitter account. Provide its credentials through a private channel and have the member change the password from their account menu.
- **New project** assigns one account, repository, runtime, acceptance checks and decision policy. The GitHub link must be the repository root without a trailing slash. Use a separate assignment when acceptance criteria change. Policy is intentionally fixed for the history of one assignment.
- The submitter enters the seven sections. The repository is preassigned. Specify a branch, HEAD or a full Git commit SHA. The server resolves the ref to a commit before downloading the archive. The GitHub button links to that reviewed commit when available.
- The worker starts automatically. The open dashboard refreshes running reviews every four seconds. Use **Refresh** to see new submissions from another session. During manual review, **Retry** reruns verification against the pinned commit when available. A retry replaces the current analysis, preserving its preceding event summary. A new submission preserves the entire earlier version.
- **Request changes**, **Discuss**, **Reject** and **Approve** record a note, time and reviewer account. Manual approval requires a positive acknowledgement. A decision applies only to that version. A subsequent revision begins a new evaluation.
- Use `bash start.sh account` on the server to reset an existing password. It invalidates current sessions. Keep server access restricted.

## 3. Connect live services

Edit the private .env file with a text editor. Restart the server after changes. The initials menu shows whether configuration is present. It does not check credentials. The defaults disable code execution, AI and delivery. Each organization must authorize its own integrations.

| Service | Configuration and first check |
| --- | --- |
| GitHub | Public repositories can use unauthenticated requests within GitHub limits. For private repositories set GITHUB_TOKEN to a fine-grained read-only token with Contents access limited to the approved repositories. Verify the commit in Evidence. |
| AI | Set OPENAI_API_KEY and OPENAI_MODEL. Use a model available to your API project that supports the Responses API, images and strict JSON output. The default is gpt-4.1-mini. Enable AI for the assignment. Calls can incur API charges. Validate a real assessment against known evidence before enabling automatic approval. |
| Docker | Use a local Docker engine on the same dedicated host as the review service. Pull the runtime images below, set RUN_DOCKER=1, and run the live container tests. |
| Email | By default the Email tab holds drafts. To authorize automatic delivery, set SMTP_HOST, SMTP_PORT, SMTP_FROM and, when needed, SMTP_USER and SMTP_PASSWORD. Use SMTP_SSL=0 for STARTTLS on port 587, or SMTP_SSL=1 with port 465 for implicit TLS. Set SEND_EMAIL=1 only after testing the target addresses. Existing drafts stay drafts. |

```bash
docker pull python:3.12-slim
docker pull node:22-slim
LIVE_DOCKER=1 bash start.sh test
```

The reviewer receives submission notices and manual review escalations. The submitter receives the assessment and subsequent reviewer decisions. Delivery retries up to three times. Failed messages stay in the outbox for inspection and copying. Delivery can duplicate after a crash following SMTP acceptance. The app collects submissions in its web form. It does not ingest incoming mail or schedule calendar meetings.

### What leaves the server

Only enable AI when permitted to share the submitted material. Model input includes selected code, acceptance requirements, observed test outputs, descriptions, test reports, logs and uploaded screenshots. The app asks the API not to store the response. This setting alone provides no guarantee about vendor retention. No model tools can run shell commands or send messages. Emails include review findings and can contain excerpts of submitted material. Do not submit secrets or confidential data without appropriate controls. The app does not scrub secrets automatically.

## 4. Set meaningful acceptance checks

For the included example, place the contents of example/ at the root of a GitHub repository you control. Assign it under the Python profile with entry point main.py. Define both rows below in **New project**.

| Requirement | Program input | Expected standard output |
| --- | --- | --- |
| Add 18% tax to 10000 paise | 10000 | 11800 |
| Handle zero-value invoices | 0 | 0 |

The runner starts a fresh container per check. It calls Python or Node directly with the configured repository-relative entry point. The program reads standard input until EOF, writes its result to standard output and exits. The comparison strips outer whitespace and otherwise requires an exact match. Only the input is passed to the program. Acceptance criteria and results are visible in review reports, so these tests are not secret.

Use a purpose-built entry point for complex applications. For example, a Node project can expose a small review adapter that imports the actual business logic, reads one JSON input, invokes it and prints a stable string. Ensure the reviewer verifies the adapter exercises the real implementation. A program can return canned answers. Passing these checks alone does not establish correctness.

The default images support standard-library projects. Dependencies must be preinstalled in a trusted runtime image selected through IMAGE_PYTHON or IMAGE_NODE. Use immutable image digests for repeatable deployments. The runner never installs submitted packages, executes a Dockerfile or runs arbitrary repository-defined shell commands. It runs the reviewer-defined acceptance cases, not arbitrary repository test suites.

Use the static profile for unsupported languages and workflows requiring databases, network access, browser interaction or external systems. It allows source and evidence review and always requires human approval. The submission form accepts screenshots and logs. Demo URLs are opened manually. Video playback, live website automation and verification of screenshot authenticity are outside this build.

## 5. Scoring and acceptance policy

The application controls the rubric and decision. The model supplies structured observations. The server validates requirement numbers, source references, enums and response completeness. AI results can be wrong, including when source code or screenshots contain misleading instructions.

| Area | Maximum | Method |
| --- | ---: | --- |
| Functionality | 25 | Proportion of reviewer acceptance checks passed |
| Code quality | 20 | Architecture assessment with deductions for syntax errors and large code units |
| Testing | 15 | Five points each for reported pass ratio, test-file presence and independent pass ratio |
| Outcome match | 15 | Proportion of requirements supported by cited source analysis |
| Reliability | 10 | Model findings on reliability and defensive coding |
| Performance | 5 | Model observations on performance |
| Documentation | 5 | README presence and recognizable usage instructions |
| Evidence | 5 | Uploaded screenshot and supporting model verdict |

For architecture, reliability and performance, minor, major and critical findings deduct 25%, 60% and 100% of that category, floored at zero. The quality category also deducts 10 points for a Python parse error and 3 for a source file over 800 lines or a Python function over 100 lines. Performance and reliability scores are heuristic assessments. They do not certify security, throughput or latency. Measure these separately for high-impact releases.

- **Approved** requires a reviewer-enabled automatic policy, a verified GitHub snapshot, successful execution of every mandatory check, a complete score at or above the configured threshold of 90–100, clear evidence and no outstanding issues or review holds.
- **Revision required** indicates concrete corrections such as a failed check, missing screenshot, blocker or identified code gap. A high score cannot cancel a mandatory failure. There is no automatic rejection for a low score.
- **Manual review** covers unverified requirements, incomplete assessments, disabled automatic decisions, unsupported profiles, missing services and ZIP snapshots. When both concrete defects and unavailable checks exist, the app requests revision and also lists verification gaps. Missing categories produce an incomplete score rather than a fabricated zero or pass.
- **Discussion requested** and **Rejected** are explicit reviewer decisions. A human reviewer may approve with a recorded justification and acknowledgement. Scores and history remain available.

## 6. Operating limits and deployment

The included FastAPI app uses SQLite on one host with one web process, a review thread and an SMTP thread. It is designed for small internal teams. It does not include a hosted deployment, SSO, password recovery mail, multi-tenant isolation or tamper-proof audit storage.

- For team access use a private server with a TLS reverse proxy forwarding to 127.0.0.1:8000. Restrict access to your team, forward the original host and scheme, configure trusted proxy headers, cap request bodies at 24 MB, set SECURE_COOKIE=1 and keep the database on a local disk. Do not share the loopback address as a team URL.
- The server stores accounts, hashed session tokens, submissions, ZIPs, screenshots, analyses and mail in data/review.db by default. Limit file permissions, encrypt the disk and backups, monitor space and define retention. Stop the service before copying the database for backup. No automatic deletion is configured.
- Use a dedicated disposable execution host or VM with rootless Docker where feasible. Docker access is privileged. Do not expose its socket or run unknown public submissions on a personal or production machine. Containers run without networking, elevated capabilities or writes to the submitted source. They have a 20-second per-case timeout, 384 MB memory, one CPU, 64 processes and limited output. Container boundaries alone are insufficient for hostile multi-tenant workloads.
- Images are normalized to JPEG. Submit up to four images at 2 MB each, 50 reported tests and 15 acceptance checks. ZIPs are limited to 8 MB compressed, 24 MB expanded and 1,800 entries. Symlinks and parent directory paths are rejected. ZIP entry points must be at the configured relative path without an extra enclosing directory.
- The scanner inventories common source extensions listed in review.py and parses Python syntax. Model input is capped at 80 code files and 70,000 source characters, prioritizing the entry point. A recognized code file over 400 KB or omitted from the model context triggers manual verification. Unrecognized extensions, generated dependency folders, binaries, submodules and Git LFS objects may need separate review. GitHub snapshots are identified by commit. Retain the repository or archive externally if long-term reproducibility is required.

## 7. Verification and source map

```bash
bash start.sh test
node tests/ui-smoke.cjs
LIVE_DOCKER=1 bash start.sh test
```

The normal Python suite uses a temporary database and controlled responses for external services. The optional Docker test requires both images. The JavaScript smoke test exercises rendering logic using a small DOM substitute. It needs Node.js and is independent of the application runtime.

Before enabling real automatic decisions, submit a known passing revision and a deliberately failing revision in a test project, check the commit, inspect each AI citation and screenshot assessment, and confirm email routing using test recipients. Leave reviewer sign-off enabled until you verify these paths.

| Source | Purpose |
| --- | --- |
| app.py, storage.py, models.py | API, authorization, persistence and validation |
| source.py, runner.py | GitHub and ZIP intake, isolated acceptance runner |
| review.py | Static checks, multimodal model integration, scoring and decisions |
| worker.py | Background jobs, review notifications and SMTP retries |
| web/ | HTML, CSS and JavaScript dashboard |
| tests/, example/, demo.py | Verification, sample project and disposable workspace |
| start.sh, requirements.txt, .env.example | Launcher, dependencies and server configuration |

Provider references are available in the [GitHub contents API](https://docs.github.com/en/rest/repos/contents), [OpenAI structured outputs guide](https://platform.openai.com/docs/guides/structured-outputs), [image input guide](https://platform.openai.com/docs/guides/images-vision) and [Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/).
