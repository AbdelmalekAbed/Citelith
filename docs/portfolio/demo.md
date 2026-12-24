# 30 days or 45? A Citelith walkthrough

[Project overview](../../README.md) · [Architecture](architecture.md) · [Setup](../setup.md)

A supplier agreement and its amendment give different payment periods. Find both clauses, then check which invoices each one covers.

Atlas Procurement, Larkfield Components and every document here are fictional.

## Prepare the workspace

Sign in with a local account, choose **Create workspace** and name it `Atlas Procurement`. You need an Owner or Admin role to upload and index documents.

| Document | Contents |
| --- | --- |
| Supplier Agreement AP-2025-014.pdf | Payment, delivery and contract term, across two pages |
| Payment Terms Amendment.docx | A new payment period for later invoices |
| Quarterly Operations Report.pdf | Orders and delivery performance |
| Employee Reimbursement Policy.docx | Expense claims and repayment |
| Vendor Onboarding Procedure.md | Checks before a first purchase order |
| Information Security Guidelines.txt | Accounts, devices and supplier information |

The files are not in the repository. To follow the main example, save these excerpts as two UTF-8 `.txt` files. Your scores and source locations will differ from the PDF and DOCX versions shown below.

**Supplier Agreement AP-2025-014**

```text
Supplier Agreement AP-2025-014
Atlas Procurement (Buyer) and Larkfield Components (Supplier)
1. Payment terms
1.1 The Buyer will pay each undisputed invoice within 30 calendar days of receipt.
```

**Payment Terms Amendment**

```text
Payment Terms Amendment
Amends Supplier Agreement AP-2025-014
1. Revised payment period
For invoices received on or after 1 January 2026, the Buyer will pay each undisputed invoice within 45 calendar days of receipt. This replaces clause 1.1.
2. Earlier invoices
Invoices received before 1 January 2026 keep the original payment period.
```

Upload each file, then choose **Inspect text**, **Extract text** and **Index document**. Lexical search is ready at this point. For the other modes, start the [local CPU worker](../embedding-worker.md#provision-and-operate) and choose **Generate embeddings** for each document.

![Overview of the Atlas Procurement workspace with six of six documents searchable by keyword](screenshots/overview-desktop.png)

[See the full document library](screenshots/library-desktop.png) or the [workspace list on a phone-sized screen](screenshots/workspaces-mobile.png).

## Search in three modes

Open **Search** and ask `How long do we have to pay a supplier invoice?` in each mode. The captured run returned these top results:

| Mode | Rank 1 | Rank 2 |
| --- | --- | --- |
| Lexical | Supplier Agreement | Payment Terms Amendment |
| Semantic | Payment Terms Amendment | Supplier Agreement |
| Hybrid | Supplier Agreement | Payment Terms Amendment |

Lexical and Semantic put the two documents in opposite orders, so their Hybrid scores tied. The order of tied results says nothing about which clause applies. Each mode also returned three less relevant passages below them.

![Hybrid search with the agreement and amendment in the first two positions](screenshots/hybrid-search.png)

If Citelith reports too many requests, wait a few seconds and search again. The [retrieval guide](../retrieval.md) explains ranking and missing coverage.

## Check where the words came from

Open **Evidence Discovery**, ask `What are the payment terms for undisputed invoices?` and select **Find evidence**. The amendment ranked first and the agreement second. Expand **Source locations** to see the structural positions behind a passage. In the amendment, the 45-day clause is paragraph 4.

![Evidence Discovery with the amendment ranked first and its source locations expanded](screenshots/evidence-discovery.png)

## Compare the clauses

Select **Compare** on both passages, then **Compare selected**.

![The amendment and the agreement side by side, showing 45 and 30 calendar days](screenshots/source-comparison.png)

| Source | Payment period | Applies to |
| --- | --- | --- |
| Supplier Agreement, clause 1.1 | 30 calendar days | Invoices received before 1 January 2026 |
| Payment Terms Amendment, section 1 | 45 calendar days | Invoices received on or after 1 January 2026 |

The dates come from the amendment. Citelith shows the passages and leaves this reading to you. Use **Open source** to read the surrounding text before relying on a clause.

## About the screenshots

The six images were captured on 23 December 2026 from the application at revision `87a1d63`, now `d97a786` (`da61f82` before the [commit message cleanup](../publication-notes.md#privacy-and-provenance)), using installed Chrome 159 and Playwright. The files went through the normal upload, extraction, indexing and embedding steps in a disposable database. The pinned local E5 model handled the semantic and hybrid queries. Responses were not mocked and the images were not edited or cropped.

Search and Evidence Discovery were captured at 1920×1080. Overview, the library and the comparison use 1440×900, and the workspace list uses 390×844. The other two workspaces in that list are empty.

This walkthrough shows one small example. See the [evaluation results](../../README.md#retrieval-results) for measured retrieval quality and its limits.
