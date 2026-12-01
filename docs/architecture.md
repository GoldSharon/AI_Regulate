# Three-agent architecture

[Back to the project](../README.md) · [Judge tour](judge-demo.md) · [Editable Mermaid diagram](architecture/copilot-architecture.mmd)

| Agent | Reads | Shows |
|---|---|---|
| **Regulatory change** | PDF clauses converted to Markdown, the internal policy and control register, and an optional earlier circular | Who must do what and by when, a source quote, a possible gap, and an owner action for officer sign-off |
| **Employee policy Q&A** | Approved handbook passages retrieved for the employee’s question | A cited answer, a policy excerpt, or an abstention if no passage supports an answer |
| **Personal-data discovery** | Table names, column names and types from a sample database; no customer rows | Fields to review, with a reason; not a legal classification |

![Regulatory intake: read the circular, interpret the clauses, and show the evidence to the assigned officer](architecture/copilot-architecture.png)

FastAPI handles intake and verifies quote text and control references. PostgreSQL stores source documents, findings, control links, decisions, and tasks. Optional pgvector similarity proposes candidates; it does not decide coverage. React shows the evidence and records the officer’s decision. Mailpit captures department review requests and owner assignments locally.

LangWatch can trace all three agents when configured. Retrieval and model judgments are separate from officer sign-off. See [how scoring and traces work](../README.md#trust-and-observability).
