# Judge demo | Does the customer have to complain?

[Dashboard](../README.md) · [Architecture](architecture.md) · [Screenshot gallery](gallery.md) · [Run the app](../README.md#run-the-full-app)

**One question for the demo:** an eligible payment fails, and the customer never files a complaint. Does Card Operations wait or credit compensation? These are fictional circulars about a fictional company, not RBI rules.

| Start with the source | What to check |
|---|---|
| [PDF 1: baseline](../demo/complaint-rule/generated/01-compensation-baseline.pdf) · [Markdown](../demo/complaint-rule/generated/01-compensation-baseline.md) | Page 1, §5.1 says **only after receiving** a complaint. The mock ledger requires a complaint ID. |
| [PDF 2: amendment](../demo/complaint-rule/generated/02-compensation-amendment.pdf) · [Markdown](../demo/complaint-rule/generated/02-compensation-amendment.md) | The same clause now says **without waiting for** a complaint. Control **C-303** still blocks payment. **Card Operations** owns the proposed change. |
| [PDF 3: dispute portal](../demo/complaint-rule/generated/03-dispute-portal.pdf) · [Markdown](../demo/complaint-rule/generated/03-dispute-portal.md) | Two independent clauses distinguish member access (**C-305**) from customer status tracking (**C-306**). |

### Walk through the screens

1. **[Add Source](gallery.md#source-intake).** Upload the baseline first. For the amendment, select the baseline as the earlier document. A finding retains both a PDF page and a Markdown clause reference.
2. **[Officer review](gallery.md#officer-review).** Compare the clause with the control, read the proposed action, and record a comment. Approving a gap assigns the owner a task. Rejecting it does not. The [captured local extraction](../demo/complaint-rule/generated/extraction-results.json) shows four verified quotes; offline triage left their coverage for the officer to clarify.
3. **[Employee Q&A](gallery.md#employee-qa).** The assistant cites the published handbook, not a pending finding. Signing off the finding does not automatically publish the handbook or complete the system fix.

For a click-through rehearsal without a server, **[download the mock dataset ZIP](../demo/complaint-rule/complaint-rule-demo.zip)**, extract it, and open `start-here.html`. Switch among the baseline, signed-off finding, and published handbook. The answers in that offline rehearsal are prepared examples, not live model calls.
