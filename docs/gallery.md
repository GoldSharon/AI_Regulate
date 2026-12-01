# Screenshot gallery

[Back to the project](../README.md) · [Judge tour](judge-demo.md)

These are static demo captures. Counts, findings and model availability can differ in a fresh local installation.

## Dashboard

Check pending, approved and rejected findings by department, then inspect monitored websites.

![Department dashboard and website monitoring](images/dashboard.png)

## Source intake

Choose a PDF or regulator website and route the document to the right department.

![PDF intake and department routing](images/add-source.png)

## Officer review

Check the source, edit the interpretation, and leave a decision comment before assigning work.

![Officer form with interpretation, owner, target date and decision comment](images/rbi-review-ready.jpg)

## Employee Q&A

Each supported answer links back to the approved handbook passage.

![Employee policy assistant with handbook citation](images/policy-assistant.png)

## Personal-data discovery

Inspect schema-level flags without reading customer records.

![Personal-data discovery and field classifications](images/personal-data-discovery.png)

## LangWatch inputs and outputs

[Follow the validation walkthrough](https://goldsharon.github.io/AI_Regulate/#traces). Open a cropped trace to inspect its recorded input and output:

- [Regulatory intake: duplicate circular, 17 existing findings](images/langwatch-intake.png)
- [Employee Q&A: Mossquill Desk question and answer](images/langwatch-qa.png)
- [Finding evaluation: verified source, but advisory score 14/100](images/langwatch-finding.png)
- [Schema discovery: six fields, four flagged](images/langwatch-discovery.png)
