# Clausework Lab | AI Regulatory Change & Compliance Copilot

**When a circular changes, which internal control needs to change, who owns it, and can an officer verify why?** Clausework takes an incoming rule from a PDF or regulator website, compares its obligations with approved policies and controls, and drafts a cited action for the responsible owner. The agents investigate. **Only an officer signs off.**

**[Open the judge demo →](docs/judge-demo.md)** · [Three-agent architecture](docs/architecture.md) · [LangWatch: retrieved chunks and scores](#trust-and-observability) · [Screenshot gallery](docs/gallery.md) · [Run locally](#run-locally)

The public demo is a read-only tour of the working product. No login, API key, or model spend is needed. Uploads, live model calls, and officer decisions run in the local app, not on GitHub.

![Clausework Lab compliance dashboard with department review counts and monitored regulator websites](docs/images/dashboard.png)

## Run locally

With Docker Compose and OpenSSL installed, run this from the project root:

```sh
sh start.sh
```

Open the **[compliance desk](http://localhost:8080)** and **[Mailpit inbox](http://localhost:8025)**. The offline regulatory intake path needs no provider credentials. Optional live agents use your own server-side Azure settings; the GitHub tour makes no provider calls.

## Demonstrate the workflow

**PDF → Markdown → cited obligation → internal control → officer decision → owner task.** Use the [three fictional circulars](docs/judge-demo.md) for the complaint-rule scenario or the archived RBI snapshots for historical examples. Mock policies and controls are not legal advice or evidence that a control is operating effectively.

**Department review email:** The intake officer routes each uploaded circular to RBI, SEBI or IRDAI. A known catalog publication uses its regulator. Review emails go to `rbi-approver@example.test`, `sebi-approver@example.test` or `irdai-approver@example.test` in Mailpit, not to the regulator itself. Sign in as the matching department officer. The shared compliance officer manages intake and can view all findings but cannot decide a department's finding. Legacy unclassified findings remain with the general officer.

Each review email contains **Approve** and **Reject** buttons and equivalent plain-text links. The link opens the cited revision; sign in, review the evidence and confirm the selected decision. Reject requires a reason. Opening, previewing or forwarding an email does not itself make a decision, and plain-text replies are not processed. Edited drafts send a fresh revision; a superseded or decided revision cannot be signed again. Decisions appear in the finding audit trail. Existing pending findings get one updated email when upgrading; already-delivered messages do not change. `sh start.sh` creates separate passwords for the three department accounts if they are missing.

Run `sh start.sh` in this directory. Open `http://localhost:8080` for the desk and `http://localhost:8025` for the captured emails. The first start generates separate `officer`, `ops`, and `security` passwords in a private `.env`. Use `OFFICER_PASSWORD` for officer sign-in. Do not publish the `.env`, expose this app to the internet, or use API credentials as officer passwords. `docker compose down` stops services and keeps data. Use the existing `.env`; do not regenerate passwords on an existing database volume.

For a private hackathon demo, set `DEMO_PERSONA_LOGIN=true` in the local `.env` and run `docker compose up -d --build app`. Click a person (including a department officer) to start their session without a password. Use **Compliance workspace → Switch person** to end that session and choose another. Anyone with access to the demo can act as the officer; use only demo data and never share or tunnel this port. The default is password-only. Restore it with `DEMO_PERSONA_LOGIN=false` and recreate the app; demo sessions then stop working, while password sessions still work.

1. Sign in as **officer**. On **Add Source → PDF document**, choose **Use an archived publication**, select **Turn Around Time and customer compensation**, then **Import snapshot**. Import **Storage of Payment System Data** and **Online Dispute Resolution** the same way. For your own PDF, choose **Upload a PDF**; the title defaults to the filename; select the receiving department. Issue date and business unit are optional. **Regulator website** saves an official RBI, SEBI or IRDAI publication listing or RSS/Atom URL. Set manual, hourly or daily checks; the first successful check establishes the baseline. Fetch manually and inspect publications on the dashboard. Failed checks preserve the baseline. A discovered link does not automatically create a finding. Automatic checks run while the app is running. **Advanced options** contains analysis mode and prior-document comparison. Catalog details are in `data/catalog.json`. These are historical snapshots, not a current consolidated rulebook.
2. Switch to the **RBI officer** and choose the finding about the register requiring a complaint. Open the original PDF at page 2, §5. Compare it with the mock `HB-02 §1` and `C-303`. Inspect the proposed action, owner, regulatory timing, and evidence-score breakdown. Set an internal target date separately. **Approve & assign** creates a task and queues email to Card Operations. Opening email never approves an action.
3. Contrast that with ODR §3 concerning participating-member access (`C-305`). **Approve · no task** signs it off without emailing a remediation owner. Unclear interpretations require a reviewer to resolve them with a note and save a revision before approval. Invalid citations cannot be approved. Rejection requires a reason and creates no assignment.
4. Sign in as **ops**. Start the assigned task, then record a completion note. Officer approval and owner completion are separate states. Reimporting identical bytes with the same mode and comparison document returns existing findings without duplicate tasks or review mail.
5. Try **Policy assistant**: “Can we store customer records in Mossquill Desk?” It quotes the approved demo handbook; pending findings are not retrieved. Try a question absent from the handbook to see abstention. **Data discovery** inspects names and types in one allowlisted sample schema in a read-only transaction. It never reads customer rows.

Open **List policies** in an RBI, SEBI or IRDAI mailbox to see one **Approved policies** register. Each officer sign-off appears there as a regulatory requirement alongside the published handbook sections. Its title opens the original decision; approval does not rewrite the handbook or complete the owner’s task. **Approved** in the sidebar is the audit view of those same sign-offs. The compliance officer can filter by department; each department officer sees only their own approvals. Mailboxes hold pending and rejected findings. The demo register assigns six payment sections to RBI and shares the workspace-data section across all three departments.

For sign-off, open a finding as its assigned officer, enter a review comment and choose **Approve** or **Reject**. From another account, use the switch-officer button without losing the finding. In Mailpit, **Approve** and **Reject** open a revision-specific confirmation form with the same comment requirement. Reading an email, following a link, or switching accounts never signs off. The finding displays the officer, decision time, channel and comment after confirmation; mail delivery is tracked separately.

## Offline vs. live AI

Both intake modes follow **text PDF → page- and clause-labelled Markdown → obligation extraction and control mapping → officer review**. The converter checks that the text and references read back from Markdown match the PDF parser’s clauses after whitespace normalization. In a finding, use **Download Markdown** next to **Open original PDF**. For historical sources this download reconstructs the transcript from their saved parsed pages; it does not rerun their findings. Scanned pages require OCR before upload.

**Offline triage is not an LLM.** It splits numbered clauses and sentences, detects obligation language, proposes register entries and applies a small set of documented comparison rules. Other items are marked *needs clarification*. It will miss implicit requirements, complex tables, cross-page obligations and compound obligations. Do not present the extracted count as recall. Scanned/encrypted PDFs are not supported. The screen links to the original, including qualification and exception text outside an extracted sentence.

**Live Azure mode** uses GPT-4.1 structured output over batches of clauses and the complete small register. It verifies regulatory quotes and selected earlier quotes, and validates internal IDs. Where available, an optional embedding deployment stores vectors in pgvector for candidate suggestions; similarity is never a coverage verdict. Findings, sources, control mappings, decisions and tasks live in Postgres. Approving a finding approves the suggested control links, not a silent rewrite of the handbook. Actions are drafts for owners to implement. The mock internal assets are in `data/register.json`; this demo is not a policy publishing system.

For comparisons, an officer can select a previously ingested document. The desk displays the verified earlier quote if the model provides one or the offline matcher finds a unique, close passage with the same numbered reference. Otherwise the match is unresolved. A comparison is not an assertion of legal supersession. Mode and chosen comparison are part of the run identity: the same PDF can deliberately be reanalysed in live mode after offline review.

## Enable real providers

Rotate previously exposed credentials first. Add these names to the **existing** `.env` locally, with fresh values. Do not paste them into chats, browser builds or the repository. No keys are bundled.

| Setting | Purpose |
|---|---|
| `AZURE_OPENAI_BASE_URL` | Your resource's HTTPS v1 base, ending in `/openai/v1/` |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | Deployment name (default `gpt-4.1`) |
| `AZURE_OPENAI_API_KEY` | New server-side Azure credential |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Optional separate embeddings deployment; omit for exhaustive small-register comparisons |
| `LANGWATCH_ENDPOINT` | Self-hosted base reachable **from the app container**; default `http://host.docker.internal:5560`. A shared Docker service address or a local relay may be necessary if LangWatch binds only to host loopback. |
| `LANGWATCH_API_KEY`, `LANGWATCH_PROJECT_ID` | New ingest credential and project identifier |

For the local k3d installation on browser port 5560, set `COMPOSE_FILE=compose.yaml:compose.langwatch.yaml` in `.env`. This connects only the app service to the existing `k3d-langwatch` network and routes OTLP to `k3d-langwatch-serverlb:30560`. Keep a current project key in the private `.env` or your launching shell. After updating it run `docker compose up -d --force-recreate app`. No key is sent to the browser. The base Compose file works without a k3d installation.

Set `LANGWATCH_PUBLIC_ENDPOINT` to the browser-facing origin to enable direct links to confirmed traces (the k3d override defaults to `http://localhost:5560`).

Apply configuration with `docker compose up -d --build app`. Import one document in **Azure** mode; then select **Run Ragas + DeepEval** on a finding. Live models, embeddings and judges send the supplied context to your configured Azure resource and may incur charges. A failed live request does not silently fall back to offline findings. No production provider authentication has been verified by this project.

## Trust and observability

- **Evidence checklist** = 25 points each for verified source quote, linked register evidence, identified actor, and identified timing. Its exact inputs are shown. It is not an LLM score, and even 100 does not settle scope or compliance. A failed citation/reference blocks approval; an unresolved interpretation must be corrected regardless of score.
- **Model-evaluated score**, on demand with Azure: Ragas faithfulness and a DeepEval G-Eval rubric covering evidence, scope, exceptions, triggers, timing and uncertainty. Show both underlying measures and `round(100 × min(scores))`. Unavailable judges do not produce zero. Changing the interpretation or action invalidates its previous evaluation. This heuristic is not calibrated to legal correctness.
- **Q&A** scores supported answers by default. Handbook lookup runs Ragas ExactMatch against the cited passage and averages DeepEval PatternMatch checks for distinct question keywords present in the answer. The offline text-match score is the lower of those two percentages: copying the passage passes the first check by design; neither check establishes that the passage answers the question. In Azure answer mode the same panel instead displays Ragas faithfulness and DeepEval G-Eval from the live judges. Unsupported answers and evaluation failures remain unscored.
- **Discovery** measures precision and recall with deterministic DeepEval metrics against four labelled fields in the six-field synthetic schema. Optional explanation scoring via Ragas and DeepEval is separate; these toy benchmark numbers are not a production accuracy estimate.
- Q&A, schema scans and regulatory intake export structured LangWatch inputs and outputs on the agent and its steps. By default they contain identifiers, counts, decisions, schema metadata and scores, not free text. For synthetic demos only, `LANGWATCH_DEMO_PREVIEWS=true` adds bounded Q&A text and excerpts from checksum-matched public circulars. Common secrets, emails and number patterns are masked; this is not a guarantee of anonymization. Never enter personal or confidential information in preview mode. Private PDF text, full prompts, customer rows and embedding vectors are not included. Embedding spans show item IDs, vector counts and dimensions instead.
- **Verify in LangWatch** checks the run via the authenticated read API. Older traces cannot gain content retroactively; make a new request. An ingest-only key may export without permission to verify via readback.
- The SMTP outbox retries delivery to Mailpit. An approval transaction records a decision, at most one task, and an assignment notification. Mailpit is loopback-only and deduplicates retry Message-IDs. SMTP acceptance does not mean the recipient read the message.

## Reproducibility and limits

Container images are digest-pinned. Python dependencies are fixed with hashes in `requirements.lock`; npm installs from `ui/package-lock.json`. The local baseline was Docker Engine 29.9.3 and Compose 5.3.1. This is a hackathon application: no continuous regulator crawler, OCR, consolidated-law resolver, arbitrary database connections, or production-grade identity and audit infrastructure. PDF ingestion has a 6 MiB/16-page limit. Use short public PDFs and a synthetic register.
