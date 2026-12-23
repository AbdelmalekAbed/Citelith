# Nine or ten? A Citelith walkthrough

[Project overview](../../README.md) · [Architecture](architecture.md) · [Setup](../setup.md)

Two fictional files disagree about when the archive opens. Try finding both passages, then check what each source actually says.

## Start a workspace

Sign in with a local account and choose **Create workspace**. Use an Owner or Admin account for uploads and indexing.

![Citelith desktop workspace list with the Create workspace action](screenshots/workspaces-desktop.png)

[View the mobile workspace screen](screenshots/workspaces-mobile.png)

*These desktop and mobile captures come from the [P5.2d.2 branding review](../reports/P5.2d.2-citelith-publication-report.md). Chrome rendered the Citelith UI with intercepted readiness, session and workspace responses. The empty state illustrates navigation only.*

## Try lexical search first

Save the following fictional examples as two local UTF-8 files.

**Aster.txt**

```text
The Larch team can run the Aster clock dry test.
The wet test is next Thursday.
The archive opens at nine.
```

**Archive.md**

```text
The archive opens at ten.
Visitors must register at reception.
```

Upload each file. Choose **Inspect text**, **Extract text**, then **Index document**. Under **Search workspace**, select **Lexical** and search for `archive`. Inspect the source locations for both mentions. The relevant sentences appear on line 3 of Aster.txt and line 1 of Archive.md.

## Search by meaning

Start the [local CPU worker](../embedding-worker.md#provision-and-operate) with the separately provisioned runtime and weights. Choose **Generate embeddings** for each document. Keep the session active until both finish. Check that semantic coverage includes both indexed documents.

Try **Semantic** and **Hybrid** in **Search workspace** with the same question, `What time does the archive open?` Compare their rankings. They can agree. The [retrieval guide](../retrieval.md) explains how each mode handles missing coverage.

Under **Evidence discovery**, ask `Who can run the Aster dry test and when is its next slot?` and select **Find evidence**. The passage names the Larch team. Read the next sentence carefully. Thursday refers to the wet test. The dry test date remains unknown.

![Historical semantic results with two indexed documents and the Aster passage expanded](screenshots/evidence-discovery.png)

## Compare the sources

Ask `What time does the archive open?` again in **Evidence discovery**. Select **Compare** on both passages and choose **Compare selected**. On a narrow screen the cards stack. Use **Open source** to inspect the surrounding text and **Back to search** to return.

![Historical comparison showing nine in Aster.txt and ten in Archive.md](screenshots/source-comparison.png)

Neither passage establishes which schedule is current. Check the authority and date of the original documents before acting.

*Both results images are unmodified P3.1-E crops from the fictional [discovery](../reports/P3.1-E-discovery.png) and [comparison](../reports/P3.1-E-compare.png) examples. They show two different queries in the historical interface. The walkthrough uses their visible text. Rankings can vary. No separate Hybrid results screen was captured.*
