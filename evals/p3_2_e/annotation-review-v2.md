# Evidoc · P3.2-E · Annotation review v2

Production inventory and validation passed: {'documents': 30, 'chunks': 94, 'multi_chunk': 21, 'five_plus': 10, 'gold_spans': 81, 'context_spans': 27}.

CR-01 (2026-12-16): Q68 no longer accepts spool-b [1439,1461) as sufficient evidence. That row lists parcel credits, and no source equates credits with delivered parcels. spool-a [3415,3524) is retained and the rationale is updated. Q68 loses its 'alternative' tag. Every other question, span, source, partition and setting is identical to v1, which remains frozen.

Synthetic sources only. No held-out requests. Each partition has 40 cases in five independent families, with 20 queries per language. Review meaning, completeness, alternatives, ambiguity and leakage before authorizing any held-out run.

Offsets count Unicode code points [start,end), including line breaks. JSON strings preserve embedded newlines. Groups are required together. Spans within one group are alternatives. Grades: 3 sufficient alone, 2 required component, 1 related only, 0 unlabelled. Grade 1 never earns answer credit. Source text follows the questions.

## Q01 · development · vellum · en · direct · en-en, location

Where does Vellum file the signed practice log?

sufficient — The filing instruction names the cabinet.

**Group 1** · vellum-a · [5215,5265) · grade 3

```json
["File the signed practice log in the cedar cabinet.", [{"kind": "line", "number": 93, "start": 5197, "end": 5484, "original_line_byte_start": 5209, "original_line_byte_end": 5496, "intersection_start": 5215, "intersection_end": 5265}]]
```

## Q02 · development · vellum · fr · paraphrase · fr-en

Chez Vellum, comment remettre à plat une couverture déformée sans abîmer sa surface ?

sufficient — The blotter treatment addresses warping.

**Group 1** · vellum-a · [2724,2790) · grade 3

```json
["For a warped cover, lay the boards between dry blotters overnight.", [{"kind": "line", "number": 48, "start": 2684, "end": 3019, "original_line_byte_start": 2694, "original_line_byte_end": 3029, "intersection_start": 2724, "intersection_end": 2790}]]
```

## Q03 · development · vellum · en · identifier · en-en, alternative

Which Vellum stock code should I quote to replace a folding guide?

sufficient — Both versions identify the guide rather than the mat.

**Group 1** · vellum-b · [221,275) · grade 3

```json
["For replacement folding guides use stock code VG-204B.", [{"kind": "line", "number": 3, "start": 221, "end": 462, "original_line_byte_start": 221, "original_line_byte_end": 463, "intersection_start": 221, "intersection_end": 275}]]
```

**Group 1** · vellum-c · [208,257) · grade 3

```json
["Replacement folding guides are listed as\nVG-204B.", [{"end": 257, "kind": "page", "page": 1, "start": 0, "intersection_start": 208, "intersection_end": 257}]]
```

## Q04 · development · vellum · fr · numeric_date · fr-en

Combien d’heures de polissage figurent au bilan annuel du banc Swift ?

sufficient — Annual total on the named bench line.

**Group 1** · vellum-b · [1108,1131) · grade 3

```json
["Swift   polishing   409", [{"kind": "line", "number": 26, "start": 1108, "end": 1132, "original_line_byte_start": 1131, "original_line_byte_end": 1156, "intersection_start": 1108, "intersection_end": 1131}]]
```

## Q05 · development · vellum · en · multi · en-en, within_source, location, pricing

At Vellum, where do I get linen thread and what must I bring to earn the brass stamp?

sufficient — Supply point and qualifying work are separate rules.

**Group 1** · vellum-a · [199,241) · grade 2

```json
["Only the folding room issues linen thread.", [{"kind": "line", "number": 3, "start": 62, "end": 448, "original_line_byte_start": 64, "original_line_byte_end": 453, "intersection_start": 199, "intersection_end": 241}]]
```

**Group 2** · vellum-a · [2833,2913) · grade 2

```json
["To qualify for the brass stamp, bring two sewn notebooks to the finishing tutor.", [{"kind": "line", "number": 48, "start": 2684, "end": 3019, "original_line_byte_start": 2694, "original_line_byte_end": 3029, "intersection_start": 2833, "intersection_end": 2913}]]
```

## Q06 · development · vellum · fr · unsupported · fr-en

Quelle est la date limite pour rendre les livres de la bibliothèque de Vellum ?

insufficient — A claim deadline and changing shelf hours give no loan return date.

**Distractor** · vellum-b · [353,410) · grade 1

```json
["The course office accepts expense claims through 19 June.", [{"kind": "line", "number": 3, "start": 221, "end": 462, "original_line_byte_start": 221, "original_line_byte_end": 463, "intersection_start": 353, "intersection_end": 410}]]
```

**Distractor** · vellum-b · [38,91) · grade 1

```json
["The student lending shelf closes at 16:15 on Fridays.", [{"kind": "line", "number": 2, "start": 38, "end": 221, "original_line_byte_start": 38, "original_line_byte_end": 221, "intersection_start": 38, "intersection_end": 91}]]
```

**Distractor** · vellum-c · [38,91) · grade 1

```json
["The student lending shelf closes at 17:15 on Fridays.", [{"end": 257, "kind": "page", "page": 1, "start": 0, "intersection_start": 38, "intersection_end": 91}]]
```

## Q07 · development · vellum · fr · direct · fr-en

Qui garde la clé de l’armoire en cèdre chez Vellum ?

sufficient — The porter is assigned custody immediately after the cabinet instruction.

**Group 1** · vellum-a · [5215,5310) · grade 3

```json
["File the signed practice log in the cedar cabinet. The cabinet key stays with the night porter.", [{"kind": "line", "number": 93, "start": 5197, "end": 5484, "original_line_byte_start": 5209, "original_line_byte_end": 5496, "intersection_start": 5215, "intersection_end": 5310}]]
```

## Q08 · development · vellum · en · conflict · en-en, across_sources

How do the two Vellum circulars differ on Friday closing time for the student lending shelf?

conflicting — Both posted hours are needed, one from each edition.

**Group 1** · vellum-b · [38,91) · grade 2

```json
["The student lending shelf closes at 16:15 on Fridays.", [{"kind": "line", "number": 2, "start": 38, "end": 221, "original_line_byte_start": 38, "original_line_byte_end": 221, "intersection_start": 38, "intersection_end": 91}]]
```

**Group 2** · vellum-c · [38,91) · grade 2

```json
["The student lending shelf closes at 17:15 on Fridays.", [{"end": 257, "kind": "page", "page": 1, "start": 0, "intersection_start": 38, "intersection_end": 91}]]
```

## Q09 · development · jonc · fr · direct · fr-fr, location

Où déposer les pinces après le démontage chez Jonc ?

sufficient — The return step specifies a locker.

**Group 1** · jonc-a · [4995,5065) · grade 3

```json
["Après le démontage, déposer les pinces dans le casier des machinistes.", [{"kind": "line", "number": 58, "start": 4995, "end": 5311, "original_line_byte_start": 5172, "original_line_byte_end": 5497, "intersection_start": 4995, "intersection_end": 5065}]]
```

## Q10 · development · jonc · en · paraphrase · en-fr

At Jonc, what can hold a split seam together until wardrobe staff arrive?

sufficient — Temporary mechanical repair during setup.

**Group 1** · jonc-a · [2605,2696) · grade 3

```json
["Si une couture lâche pendant le montage, poser une pince de scène et appeler la costumerie.", [{"kind": "line", "number": 30, "start": 2584, "end": 2884, "original_line_byte_start": 2675, "original_line_byte_end": 2983, "intersection_start": 2605, "intersection_end": 2696}]]
```

## Q11 · development · jonc · fr · identifier · fr-fr, literal_digits

Sur quel sol le chariot JC-19 est-il autorisé ?

sufficient — Parquet is specific to this model.

**Group 1** · jonc-b · [382,421) · grade 3

```json
["Le modèle JC-19 est réservé au parquet.", [{"end": 485, "kind": "paragraph", "block": 4, "start": 345, "paragraph": 4, "intersection_start": 382, "intersection_end": 421}]]
```

## Q12 · development · jonc · en · numeric_date · en-fr, pricing

What is the overnight transport charge per trip at Jonc?

sufficient — Night rate is distinct from either morning rate.

**Group 1** · jonc-b · [219,266) · grade 3

```json
["Le transport de nuit coûte 68 euros par trajet.", [{"end": 345, "kind": "paragraph", "block": 3, "start": 168, "paragraph": 3, "intersection_start": 219, "intersection_end": 266}]]
```

## Q13 · development · jonc · fr · multi · fr-fr, within_source, location

Pour une toile peinte chez Jonc, quel justificatif faut-il au départ et où sèchent les housses humides au retour ?

sufficient — Pickup and drying rules occur at opposite ends.

**Group 1** · jonc-a · [180,254) · grade 2

```json
["Pour retirer une toile peinte, présenter le bon rose au quai des artistes.", [{"kind": "line", "number": 2, "start": 46, "end": 428, "original_line_byte_start": 49, "original_line_byte_end": 441, "intersection_start": 180, "intersection_end": 254}]]
```

**Group 2** · jonc-a · [5066,5114) · grade 2

```json
["Les housses humides sèchent sur la galerie nord.", [{"kind": "line", "number": 58, "start": 4995, "end": 5311, "original_line_byte_start": 5172, "original_line_byte_end": 5497, "intersection_start": 5066, "intersection_end": 5114}]]
```

## Q14 · development · jonc · en · unsupported · en-fr

What extra amount does Jonc charge for a vehicle for long packages?

insufficient — An adapted vehicle is required but neither ordinary fare specifies its surcharge.

**Distractor** · jonc-b · [267,344) · grade 1

```json
["Pour les colis longs, demander un véhicule adapté avant de valider le trajet.", [{"end": 345, "kind": "paragraph", "block": 3, "start": 168, "paragraph": 3, "intersection_start": 267, "intersection_end": 344}]]
```

**Distractor** · jonc-b · [168,218) · grade 1

```json
["La livraison en matinée coûte 42 euros par trajet.", [{"end": 345, "kind": "paragraph", "block": 3, "start": 168, "paragraph": 3, "intersection_start": 168, "intersection_end": 218}]]
```

**Distractor** · jonc-c · [871,921) · grade 1

```json
["La livraison en matinée coûte 46 euros par trajet.", [{"end": 1060, "kind": "page", "page": 2, "start": 839, "intersection_start": 871, "intersection_end": 921}]]
```

## Q15 · development · jonc · en · direct · en-fr

Which entrance do the vans with blue triangles use under the revised Jonc schedule?

sufficient — The revised grid includes the routing instruction.

**Group 1** · jonc-c · [922,995) · grade 3

```json
["Les fourgons marqués d’un triangle bleu passent par le portail extérieur.", [{"end": 1060, "kind": "page", "page": 2, "start": 839, "intersection_start": 922, "intersection_end": 995}]]
```

## Q16 · development · jonc · fr · conflict · fr-fr, across_sources

Quels prix de livraison en matinée figurent sur les deux grilles de mars de Jonc ?

conflicting — The two March grids disagree on the same journey.

**Group 1** · jonc-b · [168,218) · grade 2

```json
["La livraison en matinée coûte 42 euros par trajet.", [{"end": 345, "kind": "paragraph", "block": 3, "start": 168, "paragraph": 3, "intersection_start": 168, "intersection_end": 218}]]
```

**Group 2** · jonc-c · [871,921) · grade 2

```json
["La livraison en matinée coûte 46 euros par trajet.", [{"end": 1060, "kind": "page", "page": 2, "start": 839, "intersection_start": 871, "intersection_end": 921}]]
```

## Q17 · development · brine · en · direct · en-en

Which lid mark identifies a filled tasting jar at Brine Kitchen?

sufficient — Green marks tasting stock.

**Group 1** · brine-a · [54,106) · grade 3

```json
["A filled tasting jar carries a green dot on the lid.", [{"kind": "line", "number": 2, "start": 54, "end": 407, "original_line_byte_start": 55, "original_line_byte_end": 409, "intersection_start": 54, "intersection_end": 106}]]
```

## Q18 · development · brine · fr · paraphrase · fr-en

À Brine Kitchen, comment retrouver le numéro du lot devenu illisible sur une caisse ?

sufficient — Packing strip is the recovery method.

**Group 1** · brine-a · [1982,2056) · grade 3

```json
["A faded lot mark can be recovered from the packing strip inside the crate.", [{"kind": "line", "number": 29, "start": 1968, "end": 2290, "original_line_byte_start": 1984, "original_line_byte_end": 2307, "intersection_start": 1982, "intersection_end": 2056}]]
```

## Q19 · development · brine · fr · identifier · fr-en, literal_digits

À quoi sert le lot BR-070 chez Brine Kitchen ?

sufficient — The photo studio allocation is explicit.

**Group 1** · brine-b · [205,238) · grade 3

```json
["BR-070 stays in the photo studio.", [{"kind": "line", "number": 3, "start": 168, "end": 401, "original_line_byte_start": 168, "original_line_byte_end": 401, "intersection_start": 205, "intersection_end": 238}]]
```

## Q20 · development · brine · en · numeric_date · en-en

How many tokens cover the Brine promotional banner deposit?

sufficient — Deposit is specified for the banner.

**Group 1** · brine-b · [292,333) · grade 3

```json
["A deposit of 29 tokens covers the banner.", [{"kind": "line", "number": 3, "start": 168, "end": 401, "original_line_byte_start": 168, "original_line_byte_end": 401, "intersection_start": 292, "intersection_end": 333}]]
```

## Q21 · development · brine · fr · multi · fr-en, within_source, location

Chez Brine Kitchen, où placer les produits de présentation ouverts et comment marquer les lots cadeaux ?

sufficient — Display handling and promotional marking are independent.

**Group 1** · brine-a · [253,304) · grade 2

```json
["Move opened display stock to the photography shelf.", [{"kind": "line", "number": 2, "start": 54, "end": 407, "original_line_byte_start": 55, "original_line_byte_end": 409, "intersection_start": 253, "intersection_end": 304}]]
```

**Group 2** · brine-a · [4217,4259) · grade 2

```json
["Mark gift bundles with the crescent punch.", [{"kind": "line", "number": 58, "start": 4163, "end": 4453, "original_line_byte_start": 4195, "original_line_byte_end": 4485, "intersection_start": 4217, "intersection_end": 4259}]]
```

## Q22 · development · brine · en · unsupported · en-en

What time does the Brine corner stall open to the public on its first day?

insufficient — Stock acceptance dates give no public opening hour.

**Distractor** · brine-b · [40,82) · grade 1

```json
["The corner stall takes stock from 8 April.", [{"kind": "line", "number": 2, "start": 40, "end": 168, "original_line_byte_start": 40, "original_line_byte_end": 168, "intersection_start": 40, "intersection_end": 82}]]
```

**Distractor** · brine-b · [83,167) · grade 1

```json
["Staff at the centre stall may collect stock from 6 April, before the public opening.", [{"kind": "line", "number": 2, "start": 40, "end": 168, "original_line_byte_start": 40, "original_line_byte_end": 168, "intersection_start": 83, "intersection_end": 167}]]
```

**Distractor** · brine-c · [54,96) · grade 1

```json
["The corner stall takes stock from 9 April.", [{"end": 97, "row": 1, "cell": 2, "kind": "cell", "block": 2, "start": 54, "table": 1, "paragraph": 1, "intersection_start": 54, "intersection_end": 96}]]
```

## Q23 · development · brine · fr · direct · fr-en, location

Où range-t-on le poinçon chez Brine Kitchen ?

sufficient — The storage place follows the bundle instruction.

**Group 1** · brine-a · [4260,4318) · grade 3

```json
["The punch is kept in the blue tin under the label printer.", [{"kind": "line", "number": 58, "start": 4163, "end": 4453, "original_line_byte_start": 4195, "original_line_byte_end": 4485, "intersection_start": 4260, "intersection_end": 4318}]]
```

## Q24 · development · brine · en · conflict · en-en, across_sources

Which two dates are given for the corner stall to start taking Brine stock in spring?

conflicting — The amendment changes the date for the same stall.

**Group 1** · brine-b · [40,82) · grade 2

```json
["The corner stall takes stock from 8 April.", [{"kind": "line", "number": 2, "start": 40, "end": 168, "original_line_byte_start": 40, "original_line_byte_end": 168, "intersection_start": 40, "intersection_end": 82}]]
```

**Group 2** · brine-c · [54,96) · grade 2

```json
["The corner stall takes stock from 9 April.", [{"end": 97, "row": 1, "cell": 2, "kind": "cell", "block": 2, "start": 54, "table": 1, "paragraph": 1, "intersection_start": 54, "intersection_end": 96}]]
```

## Q25 · development · tissel · fr · direct · fr-fr

Quels essayages sont suspendus par le groupe Tissel ?

sufficient — The suspension concerns a named morning.

**Group 1** · tissel-a · [134,193) · grade 3

```json
["Le groupe décide de suspendre les essayages du lundi matin.", [{"kind": "line", "number": 3, "start": 75, "end": 428, "original_line_byte_start": 79, "original_line_byte_end": 443, "intersection_start": 134, "intersection_end": 193}]]
```

## Q26 · development · tissel · en · paraphrase · en-fr

How can Tissel check shoulder fit for a customer who cannot come in?

sufficient — A reference jacket substitutes for the visit.

**Group 1** · tissel-a · [2923,3016) · grade 3

```json
["Si le client ne peut pas venir, utiliser la veste témoin pour repérer les écarts aux épaules.", [{"kind": "line", "number": 48, "start": 2843, "end": 3132, "original_line_byte_start": 2875, "original_line_byte_end": 3173, "intersection_start": 2923, "intersection_end": 3016}]]
```

## Q27 · development · tissel · en · identifier · en-fr

What is the Tissel dye code for Violet de nuit?

sufficient — The adjacent table cells bind colour and code.

**Group 1** · tissel-c · [33,53) · grade 3

```json
["Violet de nuit\nV-332", [{"end": 48, "row": 1, "cell": 2, "kind": "cell", "block": 2, "start": 33, "table": 1, "paragraph": 1, "intersection_start": 33, "intersection_end": 48}, {"end": 54, "row": 1, "cell": 3, "kind": "cell", "block": 2, "start": 48, "table": 1, "paragraph": 1, "intersection_start": 48, "intersection_end": 53}]]
```

## Q28 · development · tissel · fr · numeric_date · fr-fr, pricing

Quel est le montant de la consigne des supports en bois chez Tissel ?

sufficient — The wooden supports have their own deposit.

**Group 1** · tissel-a · [5640,5705) · grade 3

```json
["Les supports en bois sont remis contre une consigne de 18 jetons.", [{"kind": "line", "number": 93, "start": 5577, "end": 5882, "original_line_byte_start": 5632, "original_line_byte_end": 5943, "intersection_start": 5640, "intersection_end": 5705}]]
```

## Q29 · development · tissel · en · multi · en-fr, across_sources

At Tissel what triggers remeasurement and who signs off an urgent supply slip?

sufficient — Two departments handle these decisions.

**Group 1** · tissel-a · [2843,2922) · grade 2

```json
["Une erreur de taille sur un bon imprimé entraîne une nouvelle prise de mesures.", [{"kind": "line", "number": 48, "start": 2843, "end": 3132, "original_line_byte_start": 2875, "original_line_byte_end": 3173, "intersection_start": 2843, "intersection_end": 2922}]]
```

**Group 2** · tissel-b · [944,1003) · grade 2

```json
["Pour une demande urgente faire viser la fiche par la coupe.", [{"kind": "line", "number": 27, "start": 739, "end": 1004, "original_line_byte_start": 772, "original_line_byte_end": 1045, "intersection_start": 944, "intersection_end": 1003}]]
```

## Q30 · development · tissel · fr · unsupported · fr-fr

À quelle heure exacte le magasin de fournitures Tissel ouvre-t-il son rideau intérieur ?

insufficient — The relative opening time lacks a clock time for the first break.

**Distractor** · tissel-b · [1004,1077) · grade 1

```json
["Le magasin ouvre le rideau intérieur dix minutes avant la première pause.", [{"kind": "line", "number": 28, "start": 1004, "end": 1160, "original_line_byte_start": 1045, "original_line_byte_end": 1206, "intersection_start": 1004, "intersection_end": 1077}]]
```

## Q31 · development · tissel · fr · paraphrase · fr-fr

Que faut-il mettre de côté avant de recolorer une pièce passée chez Tissel ?

sufficient — A fabric sample must survive the dye bath.

**Group 1** · tissel-c · [54,122) · grade 3

```json
["Pour un article décoloré, conserver un carré du tissu avant le bain.", [{"end": 162, "kind": "paragraph", "block": 3, "start": 54, "paragraph": 2, "intersection_start": 54, "intersection_end": 122}]]
```

## Q32 · development · tissel · en · unsupported · en-fr

How long is Tissel's warranty on alterations?

insufficient — A new file on warranty return is mentioned without a period.

**Distractor** · tissel-b · [85,134) · grade 1

```json
["Le retour sous garantie ouvre un nouveau dossier.", [{"kind": "line", "number": 1, "start": 0, "end": 135, "original_line_byte_start": 0, "original_line_byte_end": 140, "intersection_start": 85, "intersection_end": 134}]]
```

## Q33 · development · orbit · en · direct · en-en, location

Where are Orbit rehearsal room keys collected?

sufficient — The stair location is specified.

**Group 1** · orbit-c · [28,94) · grade 3

```json
["The caretaker collects rehearsal room keys at the south staircase.", [{"end": 193, "kind": "page", "page": 1, "start": 0, "intersection_start": 28, "intersection_end": 94}]]
```

## Q34 · development · orbit · fr · paraphrase · fr-en

Quelle première intervention tenter chez Orbit si le câble du piano provoque un bourdonnement ?

sufficient — Changing the lead precedes escalation.

**Group 1** · orbit-a · [2837,2948) · grade 3

```json
["For a hum that follows the piano cable, swap the lead at the stage end before escalating to the recording team.", [{"kind": "line", "number": 48, "start": 2719, "end": 2994, "original_line_byte_start": 2721, "original_line_byte_end": 2996, "intersection_start": 2837, "intersection_end": 2948}]]
```

## Q35 · development · orbit · en · identifier · en-en, literal_digits

What item does OH-52 designate at Orbit Halls?

sufficient — The adjacent bodypack has a different final character.

**Group 1** · orbit-b · [941,971) · grade 3

```json
["OH-52 is the spare windscreen.", [{"end": 1154, "kind": "paragraph", "block": 28, "start": 906, "paragraph": 28, "intersection_start": 941, "intersection_end": 971}]]
```

## Q36 · development · orbit · fr · numeric_date · fr-en

Pendant combien de jours le bureau du son d’Orbit garde-t-il une copie ?

sufficient — Retention is given in days.

**Group 1** · orbit-a · [5404,5510) · grade 3

```json
["Deliver approved recordings on a numbered memory card. The sound office keeps a duplicate for eleven days.", [{"kind": "line", "number": 93, "start": 5335, "end": 5631, "original_line_byte_start": 5337, "original_line_byte_end": 5633, "intersection_start": 5404, "intersection_end": 5510}]]
```

## Q37 · development · orbit · en · multi · en-en, within_source, pricing

What does Orbit provide for every rehearsal and what must an ensemble submit to request a recording?

sufficient — Included equipment and release are separate clauses.

**Group 1** · orbit-a · [46,115) · grade 2

```json
["The hall operator supplies a talkback microphone for every rehearsal.", [{"kind": "line", "number": 3, "start": 46, "end": 404, "original_line_byte_start": 48, "original_line_byte_end": 406, "intersection_start": 46, "intersection_end": 115}]]
```

**Group 2** · orbit-a · [5335,5403) · grade 2

```json
["A recording request must include a signed release from the ensemble.", [{"kind": "line", "number": 93, "start": 5335, "end": 5631, "original_line_byte_start": 5337, "original_line_byte_end": 5633, "intersection_start": 5335, "intersection_end": 5403}]]
```

## Q38 · development · orbit · fr · unsupported · fr-en, pricing

Chez Orbit, combien coûte la location des retours de scène ?

insufficient — Separate hire and a room price do not specify a monitor price.

**Distractor** · orbit-a · [116,152) · grade 1

```json
["Stage monitors are hired separately.", [{"kind": "line", "number": 3, "start": 46, "end": 404, "original_line_byte_start": 48, "original_line_byte_end": 406, "intersection_start": 116, "intersection_end": 152}]]
```

**Distractor** · orbit-b · [790,862) · grade 1

```json
["The rehearsal room costs 37 credits per hour and includes a music stand.", [{"end": 906, "kind": "paragraph", "block": 27, "start": 724, "paragraph": 27, "intersection_start": 790, "intersection_end": 862}]]
```

## Q39 · development · orbit · en · unsupported · en-en

What is the memory capacity of the numbered recording cards at Orbit?

insufficient — Numbering identifies media without stating storage size.

**Distractor** · orbit-a · [5404,5458) · grade 1

```json
["Deliver approved recordings on a numbered memory card.", [{"kind": "line", "number": 93, "start": 5335, "end": 5631, "original_line_byte_start": 5337, "original_line_byte_end": 5633, "intersection_start": 5404, "intersection_end": 5458}]]
```

## Q40 · development · orbit · fr · unsupported · fr-en

Combien de places assises offre la salle de répétition d’Orbit ?

insufficient — Hourly charges indicate neither floor area nor seating capacity.

**Distractor** · orbit-b · [790,862) · grade 1

```json
["The rehearsal room costs 37 credits per hour and includes a music stand.", [{"end": 906, "kind": "paragraph", "block": 27, "start": 724, "paragraph": 27, "intersection_start": 790, "intersection_end": 862}]]
```

**Distractor** · orbit-b · [724,789) · grade 1

```json
["Small ensembles can reserve a technician for 73 credits per hour.", [{"end": 906, "kind": "paragraph", "block": 27, "start": 724, "paragraph": 27, "intersection_start": 724, "intersection_end": 789}]]
```

## Q41 · held_out · dune · fr · direct · fr-fr

Que désigne le témoin rouge dans la réserve Dune Claire ?

sufficient — Marks the experimental plot limit.

**Group 1** · dune-a · [207,270) · grade 3

```json
["Le témoin rouge désigne la limite de la parcelle expérimentale.", [{"end": 457, "kind": "paragraph", "block": 2, "start": 54, "paragraph": 2, "intersection_start": 207, "intersection_end": 270}]]
```

## Q42 · held_out · dune · en · paraphrase · en-fr

How can a school party at Dune Claire still get to the lookout while the trail is buried?

sufficient — A temporary route bypasses the sand.

**Group 1** · dune-a · [2899,2991) · grade 3

```json
["En attendant la remise en état, les classes rejoignent le belvédère par le chemin du moulin.", [{"end": 3151, "kind": "paragraph", "block": 47, "start": 2849, "paragraph": 26, "intersection_start": 2899, "intersection_end": 2991}]]
```

## Q43 · held_out · dune · en · identifier · en-fr, literal_digits, location

Where may a visitor go with pass DC-44?

sufficient — The garden entitlement is attached to this pass.

**Group 1** · dune-b · [1005,1056) · grade 3

```json
["Le laissez-passer DC-44 ouvre le jardin des essais.", [{"kind": "line", "number": 53, "start": 1005, "end": 1200, "original_line_byte_start": 1025, "original_line_byte_end": 1223, "intersection_start": 1005, "intersection_end": 1056}]]
```

## Q44 · held_out · dune · fr · numeric_date · fr-fr

Combien de temps dure l’atelier des herbiers à Dune Claire ?

sufficient — Includes the dryer presentation.

**Group 1** · dune-b · [924,1004) · grade 3

```json
["L’atelier des herbiers dure 55 minutes, dont une courte présentation du séchoir.", [{"kind": "line", "number": 52, "start": 791, "end": 1005, "original_line_byte_start": 799, "original_line_byte_end": 1025, "intersection_start": 924, "intersection_end": 1004}]]
```

## Q45 · held_out · dune · fr · multi · fr-fr, within_source

À Dune Claire, depuis quel endroit faut-il lire les piquets et quel document exige la pépinière pour les plants ?

sufficient — Field practice and transfer paperwork are independent.

**Group 1** · dune-a · [125,206) · grade 2

```json
["Lire les piquets depuis la passerelle pour éviter de piétiner les jeunes pousses.", [{"end": 457, "kind": "paragraph", "block": 2, "start": 54, "paragraph": 2, "intersection_start": 125, "intersection_end": 206}]]
```

**Group 2** · dune-a · [4036,4139) · grade 2

```json
["Pour recevoir les plants, la pépinière demande la carte de provenance et non le ticket du transporteur.", [{"end": 4251, "kind": "paragraph", "block": 59, "start": 3951, "paragraph": 33, "intersection_start": 4036, "intersection_end": 4139}]]
```

## Q46 · held_out · dune · en · unsupported · en-fr

What date was the second Dune Claire observation campaign conducted?

insufficient — Rain supplies relative chronology without a calendar date.

**Distractor** · dune-a · [404,456) · grade 1

```json
["La seconde campagne a eu lieu après la grande pluie.", [{"end": 457, "kind": "paragraph", "block": 2, "start": 54, "paragraph": 2, "intersection_start": 404, "intersection_end": 456}]]
```

## Q47 · held_out · dune · en · direct · en-fr, location

Where does Dune Claire store the loan chairs?

sufficient — The new notice specifies the foot of the ramp.

**Group 1** · dune-c · [832,886) · grade 3

```json
["Les fauteuils de prêt\nsont rangés au pied de la rampe.", [{"end": 886, "kind": "page", "page": 2, "start": 688, "intersection_start": 832, "intersection_end": 886}]]
```

## Q48 · held_out · dune · fr · conflict · fr-fr, across_sources

Quels horaires du samedi donnent les deux calendriers pour le départ de la visite des graines à Dune Claire ?

conflicting — The two announcements give incompatible start times.

**Group 1** · dune-b · [791,845) · grade 2

```json
["La visite guidée des graines part à 09 h 20 le samedi.", [{"kind": "line", "number": 52, "start": 791, "end": 1005, "original_line_byte_start": 799, "original_line_byte_end": 1025, "intersection_start": 791, "intersection_end": 845}]]
```

**Group 2** · dune-c · [720,774) · grade 2

```json
["La visite guidée des graines part à 10 h 20 le samedi.", [{"end": 886, "kind": "page", "page": 2, "start": 688, "intersection_start": 720, "intersection_end": 774}]]
```

## Q49 · held_out · sedge · en · direct · en-en, location, pricing

Where are donated lamps routed at Blue Sedge?

sufficient — Separate receiving point for lamps.

**Group 1** · sedge-a · [122,161) · grade 3

```json
["Donated lamps go to the window counter.", [{"kind": "line", "number": 2, "start": 56, "end": 453, "original_line_byte_start": 59, "original_line_byte_end": 457, "intersection_start": 122, "intersection_end": 161}]]
```

## Q50 · held_out · sedge · fr · paraphrase · fr-en, location

À Blue Sedge, où mettre les objets tachés par la pluie en attendant leur validation ?

sufficient — Drying rack location is prescribed.

**Group 1** · sedge-a · [3435,3518) · grade 3

```json
["Items with water marks should be moved to the drying rack behind the stage curtain.", [{"kind": "line", "number": 45, "start": 3379, "end": 3659, "original_line_byte_start": 3408, "original_line_byte_end": 3689, "intersection_start": 3435, "intersection_end": 3518}]]
```

## Q51 · held_out · sedge · en · identifier · en-en

Which Blue Sedge scan code records a returned lamp?

sufficient — The new donation has a transposed code.

**Group 1** · sedge-b · [781,822) · grade 3

```json
["To register a returned lamp, scan BS-348.", [{"end": 951, "kind": "paragraph", "block": 27, "start": 697, "paragraph": 27, "intersection_start": 781, "intersection_end": 822}]]
```

## Q52 · held_out · sedge · fr · numeric_date · fr-en

Quelle est la capacité de la grande tente de Blue Sedge ?

sufficient — The smaller tent has a different capacity.

**Group 1** · sedge-b · [859,902) · grade 3

```json
["The main tent can take 64 visitors at once.", [{"end": 951, "kind": "paragraph", "block": 27, "start": 697, "paragraph": 27, "intersection_start": 859, "intersection_end": 902}]]
```

## Q53 · held_out · sedge · en · multi · en-en, within_source, location, pricing

At Blue Sedge, where do ordinary non-lamp donations enter and what happens to the tokens for reclaimed goods?

sufficient — Intake and cancellation are separate stages.

**Group 1** · sedge-a · [122,206) · grade 2

```json
["Donated lamps go to the window counter. All other items enter through the side door.", [{"kind": "line", "number": 2, "start": 56, "end": 453, "original_line_byte_start": 59, "original_line_byte_end": 457, "intersection_start": 122, "intersection_end": 206}]]
```

**Group 2** · sedge-a · [4625,4673) · grade 2

```json
["The exchange tokens for returned goods are void.", [{"kind": "line", "number": 58, "start": 4479, "end": 4790, "original_line_byte_start": 4515, "original_line_byte_end": 4826, "intersection_start": 4625, "intersection_end": 4673}]]
```

## Q54 · held_out · sedge · fr · unsupported · fr-en, pricing

Quel est le prix d’un deuxième plat chaud à Blue Sedge ?

insufficient — One dish and conditional extras are described without a price.

**Distractor** · sedge-b · [697,741) · grade 1

```json
["The Sunday meal voucher covers one hot dish.", [{"end": 951, "kind": "paragraph", "block": 27, "start": 697, "paragraph": 27, "intersection_start": 697, "intersection_end": 741}]]
```

**Distractor** · sedge-b · [1099,1133) · grade 1

```json
["Extra servings depend on supplies.", [{"end": 1134, "kind": "paragraph", "block": 28, "start": 951, "paragraph": 28, "intersection_start": 1099, "intersection_end": 1133}]]
```

**Distractor** · sedge-c · [87,127) · grade 1

```json
["The meal still consists of one hot dish.", [{"end": 188, "kind": "page", "page": 1, "start": 0, "intersection_start": 87, "intersection_end": 127}]]
```

## Q55 · held_out · sedge · fr · direct · fr-en

Que peut réserver le coordinateur de Blue Sedge aux bénévoles sans casier ?

sufficient — The alternative storage is explicit.

**Group 1** · sedge-a · [207,282) · grade 3

```json
["For volunteers without a locker, the coordinator can reserve a canvas sack.", [{"kind": "line", "number": 2, "start": 56, "end": 453, "original_line_byte_start": 59, "original_line_byte_end": 457, "intersection_start": 207, "intersection_end": 282}]]
```

## Q56 · held_out · sedge · en · conflict · en-en, across_sources

Which Sunday voucher pickup locations appear in the two Blue Sedge circulars?

conflicting — The kiosk and school porch are distinct locations.

**Group 1** · sedge-b · [742,780) · grade 2

```json
["Pick up a voucher at the garden kiosk.", [{"end": 951, "kind": "paragraph", "block": 27, "start": 697, "paragraph": 27, "intersection_start": 742, "intersection_end": 780}]]
```

**Group 2** · sedge-c · [36,86) · grade 2

```json
["Pick up a Sunday meal voucher at the school porch.", [{"end": 188, "kind": "page", "page": 1, "start": 0, "intersection_start": 36, "intersection_end": 86}]]
```

## Q57 · held_out · luciole · fr · direct · fr-fr

Que signifie la lune blanche de Luciole ?

sufficient — The legend identifies the rest lounge.

**Group 1** · luciole-a · [194,236) · grade 3

```json
["La lune blanche indique le salon de repos.", [{"kind": "line", "number": 3, "start": 55, "end": 447, "original_line_byte_start": 58, "original_line_byte_end": 457, "intersection_start": 194, "intersection_end": 236}]]
```

## Q58 · held_out · luciole · en · paraphrase · en-fr

What adjustment does Luciole suggest for a direction sign obscured by glare from below the stairs?

sufficient — Tilt addresses reflection.

**Group 1** · luciole-a · [3537,3632) · grade 3

```json
["Quand un reflet masque une flèche depuis le bas de l’escalier, incliner la plaque vers le quai.", [{"kind": "line", "number": 70, "start": 3537, "end": 3827, "original_line_byte_start": 3565, "original_line_byte_end": 3866, "intersection_start": 3537, "intersection_end": 3632}]]
```

## Q59 · held_out · luciole · fr · identifier · fr-fr

Quel film Luciole faut-il choisir pour une plaque mate ?

sufficient — The reference is for a matte finish.

**Group 1** · luciole-b · [879,924) · grade 3

```json
["Pour les panneaux mats choisir le film LU-8M.", [{"kind": "line", "number": 28, "start": 830, "end": 1128, "original_line_byte_start": 865, "original_line_byte_end": 1172, "intersection_start": 879, "intersection_end": 924}]]
```

## Q60 · held_out · luciole · en · numeric_date · en-fr

How wide is the outer Luciole frame in millimetres?

sufficient — Excludes internal dimensions.

**Group 1** · luciole-b · [745,787) · grade 3

```json
["Le cadre extérieur mesure 760 mm de large.", [{"kind": "line", "number": 27, "start": 702, "end": 830, "original_line_byte_start": 734, "original_line_byte_end": 865, "intersection_start": 745, "intersection_end": 787}]]
```

## Q61 · held_out · luciole · fr · multi · fr-fr, within_source

Pour les essais Luciole, quand les commentaires sont-ils enregistrés et qui reçoit les photos des maquettes ?

sufficient — Timing and recipient come from different stages.

**Group 1** · luciole-a · [237,342) · grade 2

```json
["Les commentaires sont enregistrés après le parcours pour éviter que les consignes ne donnent des indices.", [{"kind": "line", "number": 3, "start": 55, "end": 447, "original_line_byte_start": 58, "original_line_byte_end": 457, "intersection_start": 237, "intersection_end": 342}]]
```

**Group 2** · luciole-a · [4723,4803) · grade 2

```json
["Au terme des essais, les photos des maquettes sont confiées au studio graphique.", [{"kind": "line", "number": 90, "start": 4723, "end": 5018, "original_line_byte_start": 4763, "original_line_byte_end": 5064, "intersection_start": 4723, "intersection_end": 4803}]]
```

## Q62 · held_out · luciole · en · unsupported · en-fr

How many litres are in one bucket of Luciole background paint?

insufficient — A bucket is mentioned without its volume.

**Distractor** · luciole-b · [788,829) · grade 1

```json
["La peinture de fond est livrée par seaux.", [{"kind": "line", "number": 27, "start": 702, "end": 830, "original_line_byte_start": 734, "original_line_byte_end": 865, "intersection_start": 788, "intersection_end": 829}]]
```

## Q63 · held_out · luciole · en · direct · en-fr

Which Luciole panel stays vertical as a control?

sufficient — Mezzanine control stays upright.

**Group 1** · luciole-a · [3633,3700) · grade 3

```json
["Le panneau placé sur la mezzanine sert de témoin et reste vertical.", [{"kind": "line", "number": 70, "start": 3537, "end": 3827, "original_line_byte_start": 3565, "original_line_byte_end": 3866, "intersection_start": 3633, "intersection_end": 3700}]]
```

## Q64 · held_out · luciole · fr · conflict · fr-fr, across_sources

Pour la série azur de Luciole, à quelles dates la pose commence-t-elle selon la commande et son avenant ?

conflicting — Two distinct October dates for the same installation.

**Group 1** · luciole-b · [830,878) · grade 2

```json
["La pose de la série azur commence le 12 octobre.", [{"kind": "line", "number": 28, "start": 830, "end": 1128, "original_line_byte_start": 865, "original_line_byte_end": 1172, "intersection_start": 830, "intersection_end": 878}]]
```

**Group 2** · luciole-c · [49,97) · grade 2

```json
["La pose de la série azur commence le 15 octobre.", [{"end": 98, "row": 1, "cell": 2, "kind": "cell", "block": 2, "start": 49, "table": 1, "paragraph": 1, "intersection_start": 49, "intersection_end": 97}]]
```

## Q65 · held_out · spool · en · direct · en-en

At which Spool counter can a customer request a paper notification?

sufficient — Specifies the bakery.

**Group 1** · spool-a · [129,195) · grade 3

```json
["A customer can request a paper notification at the bakery counter.", [{"end": 440, "kind": "paragraph", "block": 2, "start": 53, "paragraph": 2, "intersection_start": 129, "intersection_end": 195}]]
```

## Q66 · held_out · spool · fr · paraphrase · fr-en

Quel détour les livreurs de Spool peuvent-ils prendre pour rejoindre la galerie quand la passerelle est fermée ?

sufficient — The dairy yard is the alternate path.

**Group 1** · spool-a · [948,1042) · grade 3

```json
["Drivers who find the pedestrian bridge closed can reach the arcade through the old dairy yard.", [{"end": 1243, "kind": "paragraph", "block": 13, "start": 948, "paragraph": 8, "intersection_start": 948, "intersection_end": 1042}]]
```

## Q67 · held_out · spool · fr · identifier · fr-en, literal_digits

Que signifie l’étiquette violette SD-820 ?

sufficient — Collection instruction is tied to the exact code.

**Group 1** · spool-b · [205,253) · grade 3

```json
["The purple label SD-820 means collect in person.", [{"kind": "line", "number": 3, "start": 205, "end": 462, "original_line_byte_start": 205, "original_line_byte_end": 462, "intersection_start": 205, "intersection_end": 253}]]
```

## Q68 · held_out · spool · en · numeric_date · en-en

How many parcels did Spool deliver to the Haven doorstep during the first twelve trading days?

sufficient — The route book records completed deliveries for the first twelve trading days; its Haven / doorstep total is 517. spool-b lists parcel credits, which no source equates with delivered parcels.

**Group 1** · spool-a · [3415,3524) · grade 3

```json
["Haven / doorstep\nD1 29\nD2 57\nD3 29\nD4 55\nD5 53\nD6 35\nD7 37\nD8 55\nD9 37\nD10 35\nD11 40\nD12 55\nTotal parcels 517", [{"end": 3432, "kind": "paragraph", "block": 54, "start": 3415, "paragraph": 29, "intersection_start": 3415, "intersection_end": 3432}, {"end": 3438, "row": 1, "cell": 1, "kind": "cell", "block": 55, "start": 3432, "table": 26, "paragraph": 1, "intersection_start": 3432, "intersection_end": 3438}, {"end": 3444, "row": 1, "cell": 2, "kind": "cell", "block": 55, "start": 3438, "table": 26, "paragraph": 1, "intersection_start": 3438, "intersection_end": 3444}, {"end": 3450, "row": 1, "cell": 3, "kind": "cell", "block": 55, "start": 3444, "table": 26, "paragraph": 1, "intersection_start": 3444, "intersection_end": 3450}, {"end": 3456, "row": 1, "cell": 4, "kind": "cell", "block": 55, "start": 3450, "table": 26, "paragraph": 1, "intersection_start": 3450, "intersection_end": 3456}, {"end": 3462, "row": 1, "cell": 5, "kind": "cell", "block": 55, "start": 3456, "table": 26, "paragraph": 1, "intersection_start": 3456, "intersection_end": 3462}, {"end": 3468, "row": 1, "cell": 6, "kind": "cell", "block": 55, "start": 3462, "table": 26, "paragraph": 1, "intersection_start": 3462, "intersection_end": 3468}, {"end": 3474, "row": 1, "cell": 7, "kind": "cell", "block": 55, "start": 3468, "table": 26, "paragraph": 1, "intersection_start": 3468, "intersection_end": 3474}, {"end": 3480, "row": 1, "cell": 8, "kind": "cell", "block": 55, "start": 3474, "table": 26, "paragraph": 1, "intersection_start": 3474, "intersection_end": 3480}, {"end": 3486, "row": 1, "cell": 9, "kind": "cell", "block": 55, "start": 3480, "table": 26, "paragraph": 1, "intersection_start": 3480, "intersection_end": 3486}, {"end": 3493, "row": 1, "cell": 10, "kind": "cell", "block": 55, "start": 3486, "table": 26, "paragraph": 1, "intersection_start": 3486, "intersection_end": 3493}, {"end": 3500, "row": 1, "cell": 11, "kind": "cell", "block": 55, "start": 3493, "table": 26, "paragraph": 1, "intersection_start": 3493, "intersection_end": 3500}, {"end": 3507, "row": 1, "cell": 12, "kind": "cell", "block": 55, "start": 3500, "table": 26, "paragraph": 1, "intersection_start": 3500, "intersection_end": 3507}, {"end": 3525, "row": 1, "cell": 13, "kind": "cell", "block": 55, "start": 3507, "table": 26, "paragraph": 1, "intersection_start": 3507, "intersection_end": 3524}]]
```

## Q69 · held_out · spool · fr · multi · fr-en, within_source, location, pricing

Pour Spool, où récupérer les cartons au retour et quel document comparer avec le numéro du scellé en cas de livraison incomplète ?

sufficient — Return route and incident reporting occur in separate sections.

**Group 1** · spool-a · [1130,1189) · grade 2

```json
["On the return leg pick up folded cartons at the cycle shed.", [{"end": 1243, "kind": "paragraph", "block": 13, "start": 948, "paragraph": 8, "intersection_start": 1130, "intersection_end": 1189}]]
```

**Group 2** · spool-a · [3833,3910) · grade 2

```json
["To reconcile a short delivery, compare the seal number with the shop receipt.", [{"end": 4145, "kind": "paragraph", "block": 58, "start": 3833, "paragraph": 32, "intersection_start": 3833, "intersection_end": 3910}]]
```

## Q70 · held_out · spool · en · unsupported · en-en

How many days does Spool promise for the written update on a shortage?

insufficient — An update is promised with no response time.

**Distractor** · spool-a · [4058,4145) · grade 1

```json
["The service manager records the case under the shop account and sends a written update.", [{"end": 4145, "kind": "paragraph", "block": 58, "start": 3833, "paragraph": 32, "intersection_start": 4058, "intersection_end": 4145}]]
```

## Q71 · held_out · spool · en · paraphrase · en-en

At Spool, what can I get by handing in a collapsed box at the garden stall?

sufficient — The stall exchanges cartons for wrapping paper.

**Group 1** · spool-c · [30,102) · grade 3

```json
["A folded carton can be exchanged for wrapping paper at the garden stall.", [{"end": 162, "kind": "page", "page": 1, "start": 0, "intersection_start": 30, "intersection_end": 102}]]
```

## Q72 · held_out · spool · fr · unsupported · fr-en, pricing

Quel est le tarif du premier échec de livraison chez Spool ?

insufficient — Second failure and redirection have prices but the first failure does not.

**Distractor** · spool-b · [34,84) · grade 1

```json
["The fee for a failed second delivery is 13 crowns.", [{"kind": "line", "number": 2, "start": 34, "end": 205, "original_line_byte_start": 34, "original_line_byte_end": 205, "intersection_start": 34, "intersection_end": 84}]]
```

**Distractor** · spool-b · [85,126) · grade 1

```json
["A successful redirection costs 31 crowns.", [{"kind": "line", "number": 2, "start": 34, "end": 205, "original_line_byte_start": 34, "original_line_byte_end": 205, "intersection_start": 85, "intersection_end": 126}]]
```

## Q73 · held_out · givre · fr · direct · fr-fr, location

Où les patineurs débutants de Givre se rassemblent-ils ?

sufficient — Orange pennant marks the gathering point.

**Group 1** · givre-a · [118,181) · grade 3

```json
["Les patineurs débutants se rassemblent autour du fanion orange.", [{"kind": "line", "number": 2, "start": 53, "end": 441, "original_line_byte_start": 56, "original_line_byte_end": 452, "intersection_start": 118, "intersection_end": 181}]]
```

## Q74 · held_out · givre · en · paraphrase · en-fr

How can staff at Givre recognise pairs that are waiting for mending?

sufficient — Blue tie identifies the repair set.

**Group 1** · givre-a · [4135,4200) · grade 3

```json
["Une attache bleue signale une paire mise de côté pour réparation.", [{"kind": "line", "number": 45, "start": 3984, "end": 4278, "original_line_byte_start": 4042, "original_line_byte_end": 4348, "intersection_start": 4135, "intersection_end": 4200}]]
```

## Q75 · held_out · givre · fr · identifier · fr-fr, literal_digits

Quel casier de Givre correspond à GI-202 ?

sufficient — Lower locker is explicitly coded.

**Group 1** · givre-b · [899,939) · grade 3

```json
["Le casier bas porte la référence GI-202.", [{"end": 1102, "kind": "paragraph", "block": 28, "start": 849, "paragraph": 28, "intersection_start": 899, "intersection_end": 939}]]
```

## Q76 · held_out · givre · en · numeric_date · en-fr

How many monthly admissions come with Givre's family pass?

sufficient — The discovery pass uses a different period.

**Group 1** · givre-b · [687,741) · grade 3

```json
["La carte familiale donne droit à six entrées par mois.", [{"end": 849, "kind": "paragraph", "block": 27, "start": 687, "paragraph": 27, "intersection_start": 687, "intersection_end": 741}]]
```

## Q77 · held_out · givre · fr · multi · fr-fr, across_sources, location

Chez Givre, où le ballet reçoit-il ses accessoires et comment transmet-il sa musique ?

sufficient — Handout location and delivery medium come from two sources.

**Group 1** · givre-c · [25,80) · grade 2

```json
["Les accessoires du ballet sont remis au vestiaire rond.", [{"end": 198, "kind": "page", "page": 1, "start": 0, "intersection_start": 25, "intersection_end": 80}]]
```

**Group 2** · givre-a · [5498,5576) · grade 2

```json
["La musique est transmise à la régie sur une clé numérotée avant la répétition.", [{"kind": "line", "number": 58, "start": 5309, "end": 5629, "original_line_byte_start": 5386, "original_line_byte_end": 5721, "intersection_start": 5498, "intersection_end": 5576}]]
```

## Q78 · held_out · givre · en · unsupported · en-fr

How many judges sit in the front row at the Givre ballet?

insufficient — Reserved seating gives no count.

**Distractor** · givre-a · [5440,5497) · grade 1

```json
["Les sièges du premier rang restent libres pour les juges.", [{"kind": "line", "number": 58, "start": 5309, "end": 5629, "original_line_byte_start": 5386, "original_line_byte_end": 5721, "intersection_start": 5440, "intersection_end": 5497}]]
```

## Q79 · held_out · givre · fr · unsupported · fr-fr, location, pricing

Où se trouve le registre des prêts de la piste des enfants de Givre ?

insufficient — The separate register has no specified storage location.

**Distractor** · givre-a · [388,440) · grade 1

```json
["La piste des enfants dispose de son propre registre.", [{"kind": "line", "number": 2, "start": 53, "end": 441, "original_line_byte_start": 56, "original_line_byte_end": 452, "intersection_start": 388, "intersection_end": 440}]]
```

## Q80 · held_out · givre · en · unsupported · en-fr

Which size padlock fits a Givre locker?

insufficient — Both require personal locks but no dimensions appear.

**Distractor** · givre-b · [940,991) · grade 1

```json
["Prévoir un cadenas personnel pour les deux modèles.", [{"end": 1102, "kind": "paragraph", "block": 28, "start": 849, "paragraph": 28, "intersection_start": 940, "intersection_end": 991}]]
```

## vellum-a · development · en · md

5484 code points · 7 chunks · SHA-256 2285f24d0b3657b18afff72885a77efa92d1f2f5bea5d056977abe7234b55bc8

```text
# Vellum Bindery — apprentice handbook and bench utilisation

At Vellum a new binder spends the first morning sorting offcuts by grain. The leaf symbol 🌿 marks paper suitable for the practice press. Only the folding room issues linen thread. Do not take thread from a customer job even when both lots have the same colour. Return short ends to the sample drawer. Below are last year's supervised hours by bench and exercise. Pair work counts once.

A first repair 🧵
A stationery shop sent us a ledger that would no longer lie flat. Three apprentices traced the problem to a stiff strip of cloth under the hinge. They first drew the spine in section, then made a model with a loose strip of cotton tape. The shop chose the second sample because the ledger could be read without pressing on the pages. Keep both models on the shelf for the next intake.

Ground floor

Bench / assignment — months 01 to 12

Lark / deckle trimming
01=33h  ;  02=47h  ;  03=31h  ;  04=30h  ;  05=43h  ;  06=45h  ;  07=27h  ;  08=35h  ;  09=37h  ;  10=50h  ;  11=34h  ;  12=30h

Finch / folio marking
01=82h  ;  02=64h  ;  03=80h  ;  04=73h  ;  05=74h  ;  06=59h  ;  07=72h  ;  08=79h  ;  09=77h  ;  10=66h  ;  11=67h  ;  12=58h

Egret / folding maps
01=76h  ;  02=51h  ;  03=66h  ;  04=60h  ;  05=73h  ;  06=49h  ;  07=75h  ;  08=68h  ;  09=66h  ;  10=71h  ;  11=75h  ;  12=68h

Wren / dry mount
01=37h  ;  02=27h  ;  03=34h  ;  04=28h  ;  05=45h  ;  06=45h  ;  07=30h  ;  08=35h  ;  09=51h  ;  10=38h  ;  11=37h  ;  12=53h

Ibis / cloth corners
01=20h  ;  02=17h  ;  03=37h  ;  04=38h  ;  05=36h  ;  06=14h  ;  07=19h  ;  08=43h  ;  09=37h  ;  10=37h  ;  11=16h  ;  12=21h

Swan / page repair
01=40h  ;  02=34h  ;  03=33h  ;  04=15h  ;  05=23h  ;  06=36h  ;  07=28h  ;  08=12h  ;  09=38h  ;  10=13h  ;  11=25h  ;  12=18h

Duck / endpaper sizing
01=65h  ;  02=56h  ;  03=59h  ;  04=70h  ;  05=55h  ;  06=48h  ;  07=70h  ;  08=66h  ;  09=52h  ;  10=48h  ;  11=70h  ;  12=42h

Kite / headband
01=36h  ;  02=49h  ;  03=52h  ;  04=53h  ;  05=49h  ;  06=45h  ;  07=28h  ;  08=26h  ;  09=27h  ;  10=46h  ;  11=47h  ;  12=27h

Dove / braid work
01=18h  ;  02=21h  ;  03=39h  ;  04=24h  ;  05=40h  ;  06=28h  ;  07=32h  ;  08=13h  ;  09=37h  ;  10=20h  ;  11=15h  ;  12=24h

Rook / flat backs
01=54h  ;  02=60h  ;  03=64h  ;  04=65h  ;  05=67h  ;  06=73h  ;  07=56h  ;  08=59h  ;  09=70h  ;  10=72h  ;  11=55h  ;  12=61h

Crow / hinges
01=30h  ;  02=37h  ;  03=23h  ;  04=20h  ;  05=26h  ;  06=31h  ;  07=26h  ;  08=30h  ;  09=11h  ;  10=21h  ;  11=18h  ;  12=11h

Tern / half leather
01=38h  ;  02=57h  ;  03=57h  ;  04=58h  ;  05=42h  ;  06=60h  ;  07=44h  ;  08=37h  ;  09=56h  ;  10=61h  ;  11=61h  ;  12=58h

Spine work is assessed on a blank book. For a warped cover, lay the boards between dry blotters overnight. A damp cloth will stain the marbled face. To qualify for the brass stamp, bring two sewn notebooks to the finishing tutor. Do not put your mark on the tutor's sample. A second group works upstairs on the equipment listed below.

Mezzanine

Bench / assignment — months 01 to 12

Stork / case lining
01=62h  ;  02=59h  ;  03=53h  ;  04=78h  ;  05=63h  ;  06=73h  ;  07=59h  ;  08=73h  ;  09=63h  ;  10=81h  ;  11=71h  ;  12=81h

Gull / type setting
01=63h  ;  02=60h  ;  03=60h  ;  04=62h  ;  05=48h  ;  06=52h  ;  07=57h  ;  08=53h  ;  09=52h  ;  10=35h  ;  11=63h  ;  12=33h

Quail / foil tests
01=69h  ;  02=67h  ;  03=50h  ;  04=54h  ;  05=55h  ;  06=60h  ;  07=45h  ;  08=67h  ;  09=40h  ;  10=51h  ;  11=60h  ;  12=41h

Drake / board levelling
01=68h  ;  02=70h  ;  03=60h  ;  04=58h  ;  05=50h  ;  06=66h  ;  07=67h  ;  08=65h  ;  09=74h  ;  10=62h  ;  11=66h  ;  12=64h

Crane / boxing
01=50h  ;  02=46h  ;  03=36h  ;  04=39h  ;  05=54h  ;  06=38h  ;  07=37h  ;  08=43h  ;  09=40h  ;  10=58h  ;  11=34h  ;  12=38h

Owl / paper labels
01=59h  ;  02=48h  ;  03=55h  ;  04=59h  ;  05=47h  ;  06=65h  ;  07=46h  ;  08=54h  ;  09=58h  ;  10=47h  ;  11=49h  ;  12=52h

Falcon / raised cords
01=64h  ;  02=70h  ;  03=66h  ;  04=82h  ;  05=77h  ;  06=53h  ;  07=82h  ;  08=57h  ;  09=54h  ;  10=63h  ;  11=65h  ;  12=56h

Robin / gold lines
01=48h  ;  02=46h  ;  03=28h  ;  04=23h  ;  05=45h  ;  06=35h  ;  07=32h  ;  08=39h  ;  09=38h  ;  10=42h  ;  11=38h  ;  12=30h

Jay / stub binding
01=53h  ;  02=64h  ;  03=60h  ;  04=76h  ;  05=68h  ;  06=64h  ;  07=78h  ;  08=62h  ;  09=64h  ;  10=74h  ;  11=75h  ;  12=76h

Swift / polishing
01=51h  ;  02=26h  ;  03=31h  ;  04=46h  ;  05=29h  ;  06=27h  ;  07=30h  ;  08=31h  ;  09=31h  ;  10=51h  ;  11=30h  ;  12=26h

Thrush / album posts
01=23h  ;  02=22h  ;  03=47h  ;  04=19h  ;  05=36h  ;  06=42h  ;  07=24h  ;  08=30h  ;  09=34h  ;  10=17h  ;  11=31h  ;  12=36h

Heron / dust jackets
01=36h  ;  02=43h  ;  03=32h  ;  04=49h  ;  05=24h  ;  06=39h  ;  07=48h  ;  08=32h  ;  09=38h  ;  10=26h  ;  11=24h  ;  12=45h

Tutor observation sheet
Look for a square shoulder when the leaves are fanned. A crease under the pastedown can hide a thread end. Lift the paper with a bone folder if it has only just been attached. Once the paste sets, leave a note for the tutor instead. Record the board thickness with a pencil inside the back cover of the exercise book.

End of placement. File the signed practice log in the cedar cabinet. The cabinet key stays with the night porter. The sewing certificate is sent by post after the final book has been collected. Unclaimed sample cases go to the school store, but customer books remain in the locked vault.
```

## vellum-b · development · en · txt

1185 code points · 2 chunks · SHA-256 03167d78c0e2ae992072c528e9ae924d960876206e7b8f6aa6efb2301d473e99

```text
Vellum / circulation desk / version 1
The student lending shelf closes at 16:15 on Fridays. The desk accepts unfinished work only in a tied wrapper. Give the counterfoil to the course office if a collection goes missing.
For replacement folding guides use stock code VG-204B. The similar VG-204D is a desk mat. Returns must include the original sleeve. The course office accepts expense claims through 19 June. A receipt on its own does not identify the course.
Teaching return, annual contact hours. Bench, task and total. Do not add the shadow hours from the front desk.
Lark   deckle trimming   442
Finch   folio marking   851
Egret   folding maps   798
Wren   dry mount   460
Ibis   cloth corners   335
Swan   page repair   315
Duck   endpaper sizing   701
Kite   headband   485
Dove   braid work   311
Rook   flat backs   756
Crow   hinges   284
Tern   half leather   629
Stork   case lining   816
Gull   type setting   638
Quail   foil tests   659
Drake   board levelling   770
Crane   boxing   513
Owl   paper labels   639
Falcon   raised cords   789
Robin   gold lines   444
Jay   stub binding   814
Swift   polishing   409
Thrush   album posts   361
Heron   dust jackets   436
```

## vellum-c · development · en · pdf

257 code points · 1 chunks · SHA-256 4de1b9ee75a953bd87f5ea02a3223b5883d177b950011d5a6ffc0d2d8a707395

```text
Vellum / circulation desk / version 2
The student lending shelf closes at 17:15 on Fridays.
Evening borrowers should sign the loose register while the scanner is away. The
reading room keeps its usual hours. Replacement folding guides are listed as
VG-204B.
```

## jonc-a · development · fr · txt

5311 code points · 7 chunks · SHA-256 d3b7f4778bcb6943c8e7779eb67bbb88b3494f2d28ae68fbf50100598fa29e9b

```text
Jonc / Location de décors / carnet de tournée
Le dépôt Jonc livre les panneaux de scène debout. Les rideaux voyagent dans des housses grises, jamais avec les pieds de projecteurs. Pour retirer une toile peinte, présenter le bon rose au quai des artistes. Une copie numérique convient pour les accessoires. Le service de tournée compte les sorties de matériel par salle et par mois civil. Les répétitions sur place sont exclues.
Mémo du chauffeur. Le camion court ne tourne pas dans la cour du théâtre d’été. Il faut avancer jusqu’à la fontaine, décharger sur les dalles puis emprunter le passage couvert. La mairie a prêté une plate-forme sur roulettes pour cette traversée. Le soir de la générale, les artistes occupent le passage à partir de la pause.
Salles fixes
Salle / élément loué — janvier à décembre
Bambou / voile de fond
jan 40  ;  fév 43  ;  mar 37  ;  avr 39  ;  mai 36  ;  jun 48  ;  jul 56  ;  aoû 41  ;  sep 63  ;  oct 56  ;  nov 42  ;  déc 46
Sureau / rampe basse
jan 49  ;  fév 51  ;  mar 45  ;  avr 48  ;  mai 38  ;  jun 61  ;  jul 48  ;  aoû 64  ;  sep 43  ;  oct 66  ;  nov 46  ;  déc 52
Fusain / petits cubes
jan 41  ;  fév 42  ;  mar 45  ;  avr 63  ;  mai 55  ;  jun 34  ;  jul 39  ;  aoû 49  ;  sep 63  ;  oct 62  ;  nov 41  ;  déc 49
Tilleul / estrade
jan 50  ;  fév 50  ;  mar 63  ;  avr 54  ;  mai 41  ;  jun 56  ;  jul 39  ;  aoû 64  ;  sep 39  ;  oct 58  ;  nov 37  ;  déc 45
Santal / loge mobile
jan 32  ;  fév 37  ;  mar 42  ;  avr 37  ;  mai 35  ;  jun 30  ;  jul 42  ;  aoû 32  ;  sep 37  ;  oct 53  ;  nov 45  ;  déc 28
Ronce / miroirs
jan 31  ;  fév 35  ;  mar 34  ;  avr 39  ;  mai 48  ;  jun 46  ;  jul 43  ;  aoû 48  ;  sep 31  ;  oct 37  ;  nov 36  ;  déc 40
Osier / horizon bleu
jan 41  ;  fév 29  ;  mar 35  ;  avr 38  ;  mai 20  ;  jun 37  ;  jul 36  ;  aoû 21  ;  sep 35  ;  oct 45  ;  nov 27  ;  déc 29
Banian / draps noirs
jan 52  ;  fév 52  ;  mar 36  ;  avr 53  ;  mai 31  ;  jun 48  ;  jul 36  ;  aoû 56  ;  sep 49  ;  oct 51  ;  nov 49  ;  déc 48
Saule / rideau double
jan 27  ;  fév 28  ;  mar 36  ;  avr 52  ;  mai 52  ;  jun 46  ;  jul 34  ;  aoû 23  ;  sep 51  ;  oct 30  ;  nov 23  ;  déc 31
Myrte / fenêtres
jan 63  ;  fév 37  ;  mar 45  ;  avr 58  ;  mai 53  ;  jun 56  ;  jul 55  ;  aoû 64  ;  sep 37  ;  oct 50  ;  nov 47  ;  déc 46
Lin / fausse pierre
jan 44  ;  fév 39  ;  mar 41  ;  avr 50  ;  mai 65  ;  jun 51  ;  jul 58  ;  aoû 42  ;  sep 54  ;  oct 35  ;  nov 58  ;  déc 45
Hêtre / cheminée
jan 48  ;  fév 35  ;  mar 38  ;  avr 38  ;  mai 38  ;  jun 37  ;  jul 42  ;  aoû 34  ;  sep 54  ;  oct 58  ;  nov 53  ;  déc 41
Incident en tournée. Si une couture lâche pendant le montage, poser une pince de scène et appeler la costumerie. La colle laisse une trace sous les lumières rasantes. Un raccord provisoire doit être signalé sur la fiche de retour. Photographier la toile encore tendue pour montrer le sens du défaut.
Scènes itinérantes
Salle / élément loué — janvier à décembre
Orme / portes
jan 56  ;  fév 38  ;  mar 65  ;  avr 44  ;  mai 61  ;  jun 46  ;  jul 49  ;  aoû 55  ;  sep 63  ;  oct 58  ;  nov 47  ;  déc 50
Genêt / balustrade
jan 33  ;  fév 28  ;  mar 22  ;  avr 15  ;  mai 39  ;  jun 29  ;  jul 24  ;  aoû 15  ;  sep 45  ;  oct 32  ;  nov 36  ;  déc 22
Cèdre / forêt
jan 49  ;  fév 59  ;  mar 54  ;  avr 45  ;  mai 44  ;  jun 49  ;  jul 60  ;  aoû 61  ;  sep 72  ;  oct 42  ;  nov 50  ;  déc 64
Aulne / colonne pliante
jan 76  ;  fév 66  ;  mar 53  ;  avr 71  ;  mai 73  ;  jun 51  ;  jul 57  ;  aoû 54  ;  sep 76  ;  oct 51  ;  nov 55  ;  déc 60
Frêne / horloge murale
jan 60  ;  fév 64  ;  mar 74  ;  avr 73  ;  mai 63  ;  jun 58  ;  jul 70  ;  aoû 73  ;  sep 51  ;  oct 75  ;  nov 63  ;  déc 71
Chêne / bancs
jan 57  ;  fév 39  ;  mar 59  ;  avr 40  ;  mai 57  ;  jun 33  ;  jul 35  ;  aoû 33  ;  sep 49  ;  oct 32  ;  nov 55  ;  déc 37
Érable / arche bois
jan 28  ;  fév 32  ;  mar 51  ;  avr 49  ;  mai 52  ;  jun 28  ;  jul 41  ;  aoû 55  ;  sep 55  ;  oct 52  ;  nov 51  ;  déc 49
Sapin / galets
jan 59  ;  fév 58  ;  mar 66  ;  avr 62  ;  mai 62  ;  jun 71  ;  jul 66  ;  aoû 56  ;  sep 62  ;  oct 56  ;  nov 66  ;  déc 62
Troène / rosaces
jan 73  ;  fév 77  ;  mar 58  ;  avr 69  ;  mai 53  ;  jun 81  ;  jul 54  ;  aoû 71  ;  sep 80  ;  oct 69  ;  nov 81  ;  déc 65
If / totem tissu
jan 69  ;  fév 46  ;  mar 46  ;  avr 74  ;  mai 56  ;  jun 74  ;  jul 66  ;  aoû 74  ;  sep 58  ;  oct 66  ;  nov 60  ;  déc 56
Houx / filets
jan 60  ;  fév 34  ;  mar 40  ;  avr 55  ;  mai 39  ;  jun 33  ;  jul 43  ;  aoû 49  ;  sep 49  ;  oct 35  ;  nov 40  ;  déc 48
Noyer / feuillages
jan 34  ;  fév 55  ;  mar 34  ;  avr 35  ;  mai 48  ;  jun 43  ;  jul 42  ;  aoû 34  ;  sep 46  ;  oct 35  ;  nov 40  ;  déc 55
On a retrouvé dans une housse de fond de scène trois accessoires de la dernière création. Les éléments de petite taille doivent être regroupés dans une malle portant le nom du spectacle. La feuille de chargement comporte une colonne réservée aux malles. Une copie est conservée dans la cabine du camion.
Après le démontage, déposer les pinces dans le casier des machinistes. Les housses humides sèchent sur la galerie nord. Le lendemain, transmettre le relevé de pliage au bureau des tournées. La tournée ne se termine que lorsque le régisseur a rendu le jeu de plans. Les plans anciens sont conservés pour les reprises.
```

## jonc-b · development · fr · docx

1190 code points · 2 chunks · SHA-256 0d5e4d895bcdae5fd793f2ec5b0c2e8f913d365c50e512cf3768c477ff076373

```text
Jonc — annexe tarifaire de mars
Pour la tournée de printemps, les frais de repassage sont inclus dans la location des toiles. Les frais de transport restent distincts.
La livraison en matinée coûte 42 euros par trajet. Le transport de nuit coûte 68 euros par trajet. Pour les colis longs, demander un véhicule adapté avant de valider le trajet.
Le chariot JC-91 roule sur moquette. Le modèle JC-19 est réservé au parquet. La réservation du chariot est indépendante de celle du camion.
Récapitulatif des sorties de la saison. Chaque ligne porte le nom de la salle, le décor et le nombre de sorties.
Bambou   voile de fond   547
Sureau   rampe basse   611
Fusain   petits cubes   583
Tilleul   estrade   596
Santal   loge mobile   450
Ronce   miroirs   468
Osier   horizon bleu   393
Banian   draps noirs   561
Saule   rideau double   433
Myrte   fenêtres   611
Lin   fausse pierre   582
Hêtre   cheminée   516
Orme   portes   632
Genêt   balustrade   340
Cèdre   forêt   649
Aulne   colonne pliante   743
Frêne   horloge murale   795
Chêne   bancs   526
Érable   arche bois   543
Sapin   galets   746
Troène   rosaces   831
If   totem tissu   745
Houx   filets   525
Noyer   feuillages   501
```

## jonc-c · development · fr · pdf

1060 code points · 2 chunks · SHA-256 6d0a51e3d1abf0fd5761cc525e23121fff20a9c564d57b096016cac29abcff27

```text
Jonc / livraisons au théâtre de plein air
Le conseil de quartier a déplacé le marché en bordure du théâtre. L'accès au
parvis est réservé aux voitures des exposants pendant le montage des étals. Les
véhicules de spectacle empruntent les rues indiquées au dos du bon de livraison.
Les tarifs reproduits sur la feuille suivante remplacent le montant du matin dans
la circulaire de mars. Le transporteur conserve le feuillet de route. Le
destinataire garde la copie carbone avec la liste des panneaux effectivement
livrés. Toute caisse détachée d'un ensemble porte une étiquette numérotée.
Planning des accès
Mercredi : installation des barrières sur le parvis.
Jeudi : réception des caisses au petit théâtre.
Vendredi : montage du rideau extérieur et répétition générale.
Les livreurs enlèvent les supports vides à la fermeture de la scène.
Jonc / grille de mars rectifiée
La livraison en matinée coûte 46 euros par trajet.
Les fourgons marqués d’un triangle bleu passent par le portail extérieur. Cette
grille concerne les décors mobiles livrés depuis le dépôt.
```

## brine-a · development · en · txt

4453 code points · 6 chunks · SHA-256 94ac4563520d63242ed7dd6371f492159854800dae518199c7ac85a4f420ff50

```text
Brine Kitchen | Product notes for the preserving line
A filled tasting jar carries a green dot on the lid. The amber dot is reserved for display stock. The visitor counter keeps a list of samples issued, but factory trials pass through a separate room. Move opened display stock to the photography shelf. The monthly counts below track returned sample crates, including those returned with broken dividers.
Single flavour returns
Recipe / container (Jan through Dec, returned crates)
Pear / low glass jar
Quarter 1 (59, 49, 72)  ;  Quarter 2 (69, 52, 67)  ;  Quarter 3 (73, 75, 52)  ;  Quarter 4 (75, 49, 76)
Plum / tall glass jar
Quarter 1 (32, 46, 30)  ;  Quarter 2 (29, 33, 44)  ;  Quarter 3 (31, 41, 27)  ;  Quarter 4 (22, 36, 49)
Fig / ceramic pot
Quarter 1 (42, 48, 60)  ;  Quarter 2 (58, 48, 66)  ;  Quarter 3 (63, 47, 38)  ;  Quarter 4 (43, 43, 53)
Cherry / paper wrap
Quarter 1 (62, 58, 40)  ;  Quarter 2 (54, 43, 49)  ;  Quarter 3 (36, 59, 58)  ;  Quarter 4 (60, 45, 63)
Berry / sample pot
Quarter 1 (17, 16, 20)  ;  Quarter 2 (23, 32, 13)  ;  Quarter 3 (23, 16, 26)  ;  Quarter 4 (21, 25, 19)
Guava / mini flask
Quarter 1 (78, 69, 71)  ;  Quarter 2 (59, 65, 65)  ;  Quarter 3 (59, 68, 52)  ;  Quarter 4 (82, 53, 72)
Apple / blue bottle
Quarter 1 (41, 42, 46)  ;  Quarter 2 (29, 28, 50)  ;  Quarter 3 (39, 46, 44)  ;  Quarter 4 (45, 52, 25)
Quince / square tin
Quarter 1 (42, 51, 56)  ;  Quarter 2 (61, 45, 69)  ;  Quarter 3 (57, 70, 53)  ;  Quarter 4 (45, 41, 53)
Peach / flat bottle
Quarter 1 (62, 77, 71)  ;  Quarter 2 (80, 72, 73)  ;  Quarter 3 (76, 79, 61)  ;  Quarter 4 (83, 76, 57)
Lemon / lined pouch
Quarter 1 (57, 65, 61)  ;  Quarter 2 (60, 40, 54)  ;  Quarter 3 (51, 50, 42)  ;  Quarter 4 (37, 53, 63)
Lime / trial tube
Quarter 1 (62, 42, 57)  ;  Quarter 2 (41, 34, 38)  ;  Quarter 3 (46, 37, 52)  ;  Quarter 4 (36, 42, 46)
Melon / refill bag
Quarter 1 (62, 37, 51)  ;  Quarter 2 (57, 52, 40)  ;  Quarter 3 (64, 62, 43)  ;  Quarter 4 (41, 59, 53)
Returns desk. A faded lot mark can be recovered from the packing strip inside the crate. Never copy a code from the shelf label because two lots can share a bay. The customer desk accepts a photograph of the strip. Remove the old strip before reusing the crate. Annual crate counts are reconciled separately by pack size.
Mixed packs and refills
Recipe / container (Jan through Dec, returned crates)
Sorrel / round tray
Quarter 1 (66, 72, 48)  ;  Quarter 2 (63, 63, 57)  ;  Quarter 3 (66, 51, 66)  ;  Quarter 4 (61, 54, 70)
Chive / white bowl
Quarter 1 (51, 54, 56)  ;  Quarter 2 (58, 63, 62)  ;  Quarter 3 (64, 58, 71)  ;  Quarter 4 (47, 66, 72)
Chilli / twin jar
Quarter 1 (20, 40, 38)  ;  Quarter 2 (30, 29, 18)  ;  Quarter 3 (19, 21, 36)  ;  Quarter 4 (34, 30, 41)
Cumin / clear tube
Quarter 1 (39, 24, 33)  ;  Quarter 2 (24, 26, 44)  ;  Quarter 3 (27, 45, 54)  ;  Quarter 4 (51, 29, 25)
Olive / foil wrap
Quarter 1 (51, 56, 52)  ;  Quarter 2 (79, 58, 64)  ;  Quarter 3 (73, 64, 77)  ;  Quarter 4 (65, 60, 66)
Garlic / test packet
Quarter 1 (17, 31, 20)  ;  Quarter 2 (43, 18, 29)  ;  Quarter 3 (19, 31, 28)  ;  Quarter 4 (23, 44, 34)
Ginger / carton
Quarter 1 (58, 46, 48)  ;  Quarter 2 (59, 70, 70)  ;  Quarter 3 (56, 48, 64)  ;  Quarter 4 (74, 56, 75)
Caper / bulk sack
Quarter 1 (50, 57, 64)  ;  Quarter 2 (57, 51, 60)  ;  Quarter 3 (55, 54, 52)  ;  Quarter 4 (44, 43, 54)
Fennel / green tin
Quarter 1 (52, 44, 24)  ;  Quarter 2 (42, 28, 49)  ;  Quarter 3 (39, 52, 49)  ;  Quarter 4 (38, 39, 28)
Onion / red bottle
Quarter 1 (78, 57, 53)  ;  Quarter 2 (65, 78, 51)  ;  Quarter 3 (76, 59, 63)  ;  Quarter 4 (69, 67, 52)
Mint / spout pack
Quarter 1 (56, 55, 52)  ;  Quarter 2 (62, 71, 72)  ;  Quarter 3 (55, 70, 64)  ;  Quarter 4 (60, 47, 53)
Dill / small caddy
Quarter 1 (69, 43, 46)  ;  Quarter 2 (62, 48, 61)  ;  Quarter 3 (55, 45, 63)  ;  Quarter 4 (54, 43, 53)
Supplier returns
Sort cork stoppers by diameter and remove old string from the neck of each bottle. The glassworks takes clear glass in the morning and coloured glass after lunch. Wooden pallets remain the property of the growers. We now send empty pallets straight back to the orchard rather than wait for the weekly run.
The store uses a separate slip for promotional packs. Mark gift bundles with the crescent punch. The punch is kept in the blue tin under the label printer. Single samples do not need this mark. At close, leave the printer on standby and empty the backing-paper tray into the recycling sack.
```

## brine-b · development · en · md

1531 code points · 2 chunks · SHA-256 a4998e4f7c159e9c08fa4a67a275c763e9e705703a796273dc8e9255a8508f65

```text
# Spring stall agreement, Brine Kitchen
The corner stall takes stock from 8 April. Staff at the centre stall may collect stock from 6 April, before the public opening.
Use lot BR-007 for the pear tasting. BR-070 stays in the photo studio. The promotional banner must be returned in its tube. A deposit of 29 tokens covers the banner. Receipts are accepted at the west booth until the last van leaves.
Giveaways are counted separately on the weekly settlement.

A note from the spring review
A basket of miniature jars tipped over at the sales stand. None of the jars broke, but the labels came off in the puddle. The replacement baskets have higher edges and a perforated bottom. Try a packed basket on the slope outside the kitchen before sending the rest out. Mark the level with a chalk line.

Consolidated returns for the Brine line. Figures refer to crates rather than the number of jars recovered.

Pear   low glass jar   768

Plum   tall glass jar   420

Fig   ceramic pot   609

Cherry   paper wrap   627

Berry   sample pot   251

Guava   mini flask   793

Apple   blue bottle   487

Quince   square tin   643

Peach   flat bottle   867

Lemon   lined pouch   633

Lime   trial tube   533

Melon   refill bag   621

Sorrel   round tray   737

Chive   white bowl   722

Chilli   twin jar   356

Cumin   clear tube   421

Olive   foil wrap   765

Garlic   test packet   337

Ginger   carton   724

Caper   bulk sack   641

Fennel   green tin   484

Onion   red bottle   768

Mint   spout pack   717

Dill   small caddy   642
```

## brine-c · development · en · docx

190 code points · 1 chunks · SHA-256 3e6c808c8fec54aed342014683441d06c7480b7f34fb52be2216d783603399fc

```text
Brine Kitchen / amended spring agreement
Corner stall
The corner stall takes stock from 9 April.
Keep the original receipt until the stall is dismantled. Photo stock must stay in the studio.
```

## tissel-a · development · fr · md

5882 code points · 7 chunks · SHA-256 c29d395f2b032fe1ad2cd28bd71217472f48f166b3e54c3e333d2297f3391f94

```text
# Tissel, service de retouche textile — procès-verbal et suivi des pièces

La réunion de Tissel s’ouvre sur les retards de livraison. Le groupe décide de suspendre les essayages du lundi matin. Les costumes de cérémonie restent prioritaires. Les doublures seront commandées après validation du nuancier. Le relevé ci-dessous compte chaque vêtement une fois par passage en atelier. Les ajustements gratuits y figurent également.

Intervention de la coupe
Le rouleau de sergé bleu a deux bains nettement différents. Le responsable souhaite que la coupe des vestes et des pantalons se fasse dans le même sens. Les échantillons du second bain seront épinglés sur une feuille grise, à côté du prix de revient de la série.

Prêt-à-porter

Article / opération dominante, pièces de janvier à décembre

Veste / ourlet invisible
01/74 p.  ;  02/77 p.  ;  03/74 p.  ;  04/60 p.  ;  05/59 p.  ;  06/69 p.  ;  07/69 p.  ;  08/62 p.  ;  09/56 p.  ;  10/52 p.  ;  11/61 p.  ;  12/80 p.

Parka / pose de zip
01/74 p.  ;  02/67 p.  ;  03/73 p.  ;  04/45 p.  ;  05/56 p.  ;  06/47 p.  ;  07/52 p.  ;  08/66 p.  ;  09/62 p.  ;  10/56 p.  ;  11/74 p.  ;  12/70 p.

Pantalon / reprise taille
01/57 p.  ;  02/77 p.  ;  03/83 p.  ;  04/79 p.  ;  05/71 p.  ;  06/68 p.  ;  07/73 p.  ;  08/71 p.  ;  09/60 p.  ;  10/82 p.  ;  11/78 p.  ;  12/54 p.

Jupe / ceinture
01/35 p.  ;  02/27 p.  ;  03/48 p.  ;  04/38 p.  ;  05/33 p.  ;  06/50 p.  ;  07/26 p.  ;  08/47 p.  ;  09/27 p.  ;  10/49 p.  ;  11/30 p.  ;  12/48 p.

Kilt / plis creux
01/59 p.  ;  02/49 p.  ;  03/57 p.  ;  04/59 p.  ;  05/63 p.  ;  06/74 p.  ;  07/72 p.  ;  08/47 p.  ;  09/46 p.  ;  10/50 p.  ;  11/52 p.  ;  12/51 p.

Cape / fermoir
01/46 p.  ;  02/50 p.  ;  03/50 p.  ;  04/50 p.  ;  05/24 p.  ;  06/46 p.  ;  07/38 p.  ;  08/30 p.  ;  09/49 p.  ;  10/45 p.  ;  11/40 p.  ;  12/41 p.

Tunique / cintrage
01/79 p.  ;  02/77 p.  ;  03/63 p.  ;  04/62 p.  ;  05/79 p.  ;  06/62 p.  ;  07/63 p.  ;  08/56 p.  ;  09/66 p.  ;  10/78 p.  ;  11/69 p.  ;  12/79 p.

Polo / col
01/69 p.  ;  02/58 p.  ;  03/44 p.  ;  04/41 p.  ;  05/68 p.  ;  06/57 p.  ;  07/68 p.  ;  08/51 p.  ;  09/45 p.  ;  10/54 p.  ;  11/64 p.  ;  12/54 p.

Boléro / bordure
01/75 p.  ;  02/50 p.  ;  03/57 p.  ;  04/68 p.  ;  05/79 p.  ;  06/68 p.  ;  07/78 p.  ;  08/62 p.  ;  09/58 p.  ;  10/76 p.  ;  11/74 p.  ;  12/80 p.

Gilet / poches
01/83 p.  ;  02/54 p.  ;  03/55 p.  ;  04/71 p.  ;  05/58 p.  ;  06/56 p.  ;  07/60 p.  ;  08/69 p.  ;  09/79 p.  ;  10/78 p.  ;  11/69 p.  ;  12/72 p.

Short / passants
01/54 p.  ;  02/67 p.  ;  03/81 p.  ;  04/80 p.  ;  05/66 p.  ;  06/58 p.  ;  07/76 p.  ;  08/56 p.  ;  09/55 p.  ;  10/54 p.  ;  11/72 p.  ;  12/60 p.

Robe / pinces
01/34 p.  ;  02/33 p.  ;  03/12 p.  ;  04/27 p.  ;  05/10 p.  ;  06/26 p.  ;  07/40 p.  ;  08/17 p.  ;  09/31 p.  ;  10/17 p.  ;  11/11 p.  ;  12/28 p.

Une erreur de taille sur un bon imprimé entraîne une nouvelle prise de mesures. Si le client ne peut pas venir, utiliser la veste témoin pour repérer les écarts aux épaules. Laisser la manche intacte avant le contrôle au miroir. Les réparations sur place sont inscrites en fin de journée.

Séries de spectacle

Article / opération dominante, pièces de janvier à décembre

Bustier / renfort
01/49 p.  ;  02/43 p.  ;  03/50 p.  ;  04/48 p.  ;  05/63 p.  ;  06/61 p.  ;  07/52 p.  ;  08/49 p.  ;  09/51 p.  ;  10/49 p.  ;  11/62 p.  ;  12/50 p.

Chemise / poignet
01/56 p.  ;  02/60 p.  ;  03/63 p.  ;  04/66 p.  ;  05/64 p.  ;  06/42 p.  ;  07/64 p.  ;  08/51 p.  ;  09/50 p.  ;  10/53 p.  ;  11/59 p.  ;  12/51 p.

Manteau / boutons
01/66 p.  ;  02/81 p.  ;  03/68 p.  ;  04/76 p.  ;  05/84 p.  ;  06/81 p.  ;  07/70 p.  ;  08/74 p.  ;  09/84 p.  ;  10/76 p.  ;  11/68 p.  ;  12/65 p.

Kimono / parementure
01/67 p.  ;  02/69 p.  ;  03/48 p.  ;  04/50 p.  ;  05/52 p.  ;  06/71 p.  ;  07/62 p.  ;  08/48 p.  ;  09/46 p.  ;  10/50 p.  ;  11/57 p.  ;  12/52 p.

Tablier / liens
01/47 p.  ;  02/39 p.  ;  03/37 p.  ;  04/51 p.  ;  05/29 p.  ;  06/54 p.  ;  07/42 p.  ;  08/28 p.  ;  09/30 p.  ;  10/25 p.  ;  11/39 p.  ;  12/42 p.

Châle / franges
01/36 p.  ;  02/15 p.  ;  03/33 p.  ;  04/35 p.  ;  05/13 p.  ;  06/39 p.  ;  07/14 p.  ;  08/31 p.  ;  09/18 p.  ;  10/13 p.  ;  11/38 p.  ;  12/32 p.

Vareuse / galon
01/79 p.  ;  02/79 p.  ;  03/75 p.  ;  04/65 p.  ;  05/70 p.  ;  06/58 p.  ;  07/65 p.  ;  08/72 p.  ;  09/66 p.  ;  10/77 p.  ;  11/82 p.  ;  12/77 p.

Pull / encolure
01/64 p.  ;  02/42 p.  ;  03/44 p.  ;  04/39 p.  ;  05/60 p.  ;  06/42 p.  ;  07/46 p.  ;  08/60 p.  ;  09/43 p.  ;  10/59 p.  ;  11/48 p.  ;  12/50 p.

Blouse / volants
01/29 p.  ;  02/21 p.  ;  03/20 p.  ;  04/44 p.  ;  05/38 p.  ;  06/20 p.  ;  07/30 p.  ;  08/14 p.  ;  09/30 p.  ;  10/25 p.  ;  11/38 p.  ;  12/36 p.

Sweat / capuche
01/74 p.  ;  02/53 p.  ;  03/57 p.  ;  04/74 p.  ;  05/57 p.  ;  06/56 p.  ;  07/79 p.  ;  08/55 p.  ;  09/76 p.  ;  10/51 p.  ;  11/58 p.  ;  12/69 p.

Frac / doublure
01/67 p.  ;  02/71 p.  ;  03/73 p.  ;  04/76 p.  ;  05/76 p.  ;  06/72 p.  ;  07/60 p.  ;  08/72 p.  ;  09/51 p.  ;  10/51 p.  ;  11/53 p.  ;  12/74 p.

Corsage / broderie
01/24 p.  ;  02/23 p.  ;  03/29 p.  ;  04/43 p.  ;  05/38 p.  ;  06/29 p.  ;  07/27 p.  ;  08/41 p.  ;  09/33 p.  ;  10/18 p.  ;  11/33 p.  ;  12/40 p.

Vote sur le travail à domicile
La proposition de déplacer le repassage chez les membres de la coopérative est rejetée par sept voix contre cinq. Le repassage reste dans les locaux. La réparation de la grande table ne peut plus attendre la fin des commandes de théâtre. Le budget sera pris sur la réserve de printemps.

La commission accepte le prêt de mannequins pour les vitrines. Les supports en bois sont remis contre une consigne de 18 jetons. La consigne des cintres est de 8 jetons. Les ateliers itinérants effectuent le règlement au retour du véhicule. Prochaine réunion à la salle des patrons, sans les fournisseurs.
```

## tissel-b · development · fr · txt

1160 code points · 2 chunks · SHA-256 d547dddcf69f9eaf1efa109c89a864c32c3f6b232ebfc9009f54416583386736

```text
Pièces traitées sur douze mois, par famille de vêtement et par opération principale. Le retour sous garantie ouvre un nouveau dossier.
Veste   ourlet invisible   793
Parka   pose de zip   742
Pantalon   reprise taille   853
Jupe   ceinture   458
Kilt   plis creux   679
Cape   fermoir   509
Tunique   cintrage   833
Polo   col   673
Boléro   bordure   825
Gilet   poches   804
Short   passants   779
Robe   pinces   286
Bustier   renfort   627
Chemise   poignet   679
Manteau   boutons   893
Kimono   parementure   672
Tablier   liens   463
Châle   franges   317
Vareuse   galon   865
Pull   encolure   597
Blouse   volants   345
Sweat   capuche   759
Frac   doublure   796
Corsage   broderie   378
Tissel — note du magasin de fournitures
Les coupons de satin sont rangés à plat dans le tiroir NA-63. Le tiroir NA-36 contient les chutes de velours. Les coupons défraîchis restent à la disposition des élèves pour les exercices de boutonnières. Pour une demande urgente faire viser la fiche par la coupe.
Le magasin ouvre le rideau intérieur dix minutes avant la première pause. Déposer les demandes de réassort dans la boîte blanche, sans y joindre de monnaie.
```

## tissel-c · development · fr · docx

162 code points · 1 chunks · SHA-256 6ac379c63178da255f47c312da37d7c5979624d2e17b4cd7def5237b7781f27a

```text
Réserve Tissel
Codes de teinture
Violet de nuit
V-332
Pour un article décoloré, conserver un carré du tissu avant le bain. L’étiquette cousue doit rester lisible.
```

## orbit-a · development · en · md

5631 code points · 7 chunks · SHA-256 314915b01ce00c8d6109f2a6b32fa28729013457f2df29e8a6d3039dc2ee7297

```text
# Orbit Halls — sound desk service agreement

The hall operator supplies a talkback microphone for every rehearsal. Stage monitors are hired separately. Call the patch desk for extra headphone leads. The house engineer checks the floor boxes after the last booking. The attached statement records the number of occupied hours on each input per accounting month. Silent checks are included in the totals.

Section 4. Access to the booth
Only the stage manager can issue a temporary booth pass. The pass has no value at the street entrance, where performers show their booking letter. A person who needs a larger print copy can collect one from the office. Give the booth pass back immediately after the sound check if the concert will use house staff.

Stage side

Input alias / route, occupied hours from January

Canopy / ceiling pair
Jan 35h  ;  Feb 38h  ;  Mar 31h  ;  Apr 34h  ;  May 18h  ;  Jun 20h  ;  Jul 33h  ;  Aug 31h  ;  Sep 44h  ;  Oct 30h  ;  Nov 37h  ;  Dec 26h

Circle / front row
Jan 50h  ;  Feb 61h  ;  Mar 47h  ;  Apr 49h  ;  May 58h  ;  Jun 75h  ;  Jul 51h  ;  Aug 61h  ;  Sep 63h  ;  Oct 48h  ;  Nov 75h  ;  Dec 52h

North / stage return
Jan 25h  ;  Feb 31h  ;  Mar 11h  ;  Apr 19h  ;  May 40h  ;  Jun 17h  ;  Jul 39h  ;  Aug 33h  ;  Sep 36h  ;  Oct 16h  ;  Nov 23h  ;  Dec 22h

Bass / low strings
Jan 28h  ;  Feb 29h  ;  Mar 27h  ;  Apr 23h  ;  May 38h  ;  Jun 30h  ;  Jul 30h  ;  Aug 40h  ;  Sep 38h  ;  Oct 22h  ;  Nov 49h  ;  Dec 35h

Loft / pipe organ
Jan 62h  ;  Feb 54h  ;  Mar 36h  ;  Apr 49h  ;  May 61h  ;  Jun 49h  ;  Jul 46h  ;  Aug 40h  ;  Sep 53h  ;  Oct 52h  ;  Nov 60h  ;  Dec 61h

Apron / edge pickup
Jan 79h  ;  Feb 74h  ;  Mar 77h  ;  Apr 63h  ;  May 80h  ;  Jun 60h  ;  Jul 55h  ;  Aug 79h  ;  Sep 78h  ;  Oct 54h  ;  Nov 68h  ;  Dec 80h

Drum / kick
Jan 34h  ;  Feb 34h  ;  Mar 42h  ;  Apr 26h  ;  May 17h  ;  Jun 29h  ;  Jul 45h  ;  Aug 36h  ;  Sep 18h  ;  Oct 43h  ;  Nov 37h  ;  Dec 28h

Flute / woodwinds
Jan 45h  ;  Feb 41h  ;  Mar 56h  ;  Apr 68h  ;  May 43h  ;  Jun 54h  ;  Jul 51h  ;  Aug 38h  ;  Sep 42h  ;  Oct 63h  ;  Nov 58h  ;  Dec 42h

Reeds / brass
Jan 41h  ;  Feb 43h  ;  Mar 34h  ;  Apr 55h  ;  May 51h  ;  Jun 41h  ;  Jul 43h  ;  Aug 40h  ;  Sep 45h  ;  Oct 33h  ;  Nov 61h  ;  Dec 63h

Bench / music stand
Jan 40h  ;  Feb 56h  ;  Mar 31h  ;  Apr 52h  ;  May 48h  ;  Jun 47h  ;  Jul 41h  ;  Aug 32h  ;  Sep 34h  ;  Oct 46h  ;  Nov 54h  ;  Dec 28h

Grand / lid pair
Jan 45h  ;  Feb 41h  ;  Mar 19h  ;  Apr 24h  ;  May 35h  ;  Jun 17h  ;  Jul 42h  ;  Aug 46h  ;  Sep 24h  ;  Oct 26h  ;  Nov 28h  ;  Dec 38h

Solo / vocal
Jan 60h  ;  Feb 60h  ;  Mar 43h  ;  Apr 47h  ;  May 63h  ;  Jun 57h  ;  Jul 69h  ;  Aug 51h  ;  Sep 54h  ;  Oct 66h  ;  Nov 52h  ;  Dec 54h

Where two performers share a stand, use the narrow stereo bar. Foam pads keep the bar from rattling against the clip. For a hum that follows the piano cable, swap the lead at the stage end before escalating to the recording team. Note the affected socket on the console map.

Remote sources

Input alias / route, occupied hours from January

House / room mic
Jan 16h  ;  Feb 40h  ;  Mar 12h  ;  Apr 32h  ;  May 31h  ;  Jun 40h  ;  Jul 39h  ;  Aug 42h  ;  Sep 32h  ;  Oct 39h  ;  Nov 16h  ;  Dec 36h

Back / gallery
Jan 59h  ;  Feb 47h  ;  Mar 44h  ;  Apr 34h  ;  May 59h  ;  Jun 35h  ;  Jul 47h  ;  Aug 35h  ;  Sep 41h  ;  Oct 46h  ;  Nov 48h  ;  Dec 52h

Wing / prompt
Jan 25h  ;  Feb 41h  ;  Mar 36h  ;  Apr 43h  ;  May 26h  ;  Jun 53h  ;  Jul 53h  ;  Aug 34h  ;  Sep 33h  ;  Oct 40h  ;  Nov 50h  ;  Dec 34h

Lobby / show relay
Jan 63h  ;  Feb 43h  ;  Mar 60h  ;  Apr 72h  ;  May 48h  ;  Jun 46h  ;  Jul 71h  ;  Aug 68h  ;  Sep 66h  ;  Oct 58h  ;  Nov 68h  ;  Dec 53h

Cellar / relay return
Jan 59h  ;  Feb 59h  ;  Mar 69h  ;  Apr 63h  ;  May 73h  ;  Jun 52h  ;  Jul 57h  ;  Aug 50h  ;  Sep 43h  ;  Oct 67h  ;  Nov 69h  ;  Dec 69h

Desk / announcement
Jan 35h  ;  Feb 40h  ;  Mar 42h  ;  Apr 53h  ;  May 47h  ;  Jun 57h  ;  Jul 43h  ;  Aug 53h  ;  Sep 38h  ;  Oct 28h  ;  Nov 54h  ;  Dec 44h

Choir / risers
Jan 74h  ;  Feb 60h  ;  Mar 59h  ;  Apr 74h  ;  May 77h  ;  Jun 68h  ;  Jul 60h  ;  Aug 64h  ;  Sep 80h  ;  Oct 60h  ;  Nov 66h  ;  Dec 75h

Harp / plucked strings
Jan 58h  ;  Feb 54h  ;  Mar 83h  ;  Apr 62h  ;  May 64h  ;  Jun 82h  ;  Jul 63h  ;  Aug 80h  ;  Sep 66h  ;  Oct 58h  ;  Nov 60h  ;  Dec 83h

Stalls / audience
Jan 69h  ;  Feb 66h  ;  Mar 47h  ;  Apr 44h  ;  May 68h  ;  Jun 71h  ;  Jul 63h  ;  Aug 60h  ;  Sep 59h  ;  Oct 48h  ;  Nov 55h  ;  Dec 52h

Screen / playback
Jan 57h  ;  Feb 72h  ;  Mar 57h  ;  Apr 62h  ;  May 55h  ;  Jun 58h  ;  Jul 58h  ;  Aug 66h  ;  Sep 73h  ;  Oct 66h  ;  Nov 56h  ;  Dec 72h

Box / translation
Jan 58h  ;  Feb 41h  ;  Mar 46h  ;  Apr 43h  ;  May 50h  ;  Jun 66h  ;  Jul 38h  ;  Aug 51h  ;  Sep 44h  ;  Oct 49h  ;  Nov 45h  ;  Dec 45h

Desk two / headset
Jan 66h  ;  Feb 77h  ;  Mar 76h  ;  Apr 59h  ;  May 67h  ;  Jun 56h  ;  Jul 73h  ;  Aug 55h  ;  Sep 53h  ;  Oct 75h  ;  Nov 78h  ;  Dec 64h

Section 7. Remote relay
The lobby relay carries the live programme except during closed rehearsals. When the service is interrupted, a light over the information screen indicates that an announcement is due. The screen itself belongs to the catering company. This contract covers the relay cable up to the wall box and does not include repairs inside the screen.

A recording request must include a signed release from the ensemble. Deliver approved recordings on a numbered memory card. The sound office keeps a duplicate for eleven days. Cards left at reception are forwarded to the venue office each weekend. Audience recordings fall outside this agreement.
```

## orbit-b · development · en · docx

1154 code points · 2 chunks · SHA-256 8dc2960d0046f1c010571e39d2333cac05c8e07bc365c60f96173e7fd150ffd1

```text
Year-end use by route, input alias first. The routing register includes monitoring time. Totals are for internal planning.
Canopy   ceiling pair   377
Circle   front row   690
North   stage return   312
Bass   low strings   389
Loft   pipe organ   623
Apron   edge pickup   847
Drum   kick   389
Flute   woodwinds   601
Reeds   brass   550
Bench   music stand   509
Grand   lid pair   385
Solo   vocal   676
House   room mic   375
Back   gallery   547
Wing   prompt   468
Lobby   show relay   716
Cellar   relay return   730
Desk   announcement   534
Choir   risers   817
Harp   plucked strings   813
Stalls   audience   702
Screen   playback   752
Box   translation   576
Desk two   headset   799
Orbit Halls service rates
Small ensembles can reserve a technician for 73 credits per hour. The rehearsal room costs 37 credits per hour and includes a music stand. Evening hours are billed at the same rate.
Use OH-5Z for a wireless bodypack. OH-52 is the spare windscreen. Only a technician may change the channel map. Check packs back in at the equipment hatch before collecting personal bags. A rehearsal reservation is independent of a recording order.
```

## orbit-c · development · en · pdf

193 code points · 1 chunks · SHA-256 a9ac4c1551b342ab405783f68adbadb8295006b851e7a80e71f12fb3c12a917a

```text
Orbit / rehearsal room keys
The caretaker collects rehearsal room keys at the south staircase.
Lock the changing booths after the final call. Lost keys must be reported before
leaving the hall.
```

## dune-a · held_out · fr · docx

4251 code points · 5 chunks · SHA-256 0b8cd852e682f304d03806e0c20e47cf9270aac937f2214d85e728eff0b1bacb

```text
Dune Claire — relevé de terrain et protocole de suivi
Dans la réserve Dune Claire, la première visite se fait à marée basse. Lire les piquets depuis la passerelle pour éviter de piétiner les jeunes pousses. Le témoin rouge désigne la limite de la parcelle expérimentale. Une laisse de mer peut masquer les deux derniers repères. Reporter les plantes vivaces par station, sur douze campagnes successives. La seconde campagne a eu lieu après la grande pluie.
Observation du secteur est
La rangée de ganivelles posée à la fin de l’hiver a retenu un bourrelet de sable très fin. Aucun plant ne traverse encore le bourrelet. Nous avons donc déplacé la règle de mesure de deux pas vers la mer. Un cercle noir permet de retrouver sa position précédente sur les clichés du printemps.
Versant mer
Espèce / station
relevés par campagne
Oyat / sable nu
C01 36
C02 26
C03 31
C04 38
C05 38
C06 48
C07 19
C08 31
C09 22
C10 33
C11 24
C12 36
Panicaut / grille sud
C01 40
C02 65
C03 54
C04 54
C05 65
C06 49
C07 52
C08 42
C09 52
C10 65
C11 39
C12 49
Immortelle / auvent
C01 26
C02 44
C03 31
C04 44
C05 41
C06 23
C07 37
C08 32
C09 32
C10 32
C11 45
C12 47
Euphorbe / terrasse
C01 41
C02 47
C03 33
C04 43
C05 39
C06 57
C07 47
C08 57
C09 32
C10 35
C11 30
C12 59
Liseron / fossé central
C01 65
C02 46
C03 47
C04 64
C05 57
C06 49
C07 43
C08 52
C09 51
C10 55
C11 48
C12 61
Luzerne / banquette
C01 61
C02 73
C03 68
C04 66
C05 65
C06 55
C07 62
C08 78
C09 69
C10 59
C11 77
C12 54
Giroflée / canal sec
C01 46
C02 47
C03 20
C04 28
C05 25
C06 46
C07 38
C08 23
C09 35
C10 17
C11 47
C12 45
Chiendent / dalle claire
C01 33
C02 34
C03 36
C04 43
C05 27
C06 41
C07 36
C08 35
C09 45
C10 26
C11 38
C12 34
Silène / platier
C01 48
C02 51
C03 40
C04 44
C05 39
C06 30
C07 50
C08 40
C09 39
C10 39
C11 55
C12 54
Criste / rochers
C01 47
C02 49
C03 28
C04 30
C05 45
C06 27
C07 25
C08 34
C09 46
C10 47
C11 24
C12 27
Orpin / crête
C01 63
C02 59
C03 59
C04 45
C05 54
C06 41
C07 63
C08 55
C09 47
C10 60
C11 43
C12 56
Armoise / corniche
C01 41
C02 43
C03 49
C04 44
C05 39
C06 39
C07 58
C08 53
C09 61
C10 61
C11 60
C12 42
Versant abrité
Espèce / station
relevés par campagne
Sedum / terrasse basse
C01 44
C02 37
C03 28
C04 26
C05 18
C06 22
C07 33
C08 19
C09 24
C10 35
C11 24
C12 45
Yucca / clôture
C01 68
C02 70
C03 48
C04 66
C05 73
C06 55
C07 66
C08 74
C09 50
C10 60
C11 68
C12 63
Atriplex / jardin
C01 68
C02 48
C03 69
C04 55
C05 55
C06 56
C07 43
C08 52
C09 71
C10 46
C11 44
C12 57
Salicorne / chenal
C01 79
C02 63
C03 61
C04 81
C05 79
C06 55
C07 73
C08 73
C09 55
C10 53
C11 58
C12 67
Limonium / au bord du gué
C01 70
C02 57
C03 79
C04 71
C05 65
C06 52
C07 67
C08 58
C09 66
C10 70
C11 77
C12 66
Soude / îlot
C01 27
C02 45
C03 43
C04 33
C05 27
C06 35
C07 55
C08 34
C09 44
C10 37
C11 28
C12 52
Roquette / serre froide
C01 38
C02 47
C03 40
C04 23
C05 23
C06 27
C07 23
C08 44
C09 44
C10 30
C11 34
C12 33
La dune mobile a recouvert le sentier des écoles. En attendant la remise en état, les classes rejoignent le belvédère par le chemin du moulin. Le passage des chariots reste interdit sur cette déviation. Les observations par temps couvert sont recevables si le repère au sol reste visible sur la photo.
Pavot / talus
C01 47
C02 43
C03 23
C04 40
C05 29
C06 38
C07 53
C08 46
C09 47
C10 26
C11 53
C12 30
Obione / fosse saline
C01 50
C02 49
C03 54
C04 64
C05 75
C06 59
C07 71
C08 66
C09 52
C10 66
C11 54
C12 77
Lavande / sentier creux
C01 56
C02 38
C03 40
C04 59
C05 61
C06 46
C07 36
C08 54
C09 35
C10 61
C11 44
C12 37
Statice / contrebas
C01 56
C02 56
C03 36
C04 52
C05 56
C06 44
C07 45
C08 51
C09 33
C10 40
C11 61
C12 43
Arroche / ruisseau
C01 71
C02 68
C03 60
C04 62
C05 63
C06 45
C07 68
C08 49
C09 57
C10 59
C11 69
C12 49
Les sacs de graines sont numérotés à la main. Aucun prélèvement dans les secteurs fermés au public ne peut être partagé avec les écoles. Les élèves peuvent ouvrir les sachets de démonstration dans le local pédagogique, à condition de ranger les enveloppes vides avec leurs fiches.
Bilan de saison. Les boutures qui ont pris sont déplacées vers le jardin des essais. Pour recevoir les plants, la pépinière demande la carte de provenance et non le ticket du transporteur. Les caisses de reprise restent sur la terrasse jusqu'au départ. Le comptage ne porte que sur les pieds vivants.
```

## dune-b · held_out · fr · md

1200 code points · 2 chunks · SHA-256 723da64d10ecac874f3c6eb04448c7a3dd88a87f98b5bfd27bf7a5a8c684c351

```text
# Cumuls de terrain. Les nombres additionnent les observations et ne représentent donc pas la population permanente.

Oyat   sable nu   382

Panicaut   grille sud   626

Immortelle   auvent   434

Euphorbe   terrasse   520

Liseron   fossé central   638

Luzerne   banquette   787

Giroflée   canal sec   417

Chiendent   dalle claire   428

Silène   platier   529

Criste   rochers   429

Orpin   crête   645

Armoise   corniche   590

Sedum   terrasse basse   355

Yucca   clôture   761

Atriplex   jardin   664

Salicorne   chenal   797

Limonium   au bord du gué   798

Soude   îlot   460

Roquette   serre froide   406

Pavot   talus   475

Obione   fosse saline   737

Lavande   sentier creux   567

Statice   contrebas   573

Arroche   ruisseau   720

Dune Claire, calendrier initial
La visite guidée des graines part à 09 h 20 le samedi. Les groupes réservés se présentent à la barrière dix minutes avant le départ. L’atelier des herbiers dure 55 minutes, dont une courte présentation du séchoir.
Le laissez-passer DC-44 ouvre le jardin des essais. DC-45 donne accès au sentier bas. Les accompagnateurs remettent leurs cartes à la sortie, même si le groupe prend ensuite le car pour la plage.
```

## dune-c · held_out · fr · pdf

886 code points · 1 chunks · SHA-256 4d1c0763852bb181d6f64c37f779f05791e23c2e84aeb3cda69b250cb0a13fa1

```text
Dune Claire / feuille de liaison pour les sorties scolaires
Le minibus s'arrête au parking bas. Les groupes emportent leurs propres carnets à
dessin. Nous prêtons les loupes de poche, mais les jumelles fixes restent sur le
promontoire pendant toute la durée du parcours.
Les réservations effectuées par le musée sont transmises directement au
secrétariat. Les groupes indépendants passent au guichet pour retirer les fiches
de visite. Une carte en relief est disponible à la demande. Les jeux de piste ont
lieu à proximité de la serre et nécessitent un animateur distinct.
Le nouvel horaire figure sur la page suivante. Les billets émis avant ce
changement restent valables sans échange.
Dune Claire, nouveau calendrier
La visite guidée des graines part à 10 h 20 le samedi.
Les visiteurs du jardin doivent rester sur le platelage. Les fauteuils de prêt
sont rangés au pied de la rampe.
```

## sedge-a · held_out · en · txt

4790 code points · 6 chunks · SHA-256 6492ea3a3b0ebeb7fae7f03db10a2b4b8a60dc7f5c0da9ed4a2dac97f246c527

```text
Blue Sedge — mutual aid desk minutes and routing record
Blue Sedge will host a weekend exchange of small household items. Donated lamps go to the window counter. All other items enter through the side door. For volunteers without a locker, the coordinator can reserve a canvas sack. The next sheet lists weekly transfers between the sorting room and individual teams during the twelve weeks of the pilot. Damaged packing is counted on a separate sheet.
Permanent teams
Team / items transferred per pilot week
Shade / small vases
Weeks 01-04 [57, 36, 36, 66]  ;  Weeks 05-08 [37, 59, 54, 65]  ;  Weeks 09-12 [55, 63, 58, 59]   Moves this cycle = 645
Sprout / planters
Weeks 01-04 [64, 80, 77, 56]  ;  Weeks 05-08 [65, 73, 75, 63]  ;  Weeks 09-12 [84, 74, 82, 68]   Moves this cycle = 861
Basin / mixing bowls
Weeks 01-04 [55, 47, 50, 31]  ;  Weeks 05-08 [33, 51, 53, 52]  ;  Weeks 09-12 [36, 54, 42, 35]   Moves this cycle = 539
Tassel / curtains
Weeks 01-04 [67, 60, 67, 71]  ;  Weeks 05-08 [53, 59, 55, 45]  ;  Weeks 09-12 [65, 55, 43, 47]   Moves this cycle = 687
Plinth / frames
Weeks 01-04 [42, 48, 50, 41]  ;  Weeks 05-08 [39, 54, 50, 35]  ;  Weeks 09-12 [48, 52, 58, 59]   Moves this cycle = 576
Dawn / table lamps
Weeks 01-04 [21, 20, 37, 37]  ;  Weeks 05-08 [42, 28, 28, 12]  ;  Weeks 09-12 [28, 14, 16, 36]   Moves this cycle = 319
Birch / trays
Weeks 01-04 [34, 37, 46, 40]  ;  Weeks 05-08 [59, 45, 44, 42]  ;  Weeks 09-12 [43, 34, 47, 38]   Moves this cycle = 509
Willow / baskets
Weeks 01-04 [54, 62, 48, 52]  ;  Weeks 05-08 [63, 59, 54, 56]  ;  Weeks 09-12 [48, 63, 71, 65]   Moves this cycle = 695
Ripple / cut glass
Weeks 01-04 [28, 42, 36, 16]  ;  Weeks 05-08 [27, 34, 23, 34]  ;  Weeks 09-12 [36, 26, 29, 42]   Moves this cycle = 373
Spoke / placemats
Weeks 01-04 [51, 67, 61, 40]  ;  Weeks 05-08 [47, 64, 42, 40]  ;  Weeks 09-12 [55, 50, 55, 51]   Moves this cycle = 623
Bolt / fasteners
Weeks 01-04 [36, 30, 46, 54]  ;  Weeks 05-08 [29, 46, 50, 46]  ;  Weeks 09-12 [43, 49, 37, 51]   Moves this cycle = 517
Oar / utensils
Weeks 01-04 [31, 27, 43, 34]  ;  Weeks 05-08 [14, 39, 31, 26]  ;  Weeks 09-12 [40, 37, 32, 29]   Moves this cycle = 383
Treasurer’s report
The hall offered use of two folding tables for a season in return for a place on the publicity sheet. A correction to the printing bill released enough funds for a covered trolley. The committee postponed the decision about hiring an additional room until the attendance figures can be compared with the autumn market.
Weekend volunteers
Team / items transferred per pilot week
Rivet / small tools
Weeks 01-04 [35, 27, 45, 43]  ;  Weeks 05-08 [30, 44, 18, 32]  ;  Weeks 09-12 [37, 26, 35, 27]   Moves this cycle = 399
Cobble / coasters
Weeks 01-04 [19, 43, 24, 37]  ;  Weeks 05-08 [16, 42, 39, 21]  ;  Weeks 09-12 [45, 22, 17, 41]   Moves this cycle = 366
Fern / trellises
Weeks 01-04 [82, 68, 62, 77]  ;  Weeks 05-08 [71, 69, 80, 59]  ;  Weeks 09-12 [76, 57, 79, 57]   Moves this cycle = 837
Salt / salt cellars
Weeks 01-04 [31, 34, 18, 42]  ;  Weeks 05-08 [41, 24, 35, 39]  ;  Weeks 09-12 [26, 28, 39, 17]   Moves this cycle = 374
Fawn / toys
Weeks 01-04 [53, 70, 49, 71]  ;  Weeks 05-08 [63, 61, 53, 57]  ;  Weeks 09-12 [54, 62, 55, 52]   Moves this cycle = 700
Rust / hinges
Weeks 01-04 [57, 67, 71, 67]  ;  Weeks 05-08 [55, 43, 47, 48]  ;  Weeks 09-12 [48, 55, 56, 45]   Moves this cycle = 659
The rain on market day exposed a gap between the tents. Items with water marks should be moved to the drying rack behind the stage curtain. Do not offer them for exchange until a steward has initialled the tag. The radio team will arrange another collection if the rack fills up.
Pearl / plates
Weeks 01-04 [79, 65, 51, 80]  ;  Weeks 05-08 [50, 76, 59, 79]  ;  Weeks 09-12 [71, 75, 56, 63]   Moves this cycle = 804
Azure / tiles
Weeks 01-04 [41, 44, 30, 46]  ;  Weeks 05-08 [36, 34, 53, 55]  ;  Weeks 09-12 [39, 25, 31, 33]   Moves this cycle = 467
Honey / storage jars
Weeks 01-04 [53, 32, 52, 36]  ;  Weeks 05-08 [45, 31, 56, 53]  ;  Weeks 09-12 [48, 38, 43, 44]   Moves this cycle = 531
Amberline / shades
Weeks 01-04 [19, 23, 36, 33]  ;  Weeks 05-08 [31, 18, 10, 10]  ;  Weeks 09-12 [30, 13, 20, 13]   Moves this cycle = 256
Seam / blankets
Weeks 01-04 [52, 78, 72, 71]  ;  Weeks 05-08 [79, 79, 78, 73]  ;  Weeks 09-12 [64, 80, 62, 80]   Moves this cycle = 868
Jigsaw / games
Weeks 01-04 [27, 24, 30, 42]  ;  Weeks 05-08 [22, 35, 47, 29]  ;  Weeks 09-12 [23, 41, 48, 41]   Moves this cycle = 409
Closing motion approved. A donor can withdraw an unswapped object by showing the green receipt. Mark the object as reclaimed in the bound ledger. The exchange tokens for returned goods are void. Send unused tokens through the shredder before the last coordinator leaves. Keys go to the duty steward at the gate.
```

## sedge-b · held_out · en · docx

1458 code points · 2 chunks · SHA-256 e84bf78ce3333ea882ba54b834a9dab48d17d10f220538fc4335de91a884a247

```text
Stock committee attachment. Transfer totals include goods moved back to the sorting room for another check.
Shade   small vases   645
Sprout   planters   861
Basin   mixing bowls   539
Tassel   curtains   687
Plinth   frames   576
Dawn   table lamps   319
Birch   trays   509
Willow   baskets   695
Ripple   cut glass   373
Spoke   placemats   623
Bolt   fasteners   517
Oar   utensils   383
Rivet   small tools   399
Cobble   coasters   366
Fern   trellises   837
Salt   salt cellars   374
Fawn   toys   700
Rust   hinges   659
Pearl   plates   804
Azure   tiles   467
Honey   storage jars   531
Amberline   shades   256
Seam   blankets   868
Jigsaw   games   409
Blue Sedge / volunteer circular
The Sunday meal voucher covers one hot dish. Pick up a voucher at the garden kiosk. To register a returned lamp, scan BS-348. A new donation uses BS-384 instead. The main tent can take 64 visitors at once. In the smaller tent leave room for 46 visitors.
Night volunteers can use the bus stop shelter during breaks. In wet weather the kitchen moves into the school building and the same vouchers apply. Extra servings depend on supplies.
Proposal from the repair corner
Visitors often ask for matching pieces when they bring in part of a set. A small notice board could carry drawings of the missing pieces, with a reference to the current table. The chair asked that old drawings be removed each evening. A motion to extend the scheme to clothing was withdrawn.
```

## sedge-c · held_out · en · pdf

188 code points · 1 chunks · SHA-256 66297608737dae2775f9360436ab7d0551f3323b94543678293aaa6463b6e837

```text
Blue Sedge / final steward circular
Pick up a Sunday meal voucher at the school porch.
The meal still consists of one hot dish. Take the paper slip to the kitchen before
joining the queue.
```

## luciole-a · held_out · fr · md

5018 code points · 6 chunks · SHA-256 6c8fb35e83401ab96c9bd935c0739b9194d5f86a41a2fcb7c302503cab620dd3

```text
# Luciole — cahier des essais de signalétique en gare

La coopérative Luciole étudie la lecture des panneaux dans les gares couvertes. Les essais se font avec un jeu de pictogrammes sans texte. La lune blanche indique le salon de repos. Les commentaires sont enregistrés après le parcours pour éviter que les consignes ne donnent des indices. Chaque série ci-dessous regroupe douze sessions de cent lectures, avec le nombre de réponses correctes.

Accès et correspondances

Signe / destination, bonnes lectures sur cent

Boussole / hall principal
29/100  ;  57/100  ;  57/100  ;  44/100  ;  49/100  ;  38/100  ;  37/100  ;  40/100  ;  32/100  ;  36/100  ;  50/100  ;  44/100

Grille / sortie
42/100  ;  57/100  ;  63/100  ;  61/100  ;  49/100  ;  52/100  ;  48/100  ;  55/100  ;  56/100  ;  58/100  ;  67/100  ;  42/100

Triangle / ascenseur
62/100  ;  63/100  ;  66/100  ;  54/100  ;  74/100  ;  63/100  ;  78/100  ;  57/100  ;  76/100  ;  72/100  ;  51/100  ;  75/100

Escalier / passage bas
30/100  ;  30/100  ;  29/100  ;  48/100  ;  29/100  ;  29/100  ;  52/100  ;  35/100  ;  35/100  ;  55/100  ;  31/100  ;  26/100

Flèche / quai
68/100  ;  54/100  ;  66/100  ;  70/100  ;  68/100  ;  57/100  ;  76/100  ;  56/100  ;  52/100  ;  67/100  ;  55/100  ;  66/100

Cabine / appel
49/100  ;  51/100  ;  38/100  ;  40/100  ;  46/100  ;  49/100  ;  39/100  ;  35/100  ;  34/100  ;  62/100  ;  52/100  ;  44/100

Vélo / garage
59/100  ;  57/100  ;  57/100  ;  77/100  ;  67/100  ;  55/100  ;  65/100  ;  74/100  ;  49/100  ;  53/100  ;  67/100  ;  48/100

Couloir / navette
76/100  ;  82/100  ;  74/100  ;  57/100  ;  66/100  ;  84/100  ;  65/100  ;  80/100  ;  55/100  ;  54/100  ;  59/100  ;  78/100

Train / express
27/100  ;  40/100  ;  43/100  ;  13/100  ;  31/100  ;  34/100  ;  18/100  ;  43/100  ;  31/100  ;  42/100  ;  19/100  ;  18/100

Carré / taxi
37/100  ;  60/100  ;  43/100  ;  58/100  ;  38/100  ;  50/100  ;  50/100  ;  51/100  ;  40/100  ;  54/100  ;  44/100  ;  53/100

Losange / tramway
59/100  ;  48/100  ;  68/100  ;  56/100  ;  55/100  ;  50/100  ;  59/100  ;  60/100  ;  49/100  ;  49/100  ;  55/100  ;  62/100

Voiture / parking
29/100  ;  55/100  ;  51/100  ;  44/100  ;  31/100  ;  52/100  ;  30/100  ;  36/100  ;  37/100  ;  47/100  ;  45/100  ;  38/100

Carnet des observateurs
Un groupe a suivi le reflet de la grande baie au lieu de la série de cercles peints au sol. Nous avons répété le trajet après la fermeture des stores. La différence apparaît surtout à la sortie du souterrain. Les passages supplémentaires ne sont pas intégrés au tableau de référence.

Confort et services

Signe / destination, bonnes lectures sur cent

Goutte / point eau
69/100  ;  62/100  ;  55/100  ;  63/100  ;  65/100  ;  64/100  ;  70/100  ;  74/100  ;  69/100  ;  59/100  ;  71/100  ;  57/100

Tasse / buffet
21/100  ;  41/100  ;  46/100  ;  28/100  ;  45/100  ;  28/100  ;  46/100  ;  44/100  ;  42/100  ;  23/100  ;  24/100  ;  26/100

Fauteuil / attente
70/100  ;  56/100  ;  62/100  ;  64/100  ;  55/100  ;  45/100  ;  65/100  ;  75/100  ;  61/100  ;  57/100  ;  74/100  ;  71/100

Loupe / objets trouvés
41/100  ;  39/100  ;  19/100  ;  29/100  ;  17/100  ;  14/100  ;  13/100  ;  26/100  ;  31/100  ;  33/100  ;  22/100  ;  37/100

Livre / kiosque
77/100  ;  83/100  ;  59/100  ;  70/100  ;  63/100  ;  54/100  ;  75/100  ;  70/100  ;  58/100  ;  61/100  ;  55/100  ;  82/100

Lune / repos
33/100  ;  40/100  ;  30/100  ;  34/100  ;  19/100  ;  22/100  ;  26/100  ;  14/100  ;  14/100  ;  15/100  ;  40/100  ;  35/100

Quand un reflet masque une flèche depuis le bas de l’escalier, incliner la plaque vers le quai. Le panneau placé sur la mezzanine sert de témoin et reste vertical. Comparer les observations de jour avec la séance du soir. Les écrans éteints ne sont pas comptés parmi les réponses erronées.

Panier / consigne
68/100  ;  54/100  ;  58/100  ;  62/100  ;  68/100  ;  61/100  ;  51/100  ;  63/100  ;  63/100  ;  57/100  ;  45/100  ;  57/100

Nuage / abri
57/100  ;  73/100  ;  52/100  ;  74/100  ;  67/100  ;  48/100  ;  53/100  ;  61/100  ;  62/100  ;  74/100  ;  64/100  ;  56/100

Enveloppe / courrier
27/100  ;  31/100  ;  14/100  ;  21/100  ;  36/100  ;  35/100  ;  16/100  ;  35/100  ;  25/100  ;  41/100  ;  29/100  ;  18/100

Fourchette / restaurant
33/100  ;  22/100  ;  18/100  ;  23/100  ;  45/100  ;  28/100  ;  17/100  ;  45/100  ;  22/100  ;  23/100  ;  31/100  ;  21/100

Étoile / accueil
68/100  ;  57/100  ;  51/100  ;  67/100  ;  61/100  ;  58/100  ;  70/100  ;  75/100  ;  69/100  ;  73/100  ;  56/100  ;  54/100

Cercle / point de rencontre
43/100  ;  40/100  ;  45/100  ;  48/100  ;  36/100  ;  27/100  ;  33/100  ;  24/100  ;  40/100  ;  48/100  ;  47/100  ;  33/100

Au terme des essais, les photos des maquettes sont confiées au studio graphique. Les plaques témoins vont aux archives de la gare. Le compte rendu final doit préciser le sens de circulation du groupe et la couleur du fond. Les lectures à distance sont publiées à part pour chaque type de police.
```

## luciole-b · held_out · fr · txt

1430 code points · 2 chunks · SHA-256 703deb2e2399d732c8d511240c4a2a4a0e7335a5d40b710e83cf87283b7295a3

```text
Somme des réponses correctes sur les douze séances. Les lignes ne sont pas des pourcentages.
Boussole   hall principal   513
Grille   sortie   650
Triangle   ascenseur   791
Escalier   passage bas   429
Flèche   quai   755
Cabine   appel   539
Vélo   garage   728
Couloir   navette   830
Train   express   359
Carré   taxi   578
Losange   tramway   670
Voiture   parking   495
Goutte   point eau   778
Tasse   buffet   414
Fauteuil   attente   755
Loupe   objets trouvés   321
Livre   kiosque   807
Lune   repos   322
Panier   consigne   707
Nuage   abri   741
Enveloppe   courrier   328
Fourchette   restaurant   328
Étoile   accueil   759
Cercle   point de rencontre   464
Luciole / commande de juin
Le cadre intérieur mesure 720 mm de large. Le cadre extérieur mesure 760 mm de large. La peinture de fond est livrée par seaux.
La pose de la série azur commence le 12 octobre. Pour les panneaux mats choisir le film LU-8M. Le film LU-8N est brillant. Avant application, laisser les plaques une journée dans le local technique pour les mettre à température. Prévoir un rouleau supplémentaire pour les échantillons de contrôle.
Pour le prochain essai, remplacer le carton blanc par une plaque de verre dépoli. Conserver la hauteur des caractères et les espacements du premier tirage. L’équipe du matin préparera le parcours dans l’ordre inverse pour distinguer les erreurs de lecture des hésitations liées à la découverte du hall.
```

## luciole-c · held_out · fr · docx

183 code points · 1 chunks · SHA-256 53bdf94072feedbd3e8fd414ac6f9886e57b49894356b13778a7da47d2b9e4e9

```text
Luciole — avenant au planning de juin
Série azur
La pose de la série azur commence le 15 octobre.
La pose de la série cuivre est maintenue. Signaler les quais occupés à la permanence.
```

## spool-a · held_out · en · docx

4145 code points · 5 chunks · SHA-256 8e091c6482b571bc97fe8ef9720f7bc89657a49c31b3e537c01b230cad40b6ca

```text
Spool Dispatch — neighbourhood parcel service manual
Spool Dispatch brings parcels from local shops to shared collection points. A customer can request a paper notification at the bakery counter. Leave a second copy inside the parcel wallet. The route book below records completed deliveries in the first twelve trading days after the street closure. Parcels handed back to shops do not count. Count two orders to one household separately.
Shop routes
Route / drop point
parcels delivered per trading day
Mill / newsagent
D1 62
D2 47
D3 50
D4 61
D5 56
D6 60
D7 64
D8 49
D9 49
D10 59
D11 44
D12 53
Total parcels 654
Orchard / cobbler
D1 67
D2 55
D3 79
D4 62
D5 59
D6 63
D7 82
D8 58
D9 75
D10 52
D11 72
D12 81
Total parcels 805
Vale / grocer
D1 37
D2 31
D3 49
D4 57
D5 55
D6 60
D7 48
D8 58
D9 42
D10 59
D11 44
D12 49
Total parcels 589
Hollow / bicycle shop
D1 54
D2 63
D3 50
D4 67
D5 55
D6 64
D7 64
D8 61
D9 75
D10 56
D11 75
D12 51
Total parcels 735
Drivers who find the pedestrian bridge closed can reach the arcade through the old dairy yard. The lane alongside the dairy is private. Do not block it while waiting for a handcart. On the return leg pick up folded cartons at the cycle shed. Flatten any boxes with loose staples before loading.
Heath / café
D1 60
D2 65
D3 43
D4 48
D5 57
D6 50
D7 62
D8 46
D9 54
D10 67
D11 60
D12 46
Total parcels 658
Slope / studio
D1 51
D2 55
D3 49
D4 60
D5 38
D6 37
D7 31
D8 56
D9 42
D10 39
D11 42
D12 47
Total parcels 547
Moss / bakery
D1 19
D2 31
D3 44
D4 36
D5 16
D6 24
D7 36
D8 14
D9 41
D10 40
D11 33
D12 18
Total parcels 352
Canal / library
D1 68
D2 77
D3 52
D4 78
D5 57
D6 70
D7 61
D8 55
D9 71
D10 74
D11 77
D12 72
Total parcels 812
Vine / locksmith
D1 15
D2 21
D3 16
D4 23
D5 24
D6 29
D7 39
D8 19
D9 27
D10 16
D11 31
D12 36
Total parcels 296
Briar / butcher
D1 71
D2 51
D3 54
D4 68
D5 53
D6 53
D7 46
D8 63
D9 65
D10 56
D11 65
D12 59
Total parcels 704
Cherrywood / stationer
D1 28
D2 51
D3 40
D4 42
D5 29
D6 53
D7 38
D8 50
D9 54
D10 25
D11 31
D12 41
Total parcels 482
Pier / warehouse
D1 39
D2 54
D3 34
D4 45
D5 30
D6 50
D7 48
D8 46
D9 52
D10 43
D11 44
D12 35
Total parcels 520
Household routes
Route / drop point
parcels delivered per trading day
Ivory / main entrance
D1 50
D2 52
D3 48
D4 56
D5 36
D6 59
D7 60
D8 57
D9 65
D10 62
D11 58
D12 46
Total parcels 649
Arcade / loading dock
D1 20
D2 29
D3 19
D4 36
D5 31
D6 29
D7 20
D8 19
D9 15
D10 20
D11 17
D12 16
Total parcels 271
Meadow / courtyard
D1 54
D2 43
D3 47
D4 35
D5 38
D6 39
D7 42
D8 35
D9 34
D10 30
D11 37
D12 51
Total parcels 485
Mount / steps
D1 76
D2 70
D3 66
D4 65
D5 79
D6 79
D7 64
D8 81
D9 65
D10 67
D11 64
D12 55
Total parcels 831
River / mailroom
D1 47
D2 44
D3 45
D4 53
D5 37
D6 56
D7 34
D8 37
D9 44
D10 31
D11 49
D12 29
Total parcels 506
Bank / bus shelter
D1 41
D2 56
D3 42
D4 50
D5 37
D6 51
D7 46
D8 42
D9 52
D10 48
D11 51
D12 38
Total parcels 554
Eastgate / bridge
D1 58
D2 49
D3 48
D4 68
D5 66
D6 55
D7 60
D8 65
D9 47
D10 69
D11 64
D12 73
Total parcels 722
Hillside / wicket
D1 38
D2 34
D3 45
D4 24
D5 44
D6 35
D7 36
D8 41
D9 51
D10 25
D11 54
D12 32
Total parcels 459
Valley / driveway
D1 66
D2 67
D3 41
D4 52
D5 48
D6 61
D7 45
D8 39
D9 59
D10 59
D11 50
D12 69
Total parcels 656
Park / side gate
D1 52
D2 64
D3 75
D4 54
D5 73
D6 69
D7 71
D8 54
D9 71
D10 76
D11 69
D12 65
Total parcels 793
Ridge / common room
D1 49
D2 24
D3 37
D4 44
D5 47
D6 36
D7 36
D8 43
D9 34
D10 51
D11 37
D12 34
Total parcels 472
Haven / doorstep
D1 29
D2 57
D3 29
D4 55
D5 53
D6 35
D7 37
D8 55
D9 37
D10 35
D11 40
D12 55
Total parcels 517
Shop closures
A notice on a locked shutter counts as a closure report only if the shop stamp is visible. Leave the collection crate on the van and inform the neighbouring outlet. A message through the letter slot is enough for outlets on the morning loop. For the other routes telephone the dispatch office.
To reconcile a short delivery, compare the seal number with the shop receipt. Give the dispatch clerk both records before the van returns to the garage. If the seal is unreadable, attach the whole pouch to the incident form. The service manager records the case under the shop account and sends a written update.
```

## spool-b · held_out · en · md

1461 code points · 2 chunks · SHA-256 b8958b6bb4af959f435e7aa8d182b697e8b637b8ad244850350e5b93304bab8f

```text
# Spool Dispatch, fees and labels
The fee for a failed second delivery is 13 crowns. A successful redirection costs 31 crowns. Pay at the collection point using the order number. Drivers cannot take cash.
The purple label SD-820 means collect in person. SD-802 is for shop returns. A shop return needs a packing list even when the item is still sealed. Delivery windows exclude public holidays. Ask the clerk to reprint damaged labels before accepting a parcel.

A delivery day starts at the sorting rail. Pin a paper strip to the first basket on each lane and tick the stops as parcels are loaded. Small fragile parcels travel in the upper tray. Fold the empty strips into the driver’s wallet at the last stop so the clerk can check them against the mileage sheet.

Parcel credits issued during the closure. The last column is the sum for the first twelve trading days.

Mill   newsagent   654

Orchard   cobbler   805

Vale   grocer   589

Hollow   bicycle shop   735

Heath   café   658

Slope   studio   547

Moss   bakery   352

Canal   library   812

Vine   locksmith   296

Briar   butcher   704

Cherrywood   stationer   482

Pier   warehouse   520

Ivory   main entrance   649

Arcade   loading dock   271

Meadow   courtyard   485

Mount   steps   831

River   mailroom   506

Bank   bus shelter   554

Eastgate   bridge   722

Hillside   wicket   459

Valley   driveway   656

Park   side gate   793

Ridge   common room   472

Haven   doorstep   517
```

## spool-c · held_out · en · pdf

162 code points · 1 chunks · SHA-256 944174d4457f1e870497a1d469055d739352085c40ab2409cbb8b2cdced4b87e

```text
Spool Dispatch / counter memo
A folded carton can be exchanged for wrapping paper at the garden stall.
Receipts from the market are accepted on trading days only.
```

## givre-a · held_out · fr · txt

5629 code points · 7 chunks · SHA-256 8041115f45bd6821335469766a48dbba1ae8a9d662165e618ac4d0587f3a967f

```text
Givre — guide des installations de loisirs sur glace
Le club Givre tient une permanence avant chaque séance publique. Les patineurs débutants se rassemblent autour du fanion orange. Pour le prêt de patins, prendre une fiche par paire et noter la pointure réellement remise. Les fiches sont classées par banc. Le tableau suivant donne les prêts par groupe sur douze dimanches consécutifs. La piste des enfants dispose de son propre registre.
Découverte et loisirs
Groupe / atelier, nombre de prêts par séance
Ruban / avancée libre
s.1 = 24  ;  s.2 = 34  ;  s.3 = 30  ;  s.4 = 21  ;  s.5 = 26  ;  s.6 = 37  ;  s.7 = 25  ;  s.8 = 21  ;  s.9 = 23  ;  s.10 = 47  ;  s.11 = 37  ;  s.12 = 38
Bulle / jeux
s.1 = 57  ;  s.2 = 62  ;  s.3 = 74  ;  s.4 = 63  ;  s.5 = 62  ;  s.6 = 75  ;  s.7 = 70  ;  s.8 = 50  ;  s.9 = 58  ;  s.10 = 65  ;  s.11 = 58  ;  s.12 = 60
Glisse / équilibre
s.1 = 43  ;  s.2 = 48  ;  s.3 = 44  ;  s.4 = 31  ;  s.5 = 32  ;  s.6 = 43  ;  s.7 = 40  ;  s.8 = 36  ;  s.9 = 49  ;  s.10 = 58  ;  s.11 = 33  ;  s.12 = 39
Flocon / découverte
s.1 = 32  ;  s.2 = 34  ;  s.3 = 28  ;  s.4 = 40  ;  s.5 = 32  ;  s.6 = 22  ;  s.7 = 33  ;  s.8 = 42  ;  s.9 = 29  ;  s.10 = 33  ;  s.11 = 43  ;  s.12 = 35
Soleil / initiation
s.1 = 69  ;  s.2 = 72  ;  s.3 = 53  ;  s.4 = 64  ;  s.5 = 69  ;  s.6 = 47  ;  s.7 = 71  ;  s.8 = 67  ;  s.9 = 56  ;  s.10 = 55  ;  s.11 = 74  ;  s.12 = 46
Lutin / marche
s.1 = 33  ;  s.2 = 47  ;  s.3 = 44  ;  s.4 = 56  ;  s.5 = 35  ;  s.6 = 55  ;  s.7 = 46  ;  s.8 = 53  ;  s.9 = 47  ;  s.10 = 40  ;  s.11 = 47  ;  s.12 = 48
Élan / rotation
s.1 = 55  ;  s.2 = 51  ;  s.3 = 56  ;  s.4 = 76  ;  s.5 = 59  ;  s.6 = 67  ;  s.7 = 54  ;  s.8 = 60  ;  s.9 = 67  ;  s.10 = 62  ;  s.11 = 73  ;  s.12 = 48
Toupie / slalom
s.1 = 52  ;  s.2 = 71  ;  s.3 = 68  ;  s.4 = 61  ;  s.5 = 46  ;  s.6 = 59  ;  s.7 = 61  ;  s.8 = 44  ;  s.9 = 50  ;  s.10 = 71  ;  s.11 = 54  ;  s.12 = 64
Lac / arrêt
s.1 = 19  ;  s.2 = 29  ;  s.3 = 22  ;  s.4 = 38  ;  s.5 = 40  ;  s.6 = 21  ;  s.7 = 32  ;  s.8 = 21  ;  s.9 = 26  ;  s.10 = 27  ;  s.11 = 41  ;  s.12 = 40
Mont / appui
s.1 = 37  ;  s.2 = 17  ;  s.3 = 26  ;  s.4 = 35  ;  s.5 = 13  ;  s.6 = 26  ;  s.7 = 23  ;  s.8 = 24  ;  s.9 = 38  ;  s.10 = 39  ;  s.11 = 15  ;  s.12 = 32
Alpage / flexion
s.1 = 34  ;  s.2 = 42  ;  s.3 = 57  ;  s.4 = 39  ;  s.5 = 37  ;  s.6 = 51  ;  s.7 = 37  ;  s.8 = 39  ;  s.9 = 55  ;  s.10 = 47  ;  s.11 = 29  ;  s.12 = 32
Vallon / virage
s.1 = 68  ;  s.2 = 79  ;  s.3 = 76  ;  s.4 = 68  ;  s.5 = 54  ;  s.6 = 68  ;  s.7 = 81  ;  s.8 = 74  ;  s.9 = 68  ;  s.10 = 75  ;  s.11 = 68  ;  s.12 = 71
Leçons collectives
Les moniteurs répartissent les élèves par aisance au freinage et non par âge. La ligne en pointillé marque le début du dernier exercice. Après deux tours en groupe, les élèves peuvent emprunter le couloir extérieur pour rejoindre leur banc. Un moniteur reste dans la zone centrale pour ranger les tapis.
Préparation sportive
Groupe / atelier, nombre de prêts par séance
Gel / départ
s.1 = 39  ;  s.2 = 46  ;  s.3 = 38  ;  s.4 = 23  ;  s.5 = 34  ;  s.6 = 40  ;  s.7 = 29  ;  s.8 = 29  ;  s.9 = 18  ;  s.10 = 21  ;  s.11 = 47  ;  s.12 = 27
Cime / saut
s.1 = 24  ;  s.2 = 42  ;  s.3 = 47  ;  s.4 = 27  ;  s.5 = 46  ;  s.6 = 43  ;  s.7 = 35  ;  s.8 = 28  ;  s.9 = 34  ;  s.10 = 42  ;  s.11 = 40  ;  s.12 = 49
Saison / pirouette
s.1 = 33  ;  s.2 = 35  ;  s.3 = 56  ;  s.4 = 37  ;  s.5 = 41  ;  s.6 = 35  ;  s.7 = 57  ;  s.8 = 33  ;  s.9 = 32  ;  s.10 = 60  ;  s.11 = 38  ;  s.12 = 35
Neige / freinage
s.1 = 51  ;  s.2 = 55  ;  s.3 = 77  ;  s.4 = 53  ;  s.5 = 63  ;  s.6 = 63  ;  s.7 = 50  ;  s.8 = 58  ;  s.9 = 57  ;  s.10 = 52  ;  s.11 = 76  ;  s.12 = 56
Brume / posture
s.1 = 51  ;  s.2 = 71  ;  s.3 = 65  ;  s.4 = 67  ;  s.5 = 63  ;  s.6 = 70  ;  s.7 = 52  ;  s.8 = 74  ;  s.9 = 60  ;  s.10 = 62  ;  s.11 = 62  ;  s.12 = 51
Matin / enchaînement
s.1 = 56  ;  s.2 = 49  ;  s.3 = 61  ;  s.4 = 60  ;  s.5 = 53  ;  s.6 = 58  ;  s.7 = 46  ;  s.8 = 45  ;  s.9 = 61  ;  s.10 = 56  ;  s.11 = 42  ;  s.12 = 55
Au retour, retirer les lacets mouillés et les suspendre dans la salle de séchage. Une semelle qui se décolle doit être signalée au cordonnier du club. Une attache bleue signale une paire mise de côté pour réparation. Ne pas réunir les patins sur le présentoir avant le contrôle de la doublure.
Reflet / figures
s.1 = 38  ;  s.2 = 19  ;  s.3 = 20  ;  s.4 = 28  ;  s.5 = 29  ;  s.6 = 36  ;  s.7 = 15  ;  s.8 = 38  ;  s.9 = 26  ;  s.10 = 22  ;  s.11 = 22  ;  s.12 = 23
Torrent / course
s.1 = 24  ;  s.2 = 21  ;  s.3 = 44  ;  s.4 = 48  ;  s.5 = 43  ;  s.6 = 18  ;  s.7 = 27  ;  s.8 = 33  ;  s.9 = 33  ;  s.10 = 29  ;  s.11 = 20  ;  s.12 = 38
Piste / relais
s.1 = 53  ;  s.2 = 38  ;  s.3 = 58  ;  s.4 = 43  ;  s.5 = 43  ;  s.6 = 51  ;  s.7 = 58  ;  s.8 = 51  ;  s.9 = 51  ;  s.10 = 67  ;  s.11 = 65  ;  s.12 = 48
Vitesse / sprint
s.1 = 40  ;  s.2 = 47  ;  s.3 = 49  ;  s.4 = 46  ;  s.5 = 46  ;  s.6 = 33  ;  s.7 = 45  ;  s.8 = 37  ;  s.9 = 44  ;  s.10 = 38  ;  s.11 = 37  ;  s.12 = 41
Danse / duo
s.1 = 51  ;  s.2 = 32  ;  s.3 = 30  ;  s.4 = 36  ;  s.5 = 30  ;  s.6 = 38  ;  s.7 = 24  ;  s.8 = 36  ;  s.9 = 46  ;  s.10 = 25  ;  s.11 = 23  ;  s.12 = 21
Sillage / entraînement
s.1 = 49  ;  s.2 = 28  ;  s.3 = 35  ;  s.4 = 37  ;  s.5 = 27  ;  s.6 = 54  ;  s.7 = 37  ;  s.8 = 42  ;  s.9 = 41  ;  s.10 = 36  ;  s.11 = 30  ;  s.12 = 56
La dernière séance est réservée au ballet sur glace. Pendant cette séance, les familles peuvent regarder depuis la tribune vitrée. Les sièges du premier rang restent libres pour les juges. La musique est transmise à la régie sur une clé numérotée avant la répétition. Les enfants attendent sous le panneau des résultats.
```

## givre-b · held_out · fr · docx

1413 code points · 2 chunks · SHA-256 107907d3ccdeb89f9db7aebaf0c502988fca5950652e3e99a61db88483726c7b

```text
Total des prêts du dimanche pour les groupes de la grande piste. La restitution des paires ne réduit pas ce total.
Ruban   avancée libre   363
Bulle   jeux   754
Glisse   équilibre   496
Flocon   découverte   403
Soleil   initiation   743
Lutin   marche   551
Élan   rotation   728
Toupie   slalom   701
Lac   arrêt   356
Mont   appui   325
Alpage   flexion   499
Vallon   virage   850
Gel   départ   391
Cime   saut   457
Saison   pirouette   492
Neige   freinage   711
Brume   posture   748
Matin   enchaînement   642
Reflet   figures   316
Torrent   course   378
Piste   relais   626
Vitesse   sprint   503
Danse   duo   392
Sillage   entraînement   472
Givre / abonnement saisonnier
La carte familiale donne droit à six entrées par mois. La carte découverte donne quatre entrées sur toute la saison. Les séances privées sont exclues du forfait.
Le code GI-220 permet de réserver le casier haut. Le casier bas porte la référence GI-202. Prévoir un cadenas personnel pour les deux modèles. Les abonnés peuvent modifier leur choix au bureau central, sur présentation de la carte en cours de validité.
Entretien du local
Les protections de lames sont classées par longueur dans des paniers ajourés. Les paniers doivent rester sur les étagères basses. Une fois par semaine, le club réserve un créneau pour le lavage des bancs. Le matériel prêté aux équipes de passage revient directement au comptoir des locations.
```

## givre-c · held_out · fr · pdf

198 code points · 1 chunks · SHA-256 0cdff525f535bed291183931021c3c92bc34784f6298c52f8a7e0da934593e5a

```text
Givre — avis aux équipes
Les accessoires du ballet sont remis au vestiaire rond.
La régie conserve la liste des morceaux et les horaires de répétition. Les
fauteuils pliants restent dans le couloir.
```
