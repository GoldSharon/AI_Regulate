# Does the customer need to complain?

Everything in this kit is fictional. “RBI” is a routing choice for the demo; none of these documents was issued by RBI. Dates are part of the scenario. Assume an eligible failure detected on 9 October 2026 for the final question.

## Two-minute presentation

Open `start-here.html` after extracting the ZIP. Or open the local live rehearsal at `http://localhost:8081` if the companion service is running. The HTML file replays two prepared examples; the live rehearsal runs the app's actual handbook lookup against isolated fixtures. Neither changes the main app.

1. **Before:** Ask “Do we need a customer complaint before crediting compensation for an eligible failed transaction?” Point to **HB-02 §1 · v1**: yes. The mock ledger enforces it too.
2. **Finding signed off:** Read **SIM-PAY-02 §5.1, p. 1**. The new circular removes the complaint prerequisite. Card Operations must update handbook wording and the ledger. The scenario shows the officer’s sign-off, *not* a publication; ask the identical question and it still cites v1.
3. **Handbook published:** Switch to the published snapshot. Ask again. The answer now cites **HB-02 §1 · v2** and says not to wait for a complaint. The ledger action is still open. Switch to “Try the unchanged policy”: dispute portal access still cites **HB-03 §1 · v1**.

These controls select snapshots for rehearsal. They are not sign-off or publish buttons for the main app. Offline answers are provided only for the two built-in questions. In live lookup, other questions are matched lexically; it is not an Azure-generated answer or a legal assessment.

## Files and live intake

- `01-compensation-baseline.pdf` and `02-compensation-amendment.pdf`: compare §5.1 in the old and new rule. `03-dispute-portal.pdf`: two independent obligations, one covered and one partial.
- `handbook-v1.pdf` and `handbook-v2-proposed.pdf`: three sections, one changed. `control-register.csv`: baseline evidence, control, system and owner. `case.json`: machine-readable source of all fixture data.
- `expected-findings.json`: four **human-labelled** expected results. Use this to check extraction and mapping, not as an input to the agent. The PDFs are text-based and contain exact page/clause references.
- To exercise actual intake: **Compliance officer → Add Source → PDF document → Upload a PDF**. Choose **RBI**, use the SIM ID plus title, and upload the baseline before the amendment. For the amendment, select the baseline in **Compare with an earlier document**. Upload the portal circular without a predecessor. This creates real demo findings and review emails in the workspace you use. Upload only the three circulars here, not the handbook PDFs. The stock workspace has its own handbook; this kit does not replace it. Offline triage may return “Needs clarification” for custom PDFs. Do not present the answer key as live AI output.
