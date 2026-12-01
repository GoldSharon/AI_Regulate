# Clausework Lab | AI Regulatory Change & Compliance Copilot

**We’re building a simple AI system that people can trust.** You can see what the agent read, check what it returned, and find out who signed off.

**A circular changes. Which internal control is now wrong, who owns it, and can the reviewer point to the exact clause?** Clausework compares an incoming rule with the company’s handbook and control register. It proposes a finding and an owner action, then shows the evidence to the department officer. **The officer, not the model, signs off.**

**[Open the judge demo →](https://goldsharon.github.io/AI_Regulate/)** · [Three-agent architecture](https://goldsharon.github.io/AI_Regulate/#architecture) · [LangWatch: retrieved chunks and scores](https://goldsharon.github.io/AI_Regulate/#traces) · [Screenshot gallery](docs/gallery.md) · [Run locally](#run-the-full-app)

The public tour is read-only: follow the screenshots, open the three demo PDFs, and compare the extracted text without a login or API key. Uploads, model calls, officer decisions, and Mailpit run in the local app.

[![Compliance dashboard showing review counts for RBI, SEBI and IRDAI and monitored regulator websites](docs/images/dashboard.png)](https://goldsharon.github.io/AI_Regulate/)

## Three minutes at the judges’ table

| Stop | What to open | What to point out |
|---|---|---|
| **1 · Read the rule** | [Baseline PDF](demo/complaint-rule/generated/01-compensation-baseline.pdf) → [amendment PDF](demo/complaint-rule/generated/02-compensation-amendment.pdf) → [amendment Markdown](demo/complaint-rule/generated/02-compensation-amendment.md) | Both PDFs have a §5.1 on page 1. The old rule says to wait for a customer complaint; the amendment says not to wait. Page and clause survive conversion. |
| **2 · Find the affected control** | [Control register](demo/complaint-rule/generated/control-register.csv) and [extracted findings](demo/complaint-rule/generated/extraction-results.json) | The disputes ledger (**C-303**) still blocks compensation without a complaint ID. **Card Operations** owns the fix. The offline run found the control but left coverage for the officer to decide. |
| **3 · Make a decision** | [Officer review](docs/gallery.md#officer-review) | The assigned officer can edit, reject, or approve with a comment. Approving an actionable gap creates an owner task and a Mailpit notification. It does **not** mean the ledger has been fixed. |
| **4 · Ask the employee’s question** | [Q&A rehearsal](docs/judge-demo.md#walk-through-the-screens) | “Do we need a complaint before crediting compensation?” In the rehearsal, sign-off alone leaves the answer at **v1**. Only the published **v2** snapshot changes it. |

**Try it locally:** upload the baseline to the RBI mailbox first. When uploading the amendment, select the baseline under **Compare with an earlier document**. The [third circular](demo/complaint-rule/generated/03-dispute-portal.pdf) covers two independent dispute-portal obligations; upload it without a predecessor. All three are fictional. RBI is the demo routing destination, not their issuer.

## What makes it agentic?

The regulatory agent receives clause-sized pieces of Markdown, a small policy and control register, and an optional earlier document. In live mode, Azure GPT-4.1 proposes who must act, what they must do, the timing, a control mapping, and an action. Code checks the quoted wording and control IDs. Optional pgvector results suggest related passages; similarity alone never establishes a change in the rule. In offline mode, deterministic rules replace the model and can return **needs clarification**.

[![Architecture: PDF to Markdown, obligation extraction, evidence checks and department review](docs/architecture/copilot-architecture.png)](docs/architecture.md)

| Employee Q&A | Personal-data discovery | Officer workflow |
|---|---|---|
| [![Policy assistant displaying a handbook citation](docs/images/policy-assistant.png)](docs/gallery.md#employee-qa) | [![Schema scan listing fields to review](docs/images/personal-data-discovery.png)](docs/gallery.md#personal-data-discovery) | [![Officer decision form and review comment](docs/images/rbi-review-ready.jpg)](docs/gallery.md#officer-review) |
| Answers from published handbook passages and cites a section, or says it cannot support an answer. | Reads table names, column names and types—not customer rows. A flagged field is a candidate for review. | Shows the cited clause beside the internal evidence. The department inbox keeps pending and rejected items; sign-offs appear in the approved register. |

## LangWatch: what happened inside the model run?

**How we validate an agent action:** OpenTelemetry records each instrumented step as a *span* in LangWatch. Read the step’s input, see which tool ran, and compare its output with the original evidence. A successful tool call tells us it ran, not that its interpretation was right. The Ragas and DeepEval results are a second check; only the officer’s decision in the audit trail is a sign-off.

In one employee Q&A trace, retrieval returned **four handbook sections**: `HB-04 §1`, `HB-03 §2`, `HB-02 §1`, and `HB-03 §1`. The answer cited only **HB-04 §1**, the section on customer records in Mossquill Desk. The verification step matched the quote; the two evaluators still gave different scores.

| Run read back from LangWatch | Recorded result | What it tells a judge |
|---|---|---|
| Employee Q&A | Verified citation; Ragas faithfulness **1.00**; custom DeepEval evidence score **0.75**; advisory score **75/100** | Finding the exact quote is not the same as judging the complete answer. |
| Regulatory finding evaluation | Ragas **0.14**; DeepEval **0.64**; advisory score **14/100** | The evaluators found weak support for the interpretation. Neither score approves or rejects the finding. |
| Personal-data discovery | **6/6** fields classified, **4** flagged; schema G-Eval **1.00** | This measures one run on a small schema. It does not establish precision or recall. |

[See the four LangWatch screenshots and what to check in each →](https://goldsharon.github.io/AI_Regulate/#traces) · [Inspect the sanitized trace summary](docs/trace-summary.json) · [How scoring is calculated](docs/runbook.md#trust-and-observability) · [Trace instrumentation](tracing.py)

## How do we know it is good?

- **Can the officer reopen the evidence?** The [intake test](tests/check-markdown-intake.py) checks that quotes survive PDF → Markdown conversion, that an amendment retains its prior quote, and that re-uploading the same source does not duplicate findings.
- **Can the wrong person sign off?** The [review test](tests/check-signoff.py) exercises approval and rejection from both the desk and email links. It checks department permissions, required comments, stale revisions and whether an assignment was actually created.
- **What does the trust score mean?** For a live judged finding or Q&A answer, the advisory score is the lower of Ragas faithfulness and the custom DeepEval evidence score, expressed out of 100. An unavailable evaluation stays unscored. It is not a probability of legal correctness.

## What we verified on real circulars

We replayed the local parser and **offline** extraction rules against the three [checksum-pinned RBI snapshots](data/catalog.json). These are historical documents, not a current consolidated rulebook.

| Archived RBI circular | PDF pages | Candidate findings | Quotes matched to the source |
|---|---:|---:|---:|
| [Storage of Payment System Data](data/circulars/storage.pdf) | 1 | 6 | 6 |
| [Turn Around Time and customer compensation](data/circulars/tat.pdf) | 5 | 8 | 8 |
| [Online Dispute Resolution System for Digital Payments](data/circulars/odr.pdf) | 4 | 17 | 17 |

**31 of 31 candidate quotes matched; 27 of the 31 coverage decisions were left for clarification.** This checks the evidence behind the candidates the extractor found. It does not measure missed obligations or claim 100% extraction accuracy.

## Run the full app

With Docker Compose and OpenSSL installed, run from the repository root:

```sh
sh start.sh
```

Open the [compliance desk](http://localhost:8080) and [Mailpit](http://localhost:8025). The script generates local passwords in a private `.env`. No provider key is needed for offline regulatory intake. To use Azure chat, embeddings, live judges, or LangWatch, follow the [provider setup](docs/runbook.md#enable-real-providers). Use synthetic internal data; live calls can incur charges.

**Stack:** FastAPI · PostgreSQL with pgvector · React and Tailwind · Docker Compose · Azure OpenAI · LangWatch · Ragas · DeepEval · Mailpit.
