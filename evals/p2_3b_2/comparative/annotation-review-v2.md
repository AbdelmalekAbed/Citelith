# EVIDOC P2.3b.2 annotation review v2

Engineering is approved for local development. Final authorization for retrieval on the fresh held-out families is pending.
No fresh held-out retrieval has been executed or rankings inspected. No revised development metrics were run.

## Change log

Source review changed 25 question wordings, removed one unsupported alternative, and expanded two gold intervals to include an explicit antecedent. Every question keeps its original identity, split, category and answerability. The 24 original files, first-run results and first-run annotations retain their original bytes.

The 11 requested corrections concern the active permit and keeper contact, visitors, the north calibration function and fogging condition, Rivage’s absolute threshold and valve-opening rule, bicycles, the Basalte detector and monte-charge, and the Indigo pressure qualifier. The source review also resolved adjacent scope issues where wording implied an unsupported condition. Each changed case below gives its earlier wording or exact evidence and its basis.

## Corpus manifest and split

| Family | Split | Language | Original IDs | Questions |
| --- | --- | --- | --- | --- |
| aviary | development | en | aviary-1, aviary-2, aviary-3 | aviary-q1 to aviary-q6 |
| serre | development | fr | serre-1, serre-2, serre-3 | serre-q1 to serre-q6 |
| observatory | development | en | observatory-1, observatory-2, observatory-3 | observatory-q1 to observatory-q6 |
| moulin | development | fr | moulin-1, moulin-2, moulin-3 | moulin-q1 to moulin-q6 |
| ferry | held_out | en | ferry-1, ferry-2, ferry-3 | ferry-q1 to ferry-q6 |
| cave | held_out | fr | cave-1, cave-2, cave-3 | cave-q1 to cave-q6 |
| ceramics | held_out | en | ceramics-1, ceramics-2, ceramics-3 | ceramics-q1 to ceramics-q6 |
| cartotheque | held_out | fr | cartotheque-1, cartotheque-2, cartotheque-3 | cartotheque-q1 to cartotheque-q6 |

- Full development workspace (12 originals) · aviary-1, aviary-2, aviary-3, serre-1, serre-2, serre-3, observatory-1, observatory-2, observatory-3, moulin-1, moulin-2, moulin-3.
- Full held-out workspace (12 originals) · ferry-1, ferry-2, ferry-3, cave-1, cave-2, cave-3, ceramics-1, ceramics-2, ceramics-3, cartotheque-1, cartotheque-2, cartotheque-3.
- Each split has 24 questions, including eight unsupported cases. Every unsupported rationale was reviewed against all 12 accessible originals in its split. Family sources remain grouped. Text from the other split is outside that retrieval workspace.
- Every canonical offset is a zero-based, half-open Unicode code-point interval. For TXT and Markdown, the separate line byte spans are zero-based and include the original line delimiter when present. PDF locations are physical pages. DOCX locations are one-based paragraph and block positions. Document titles are source text, and dates and conditions below are only those supported by the source.

## Complete original documents

Each code block displays the complete extracted canonical text, with its first line as the document title. The final LF flag distinguishes a real trailing newline from the newline required to close the Markdown fence.

### aviary-1 — Aviary winter transport circular

- Original filename `aviary-1.pdf` · PDF · development · en.
- Applicability · Winter circular. AV-071 is described as active. Carrier cutoff after 18:00. No issue date given.
- Original SHA-256 `76ffec20e8e8980fd2221426d1acfcddac0c2167caac5aea55fc69d167f2b178`.
- Canonical UTF-8 SHA-256 `be10173cc52a9ba3a9a70f0b23d93ea499852b7260937e4fb91664c1f5ee262b` · 231 code points · final LF absent.
- Source locations · physical page 1 `[0, 231)`.

```text
Aviary winter transport circular
Tag AV-071 is the active transport permit for the east aviary.
For an injured bird, call the duty keeper before moving the carrier.
Carriers must not be moved through the glass corridor after 18:00.
```

### aviary-2 — Aviary spring circular, superseded

- Original filename `aviary-2.txt` · TXT · development · en.
- Applicability · Superseded spring circular. Withdrawn on October 2, year unspecified. 18:30 applies to the former loading door.
- Original SHA-256 `b00d7ddf29d29b6d6c89bcf0c747ceb07387d744824c763d3a3fc34ae76a6dbb`.
- Canonical UTF-8 SHA-256 `b00d7ddf29d29b6d6c89bcf0c747ceb07387d744824c763d3a3fc34ae76a6dbb` · 172 code points · final LF present.
- Source locations · line 1 `[0, 35)` / bytes `[0, 35)` · line 2 `[35, 89)` / bytes `[35, 89)` · line 3 `[89, 130)` / bytes `[89, 130)` · line 4 `[130, 172)` / bytes `[130, 172)` · line 5 `[172, 172)` / bytes `[172, 172)`.

```text
Aviary spring circular, superseded
Tag AV-017 was the spring permit for the east aviary.
The spring loading door closed at 18:30.
This circular was withdrawn on October 2.
```

### aviary-3 — Duty keeper incident record

- Original filename `aviary-3.md` · MD · development · en.
- Applicability · Approved carrier movements and evening delivery vans. 20:00 applies to vans. No issue date given.
- Original SHA-256 `d1140a8f259c2705f51207a6ea0d277cd393e396ba12517b05b6a480655be95f`.
- Canonical UTF-8 SHA-256 `d1140a8f259c2705f51207a6ea0d277cd393e396ba12517b05b6a480655be95f` · 164 code points · final LF present.
- Source locations · line 1 `[0, 28)` / bytes `[0, 28)` · line 2 `[28, 106)` / bytes `[28, 106)` · line 3 `[106, 164)` / bytes `[106, 164)` · line 4 `[164, 164)` / bytes `[164, 164)`.

```text
Duty keeper incident record
The duty keeper records each approved carrier movement in the Cedar register.
Evening delivery vans use the glass corridor until 20:00.
```

### serre-1 — Consigne pour la serre Iris

- Original filename `serre-1.docx` · DOCX · development · fr.
- Applicability · Serre Iris. Dix heures en cas de gel. Interdiction d’accès des visiteurs pendant le dégivrage.
- Original SHA-256 `17f3dd9335cf85b80f4b5e5f21d2bb8511b68bb86b4db71c99f977ca6607cfc3`.
- Canonical UTF-8 SHA-256 `df84c8b738e2987bee3077f4baf6bdc3bc2656cb1b42c04cfb2bd4986da62b11` · 199 code points · final LF absent.
- Source locations · paragraph 1 (block 1) `[0, 28)` · paragraph 2 (block 2) `[28, 82)` · paragraph 3 (block 3) `[82, 141)` · paragraph 4 (block 4) `[141, 199)`.

```text
Consigne pour la serre Iris
Le coffret IR-52 commande le rideau de la serre Iris.
En cas de gel, laisser le rideau fermé jusqu'à dix heures.
L'accès aux visiteurs reste interdit pendant le dégivrage.
```

### serre-2 — Registre de la serre Orchidée

- Original filename `serre-2.pdf` · PDF · development · fr.
- Applicability · Serre Orchidée. Neuf heures en cas de gel. Visites scolaires le mercredi.
- Original SHA-256 `7b665a8de969f4397d350045f456cd21775546a0cedbb434e258198a0ee6d29d`.
- Canonical UTF-8 SHA-256 `752c92a5a5393d3ca59a3c4c95b44d8c212ca477182f882b4609ad4231df300e` · 184 code points · final LF absent.
- Source locations · physical page 1 `[0, 184)`.

```text
Registre de la serre Orchidée
Le coffret IR-25 commande le rideau de la serre Orchidée.
En cas de gel, ouvrir Orchidée à neuf heures.
Orchidée reçoit les visites scolaires le mercredi.
```

### serre-3 — Consigne de relève du jardin

- Original filename `serre-3.txt` · TXT · development · fr.
- Applicability · Transmission après le dégivrage d’Iris. Aucune date indiquée.
- Original SHA-256 `e9cd9c544c59d61a6fe16d17f6aca2f476b31ea65a2ee82d22091b63b0e375f0`.
- Canonical UTF-8 SHA-256 `e9cd9c544c59d61a6fe16d17f6aca2f476b31ea65a2ee82d22091b63b0e375f0` · 150 code points · final LF present.
- Source locations · line 1 `[0, 29)` / bytes `[0, 30)` · line 2 `[29, 96)` / bytes `[30, 100)` · line 3 `[96, 150)` / bytes `[100, 155)` · line 4 `[150, 150)` / bytes `[155, 155)`.

```text
Consigne de relève du jardin
Après le dégivrage d'Iris, prévenir le gardien par le canal Silex.
Le gardien ne transmet aucune consigne pour Orchidée.
```

### observatory-1 — North telescope calibration

- Original filename `observatory-1.md` · MD · development · en.
- Applicability · Current north telescope calibration. Fogging and mirror care apply to the north instrument.
- Original SHA-256 `4f4127c1419b7d300f824233f29a22a6422071e3529a35562e488e92af134497`.
- Canonical UTF-8 SHA-256 `4f4127c1419b7d300f824233f29a22a6422071e3529a35562e488e92af134497` · 206 code points · final LF present.
- Source locations · line 1 `[0, 28)` / bytes `[0, 28)` · line 2 `[28, 95)` / bytes `[28, 95)` · line 3 `[95, 158)` / bytes `[95, 158)` · line 4 `[158, 206)` / bytes `[158, 206)` · line 5 `[206, 206)` / bytes `[206, 206)`.

```text
North telescope calibration
The current calibration fixture is LQ-204 for the north telescope.
When the mirror fogs, wait for the amber indicator to go dark.
Never wipe the mirror with the inventory cloth.
```

### observatory-2 — South telescope cleaning

- Original filename `observatory-2.txt` · TXT · development · en.
- Applicability · South telescope and its transport cover. No issue date given.
- Original SHA-256 `964f07b17c7aae4a7f34d34028c4ae4656351200ac584156f7a199b83d8f9f10`.
- Canonical UTF-8 SHA-256 `964f07b17c7aae4a7f34d34028c4ae4656351200ac584156f7a199b83d8f9f10` · 203 code points · final LF present.
- Source locations · line 1 `[0, 25)` / bytes `[0, 25)` · line 2 `[25, 72)` / bytes `[25, 72)` · line 3 `[72, 140)` / bytes `[72, 140)` · line 4 `[140, 203)` / bytes `[140, 203)` · line 5 `[203, 203)` / bytes `[203, 203)`.

```text
South telescope cleaning
The south telescope is calibrated with LQ-240.
The operator may wipe the transport cover with the inventory cloth.
The south status indicator is amber when the cover is removed.
```

### observatory-3 — Optics operations log

- Original filename `observatory-3.docx` · DOCX · development · en.
- Applicability · North telescope restart recording after fog clears. No issue date given.
- Original SHA-256 `af15c7a26577855b20ce00d1f243461c268d62d6ce84edbb6f3625e1bf7f11cb`.
- Canonical UTF-8 SHA-256 `b4fa50f1f31b463744baf5210ae8e656ca57cb775721e2cf40038b86a2c27ca8` · 214 code points · final LF absent.
- Source locations · paragraph 1 (block 1) `[0, 22)` · paragraph 2 (block 2) `[22, 110)` · paragraph 3 (block 3) `[110, 168)` · paragraph 4 (block 4) `[168, 214)`.

```text
Optics operations log
After north telescope fog clears, the operator records the restart in the Flint ledger.
An amber lamp does not authorize anyone to wipe an optic.
LQ-204 is the active north instrument fixture.
```

### moulin-1 — Inspection du moulin Rivage

- Original filename `moulin-1.txt` · TXT · development · fr.
- Applicability · Rivage, conduite basse. Inspection sous 17 bars. Aucune date indiquée.
- Original SHA-256 `d8ec2f3dd7a605c671c09def294fafcfa243e8bceffe3df329a13a3e0010c0ea`.
- Canonical UTF-8 SHA-256 `d8ec2f3dd7a605c671c09def294fafcfa243e8bceffe3df329a13a3e0010c0ea` · 196 code points · final LF present.
- Source locations · line 1 `[0, 28)` / bytes `[0, 28)` · line 2 `[28, 87)` / bytes `[28, 88)` · line 3 `[87, 146)` / bytes `[88, 147)` · line 4 `[146, 196)` / bytes `[147, 197)` · line 5 `[196, 196)` / bytes `[197, 197)`.

```text
Inspection du moulin Rivage
Le capteur MR-801 relève la pression de la conduite basse.
Inspecter la conduite si la pression descend sous 17 bars.
Ne jamais ouvrir la vanne pendant une inspection.
```

### moulin-2 — Inspection du moulin Plaine

- Original filename `moulin-2.docx` · DOCX · development · fr.
- Applicability · Plaine, conduite haute. Seuil de 71 bars. Vidange après le contrôle.
- Original SHA-256 `30447d8098fe0e6acd30726532128e2f18ca7857b1b3a1ac0777a5605c5fe65b`.
- Canonical UTF-8 SHA-256 `18688ee9c0d79a7d278e95c551c43b9a7c584190996b5ac5158f1acf1ced28e1` · 196 code points · final LF absent.
- Source locations · paragraph 1 (block 1) `[0, 28)` · paragraph 2 (block 2) `[28, 87)` · paragraph 3 (block 3) `[87, 133)` · paragraph 4 (block 4) `[133, 196)`.

```text
Inspection du moulin Plaine
Le capteur MR-810 relève la pression de la conduite haute.
Le seuil de la conduite haute est de 71 bars.
La vanne de vidange peut être ouverte après la fin du contrôle.
```

### moulin-3 — Transmission de l'équipe Rivage

- Original filename `moulin-3.pdf` · PDF · development · fr.
- Applicability · Transmission pour la conduite basse de Rivage. Registre distinct de Plaine.
- Original SHA-256 `80e0cacffffb4864a06fb0f7fca7ebc7fa373d8f2e1d08c30400c2e2cacf4d2c`.
- Canonical UTF-8 SHA-256 `6a24e55ffc59066079c6935a0101ca6c9b770d4eba5b2e8f336eeb9d0daab320` · 158 code points · final LF absent.
- Source locations · physical page 1 `[0, 158)`.

```text
Transmission de l'équipe Rivage
Le contrôle de la conduite basse est consigné dans le registre Aster.
Le registre de Plaine reste distinct de celui de Rivage.
```

### ferry-1 — Juniper ferry loading

- Original filename `ferry-1.pdf` · PDF · held_out · en.
- Applicability · Juniper night sailing, JT-48. Loading and pallet-lane rules.
- Original SHA-256 `8366e61e53c052a55c78ff40782b7442202f01ae21f140ae62c6574422b41bf6`.
- Canonical UTF-8 SHA-256 `3ee3fc99626b3de2306b84eb83c49e396ab480c253232dcc16a26718f5decb07` · 197 code points · final LF absent.
- Source locations · physical page 1 `[0, 197)`.

```text
Juniper ferry loading
Pallet gate JT-48 is assigned to the Juniper night sailing.
When the ramp is slippery, stop loading until the deck lead releases it.
Bicycles must not wait in the pallet lane.
```

### ferry-2 — Juniper daytime dispatch

- Original filename `ferry-2.txt` · TXT · held_out · en.
- Applicability · Juniper morning sailing, JT-84. Marked vehicle lane and shore-gate rules.
- Original SHA-256 `342555c74efb33ed861f828b04d84b8b680ff60dab2d796e126414fd5d589c65`.
- Canonical UTF-8 SHA-256 `342555c74efb33ed861f828b04d84b8b680ff60dab2d796e126414fd5d589c65` · 197 code points · final LF present.
- Source locations · line 1 `[0, 25)` / bytes `[0, 25)` · line 2 `[25, 87)` / bytes `[25, 87)` · line 3 `[87, 133)` / bytes `[87, 133)` · line 4 `[133, 197)` / bytes `[133, 197)` · line 5 `[197, 197)` / bytes `[197, 197)`.

```text
Juniper daytime dispatch
Pallet gate JT-84 is assigned to the Juniper morning sailing.
Bicycles may wait in the marked vehicle lane.
The morning shift uses the driver's release for the shore gate.
```

### ferry-3 — Juniper night handover

- Original filename `ferry-3.docx` · DOCX · held_out · en.
- Applicability · Night handover. Ramp releases and quay-map reference.
- Original SHA-256 `85208fa71ee6ab4081f7aef5fea94b1c53cc6b629b30fb8b5e21dda4e9ec5adc`.
- Canonical UTF-8 SHA-256 `7ce60e07ba0863449e76eb337d39a643fadbe1d6222bec798ad4daeaf3ce3115` · 132 code points · final LF absent.
- Source locations · paragraph 1 (block 1) `[0, 23)` · paragraph 2 (block 2) `[23, 81)` · paragraph 3 (block 3) `[81, 132)`.

```text
Juniper night handover
The deck lead records each ramp release in the Reed book.
JT-48 is marked on the quay map for the night boat.
```

### cave-1 — Consigne de la cave Basalte

- Original filename `cave-1.md` · MD · held_out · fr.
- Applicability · Basalte, réserve CB-104. Déclenchement par le détecteur et interdiction pendant l’alarme.
- Original SHA-256 `9bea6d08a32d035df9a4a62be9e7b162944b03b418ac77fd7a1ef3b9f35f1d78`.
- Canonical UTF-8 SHA-256 `9bea6d08a32d035df9a4a62be9e7b162944b03b418ac77fd7a1ef3b9f35f1d78` · 209 code points · final LF present.
- Source locations · line 1 `[0, 28)` / bytes `[0, 28)` · line 2 `[28, 96)` / bytes `[28, 98)` · line 3 `[96, 158)` / bytes `[98, 162)` · line 4 `[158, 209)` / bytes `[162, 213)` · line 5 `[209, 209)` / bytes `[213, 213)`.

```text
Consigne de la cave Basalte
Le code CB-104 identifie la zone de réserve, près de la porte nord.
Si le détecteur sonne, quitter la réserve par l'escalier Est.
Ne pas emprunter le monte-charge pendant l'alarme.
```

### cave-2 — Consigne de la cave Calcaire

- Original filename `cave-2.docx` · DOCX · held_out · fr.
- Applicability · Calcaire, réception CB-140. Monte-charge accessible hors alarme.
- Original SHA-256 `891ffffbc0f6ace70384563fb207ce81886b6597fdfd935560a9fe59f137049a`.
- Canonical UTF-8 SHA-256 `3f165280bedd1d0c1b9065c9c7310c12b3fbfe1fc1784bffbdfaf02f620199f1` · 193 code points · final LF absent.
- Source locations · paragraph 1 (block 1) `[0, 29)` · paragraph 2 (block 2) `[29, 99)` · paragraph 3 (block 3) `[99, 150)` · paragraph 4 (block 4) `[150, 193)`.

```text
Consigne de la cave Calcaire
Le code CB-140 identifie la zone de réception, près de la porte nord.
L'escalier Ouest dessert la réception de Calcaire.
Le monte-charge est accessible hors alarme.
```

### cave-3 — Point de contrôle Basalte

- Original filename `cave-3.txt` · TXT · held_out · fr.
- Applicability · Rassemblement après évacuation de la réserve de Basalte. Le contrôle des livraisons concerne Calcaire.
- Original SHA-256 `1dbd944f00544ad39bc8ca9eaddb8110654edccea889b1bd771f8d32fb1baed3`.
- Canonical UTF-8 SHA-256 `1dbd944f00544ad39bc8ca9eaddb8110654edccea889b1bd771f8d32fb1baed3` · 162 code points · final LF present.
- Source locations · line 1 `[0, 26)` / bytes `[0, 27)` · line 2 `[26, 104)` / bytes `[27, 108)` · line 3 `[104, 162)` / bytes `[108, 169)` · line 4 `[162, 162)` / bytes `[169, 169)`.

```text
Point de contrôle Basalte
Après avoir quitté la réserve, rejoindre le point de rassemblement Monolithe.
Le point de contrôle des livraisons est situé à Calcaire.
```

### ceramics-1 — Indigo kiln firing notes

- Original filename `ceramics-1.docx` · DOCX · held_out · en.
- Applicability · Current Indigo sequence KI-603. Pressure response and restart rule.
- Original SHA-256 `4a880aa4f265f208014c124d641fb85c6bfe27e2257bf00bca85ea73e7978a38`.
- Canonical UTF-8 SHA-256 `16cbbf0bebab7e0aa4888c89fd2d8de106264db9656a6d627d1180382e9daeca` · 199 code points · final LF absent.
- Source locations · paragraph 1 (block 1) `[0, 25)` · paragraph 2 (block 2) `[25, 83)` · paragraph 3 (block 3) `[83, 159)` · paragraph 4 (block 4) `[159, 199)`.

```text
Indigo kiln firing notes
Cycle KI-603 is the current sequence for the Indigo kiln.
If the pressure needle oscillates, suspend fuel until the pressure settles.
Do not restart with the rear hatch open.
```

### ceramics-2 — Cobalt kiln firing notes

- Original filename `ceramics-2.md` · MD · held_out · en.
- Applicability · Current Cobalt sequence KI-630. Open-hatch rule applies to preparation before firing.
- Original SHA-256 `ce39a35022aef0e179933ad11af88731f72309e49d71f67b701c409ad62e79dc`.
- Canonical UTF-8 SHA-256 `ce39a35022aef0e179933ad11af88731f72309e49d71f67b701c409ad62e79dc` · 196 code points · final LF present.
- Source locations · line 1 `[0, 25)` / bytes `[0, 25)` · line 2 `[25, 83)` / bytes `[25, 83)` · line 3 `[83, 131)` / bytes `[83, 131)` · line 4 `[131, 196)` / bytes `[131, 196)` · line 5 `[196, 196)` / bytes `[196, 196)`.

```text
Cobalt kiln firing notes
Cycle KI-630 is the current sequence for the Cobalt kiln.
The Cobalt exhaust hatch has a separate sensor.
Preparation may continue with the rear hatch open before firing.
```

### ceramics-3 — Indigo firing shift log

- Original filename `ceramics-3.pdf` · PDF · held_out · en.
- Applicability · Indigo shift log. Fuel cutoff and suspension record. No issue date given.
- Original SHA-256 `5067a70e7af86ea777cf686d1846b1826cb9b37a9e84d5cbdf328af9bb38f750`.
- Canonical UTF-8 SHA-256 `d88cace7f923e60e66e8e5e34f3ed64e6dd74aa3b4a0a4661281403ba9b7a018` · 129 code points · final LF absent.
- Source locations · physical page 1 `[0, 129)`.

```text
Indigo firing shift log
Fuel suspension on Indigo is recorded in the Ash folio.
The fuel cutoff is located at the Indigo station.
```

### cartotheque-1 — Inventaire de la cartothèque Lichen

- Original filename `cartotheque-1.txt` · TXT · held_out · fr.
- Applicability · Lichen, lot CT-092. Carton humide et presse. Aucune date indiquée.
- Original SHA-256 `9c0be95f12287974256e8d6511dc0dcf679c7ede7a63b56ce7d8fce23f0a56c2`.
- Canonical UTF-8 SHA-256 `9c0be95f12287974256e8d6511dc0dcf679c7ede7a63b56ce7d8fce23f0a56c2` · 221 code points · final LF present.
- Source locations · line 1 `[0, 36)` / bytes `[0, 37)` · line 2 `[36, 96)` / bytes `[37, 97)` · line 3 `[96, 163)` / bytes `[97, 166)` · line 4 `[163, 221)` / bytes `[166, 224)` · line 5 `[221, 221)` / bytes `[224, 224)`.

```text
Inventaire de la cartothèque Lichen
Le lot CT-092 contient les plans de la galerie des Sources.
Déplacer un carton humide vers la table de séchage sans l'empiler.
Ne jamais utiliser la presse sur un carton encore humide.
```

### cartotheque-2 — Inventaire de la cartothèque Sable

- Original filename `cartotheque-2.pdf` · PDF · held_out · fr.
- Applicability · Sable, lot CT-029. Dossiers secs et autre table de séchage.
- Original SHA-256 `3970456b174146831339f7266d8bcbf68325b63d67b2545df3c7c0fffb8099d5`.
- Canonical UTF-8 SHA-256 `cb015790437e218929ef23c4d09fd6c628b6b550b1c861d65d91498d6f9cb3f0` · 195 code points · final LF absent.
- Source locations · physical page 1 `[0, 195)`.

```text
Inventaire de la cartothèque Sable
Le lot CT-029 contient les plans de la galerie du Vent.
La presse est réservée aux dossiers déjà secs.
La table de séchage de Sable est disponible aux Archives.
```

### cartotheque-3 — Relève de la cartothèque Lichen

- Original filename `cartotheque-3.md` · MD · held_out · fr.
- Applicability · Relève de Lichen. Transfert vers la table et fiche Craie.
- Original SHA-256 `d865d68436f4b8024582f1c745ec30e728bc657c371f7ef0162be964fc550e41`.
- Canonical UTF-8 SHA-256 `d865d68436f4b8024582f1c745ec30e728bc657c371f7ef0162be964fc550e41` · 163 code points · final LF present.
- Source locations · line 1 `[0, 32)` / bytes `[0, 34)` · line 2 `[32, 103)` / bytes `[34, 108)` · line 3 `[103, 163)` / bytes `[108, 168)` · line 4 `[163, 163)` / bytes `[168, 168)`.

```text
Relève de la cartothèque Lichen
Tout déplacement vers la table de séchage est noté sur la fiche Craie.
Les plans de la galerie des Sources portent le code CT-092.
```

## All 48 revised questions and evidence

For answerable questions, every distinct numbered group is required. Multiple intervals in the same group are alternatives. The original interval is recorded alongside each revised or removed interval. The locators refer to the complete canonical text above.

### aviary · development

#### aviary-q1 · exact

Which permit is currently active for transport at the east aviary?

- Previous wording · “Which permit replaced AV-017 for the east aviary?”
- Correction basis · The winter circular identifies the active permit. The earlier circular separately records AV-017 and its withdrawal on October 2. There is no stated replacement event.
- Gold · `aviary-1` · group 1 · `[33, 95)` · physical page 1.
  > Tag AV-071 is the active transport permit for the east aviary.

#### aviary-q2 · paraphrase

Who needs to be reached before relocating a wounded bird?

- Review · Reaching the duty keeper is an appropriate paraphrase of calling the keeper before moving the injured bird in its carrier.
- Gold · `aviary-1` · group 1 · `[96, 164)` · physical page 1.
  > For an injured bird, call the duty keeper before moving the carrier.

#### aviary-q3 · negation

During east aviary transport, may a bird carrier be moved through the glazed hallway at 18:15?

- Previous wording · “Can carriers use the glazed hallway at 18:15?”
- Correction basis · The rule covers carrier movement after 18:00. Delivery vans use the corridor under a separate rule.
- Gold · `aviary-1` · group 1 · `[165, 231)` · physical page 1.
  > Carriers must not be moved through the glass corridor after 18:00.

#### aviary-q4 · multi

Before moving an injured bird’s carrier, who must be contacted, and in which register are approved carrier movements recorded?

- Previous wording · “Before moving a hurt bird, who signs off and where does that person log the move?”
- Correction basis · The winter circular requires contacting the duty keeper. The incident record names the Cedar register for approved movements. The two sources leave approval authority unspecified.
- Gold · `aviary-1` · group 1 · `[96, 164)` · physical page 1.
  > For an injured bird, call the duty keeper before moving the carrier.
- Gold · `aviary-3` · group 2 · `[28, 105)` · line 2.
  > The duty keeper records each approved carrier movement in the Cedar register.

#### aviary-q5 · unsupported

Which treatment dose is printed on AV-071?

- Unsupported rationale · The east permit number identifies authorized transport. The injury instruction concerns moving the carrier. No dose, drug, or permit printout appears in any development original.
- Gold · no evidence interval.

#### aviary-q6 · unsupported

At what minute is the east aviary heating system switched off?

- Unsupported rationale · The east aviary’s 18:00 carrier cutoff, withdrawn 18:30 spring door time and 20:00 van access do not time a heater. The other development families also give no east aviary heating schedule.
- Gold · no evidence interval.

### serre · development

#### serre-q1 · exact

Quelle installation est commandée par le coffret IR-52 ?

- Previous wording · “Quelle installation contrôle IR-52 ?”
- Correction basis · La phrase interrogative antérieure laissait ambigu le sens de la commande. Le coffret commande le rideau d’Iris.
- Gold · `serre-1` · group 1 · `[28, 81)` · paragraph 2 (block 2).
  > Le coffret IR-52 commande le rideau de la serre Iris.

#### serre-q2 · paraphrase

En cas de gel à Iris, jusqu’à quelle heure le store doit-il rester fermé ?

- Previous wording · “Quand peut-on rouvrir le store d'Iris s'il fait assez froid pour geler ?”
- Correction basis · La consigne fixe la fin de la fermeture obligatoire à dix heures. Une permission absolue de rouvrir à dix heures ou une obligation de le faire n’y figure pas.
- Gold · `serre-1` · group 1 · `[82, 140)` · paragraph 3 (block 3).
  > En cas de gel, laisser le rideau fermé jusqu'à dix heures.

#### serre-q3 · negation

Des groupes de visiteurs peuvent-ils entrer à Iris pendant le dégivrage ?

- Previous wording · “Les groupes peuvent-ils entrer à Iris pendant le dégivrage ?”
- Correction basis · L’interdiction vise les visiteurs. Les visites scolaires d’Orchidée relèvent d’un autre site.
- Gold · `serre-1` · group 1 · `[141, 199)` · paragraph 4 (block 4).
  > L'accès aux visiteurs reste interdit pendant le dégivrage.

#### serre-q4 · multi

En cas de gel, jusqu’à quelle heure le rideau d’Iris doit-il rester fermé, et comment avertir le gardien après le dégivrage ?

- Previous wording · “Quand le rideau d'Iris peut-il ouvrir après un gel et comment avertir le gardien après dégivrage ?”
- Correction basis · Deux consignes distinctes donnent l’heure de fin de fermeture en cas de gel et le canal de transmission après dégivrage. Le texte ne prescrit pas d’ouvrir immédiatement.
- Gold · `serre-1` · group 1 · `[82, 140)` · paragraph 3 (block 3).
  > En cas de gel, laisser le rideau fermé jusqu'à dix heures.
- Gold · `serre-3` · group 2 · `[29, 95)` · line 2.
  > Après le dégivrage d'Iris, prévenir le gardien par le canal Silex.

#### serre-q5 · unsupported

Quel est le prix du coffret IR-52 ?

- Unsupported rationale · Le registre Orchidée donne le numéro voisin IR-25, sans prix. Aucun des douze originaux de développement ne donne de prix ni de commande d’achat pour IR-52.
- Gold · no evidence interval.

#### serre-q6 · unsupported

Quelle est la température de consigne du chauffage d'Iris ?

- Unsupported rationale · Les heures d’Iris et d’Orchidée concernent le rideau, pas la température du chauffage. Aucun document de développement ne précise de température de consigne pour Iris.
- Gold · no evidence interval.

### observatory · development

#### observatory-q1 · exact

What is LQ-204 used for?

- Correction basis · The operations log identifies LQ-204 as the active north instrument fixture. The north calibration document alone identifies its calibration function. The alternative is removed.
- Previous gold · `observatory-3` · group 1 · `[168, 214)` · paragraph 4 · “LQ-204 is the active north instrument fixture.”
- Gold · `observatory-1` · group 1 · `[28, 94)` · line 2.
  > The current calibration fixture is LQ-204 for the north telescope.

#### observatory-q2 · paraphrase

When condensation fogs the north telescope’s mirror, what change in the indicator must the operator wait for?

- Previous wording · “What signal allows resuming after condensation on the northern instrument?”
- Correction basis · The north instructions give a required wait condition during fogging. They do not establish that the lamp change alone authorizes restarting or that the mirror has already cleared.
- Gold · `observatory-1` · group 1 · `[95, 157)` · line 3.
  > When the mirror fogs, wait for the amber indicator to go dark.

#### observatory-q3 · negation

May someone use the stock rag to clean the north telescope's mirror?

- Review · The northern mirror prohibition covers the inventory cloth, which the question paraphrases as the stock rag. Cleaning the south transport cover is a different operation.
- Gold · `observatory-1` · group 1 · `[158, 205)` · line 4.
  > Never wipe the mirror with the inventory cloth.

#### observatory-q4 · multi

When condensation fogs the north telescope’s mirror, what change in the lamp must the operator wait for, and where is the restart recorded once the fog clears?

- Previous wording · “What lamp condition permits a restart and where is that restart logged?”
- Correction basis · The lamp condition applies to a fogged mirror. The operations log gives the separate recording instruction after the fog clears.
- Gold · `observatory-1` · group 1 · `[95, 157)` · line 3.
  > When the mirror fogs, wait for the amber indicator to go dark.
- Gold · `observatory-3` · group 2 · `[22, 109)` · paragraph 2 (block 2).
  > After north telescope fog clears, the operator records the restart in the Flint ledger.

#### observatory-q5 · unsupported

What is the mirror diameter for LQ-204 calibration?

- Unsupported rationale · LQ-204 is a calibration fixture. No dimension for the north mirror appears in the observatory originals or elsewhere in the development split.
- Gold · no evidence interval.

#### observatory-q6 · unsupported

What wavelength range does the amber lamp emit?

- Unsupported rationale · An amber state occurs in both telescope documents. None of the development originals gives spectral bounds for either lamp.
- Gold · no evidence interval.

### moulin · development

#### moulin-q1 · exact

Que mesure MR-801 ?

- Review · MR-801 relève la pression de la conduite basse à Rivage. MR-810 relève celle de la conduite haute à Plaine.
- Gold · `moulin-1` · group 1 · `[28, 86)` · line 2.
  > Le capteur MR-801 relève la pression de la conduite basse.

#### moulin-q2 · paraphrase

En dessous de quelle pression faut-il vérifier le tuyau inférieur à Rivage ?

- Previous wording · “Quelle baisse de pression déclenche une vérification du tuyau inférieur à Rivage ?”
- Correction basis · Le seuil absolu est inférieur à 17 bars. Le texte n’indique pas une baisse de 17 bars. L’intervalle inclut l’antécédent de « la conduite » qui précise qu’il s’agit de la conduite basse.
- Previous gold · `moulin-1` · group 1 · `[87, 145)` · line 3 · “Inspecter la conduite si la pression descend sous 17 bars.”
- Gold · `moulin-1` · group 1 · `[28, 145)` · line 2, line 3.
  > Le capteur MR-801 relève la pression de la conduite basse.
  > Inspecter la conduite si la pression descend sous 17 bars.

#### moulin-q3 · negation

Peut-on ouvrir la vanne pendant le contrôle à Rivage ?

- Previous wording · “Peut-on actionner la vanne pour la laisser ouverte pendant le contrôle à Rivage ?”
- Correction basis · La consigne interdit l’ouverture pendant l’inspection. Elle ne décrit pas le cas d’une vanne déjà ouverte. À Plaine, la vanne de vidange peut être ouverte après le contrôle.
- Gold · `moulin-1` · group 1 · `[146, 195)` · line 4.
  > Ne jamais ouvrir la vanne pendant une inspection.

#### moulin-q4 · multi

Sous quel seuil de pression doit-on contrôler la conduite basse de Rivage, et dans quel registre faut-il noter le contrôle ?

- Previous wording · “Quel seuil déclenche le contrôle de la conduite basse et dans quel registre le noter ?”
- Correction basis · Le premier intervalle inclut l’antécédent « conduite basse » et le seuil strict inférieur à 17 bars. Le second rattache son contrôle au registre Aster. Le seuil de 71 bars concerne Plaine.
- Previous gold · `moulin-1` · group 1 · `[87, 145)` · line 3 · “Inspecter la conduite si la pression descend sous 17 bars.”
- Gold · `moulin-1` · group 1 · `[28, 145)` · line 2, line 3.
  > Le capteur MR-801 relève la pression de la conduite basse.
  > Inspecter la conduite si la pression descend sous 17 bars.
- Gold · `moulin-3` · group 2 · `[32, 101)` · physical page 1.
  > Le contrôle de la conduite basse est consigné dans le registre Aster.

#### moulin-q5 · unsupported

Quel débit horaire faut-il programmer sur MR-801 ?

- Unsupported rationale · Les mesures et seuils du moulin sont des pressions, pas des débits. Aucun original de développement ne fixe de débit horaire pour MR-801.
- Gold · no evidence interval.

#### moulin-q6 · unsupported

Combien de litres la conduite de Rivage contient-elle avant l'inspection ?

- Unsupported rationale · Le contrôle est consigné dans le registre Aster, et 17 et 71 désignent des pressions en bars. Aucun original de développement ne donne en litres le volume de la conduite de Rivage.
- Gold · no evidence interval.

### ferry · held_out

#### ferry-q1 · exact

Which Juniper sailing is associated with gate JT-48?

- Previous wording · “Which sailing uses gate JT-48?”
- Correction basis · Both the formal loading assignment and the night boat’s quay map support the association. Only the first is a formal assignment, so the revised question asks for the association.
- Gold · `ferry-1` · group 1 · `[22, 81)` · physical page 1.
  > Pallet gate JT-48 is assigned to the Juniper night sailing.
- Gold · `ferry-3` · group 1 · `[81, 132)` · paragraph 3 (block 3).
  > JT-48 is marked on the quay map for the night boat.

#### ferry-q2 · paraphrase

Who can give permission to resume loading on a slick ramp for the Juniper night sailing?

- Previous wording · “Who can give permission to restart freight movement on a slick ramp?”
- Correction basis · The rule stops loading until the deck lead releases the ramp. The morning driver's release concerns the shore gate. The instruction does not cover freight movement generally.
- Gold · `ferry-1` · group 1 · `[82, 154)` · physical page 1.
  > When the ramp is slippery, stop loading until the deck lead releases it.

#### ferry-q3 · negation

May bicycles wait in the freight pallet lane for the Juniper night sailing?

- Previous wording · “May cyclists stand in the freight pallet line while waiting?”
- Correction basis · The prohibition applies to bicycles in the pallet lane. The morning document permits bicycles in a different marked vehicle lane.
- Gold · `ferry-1` · group 1 · `[155, 197)` · physical page 1.
  > Bicycles must not wait in the pallet lane.

#### ferry-q4 · multi

For the Juniper night sailing, when the loading ramp is slick, who can clear it for loading and where is the clearance recorded?

- Previous wording · “Who can clear the wet ramp and where is their clearance recorded?”
- Correction basis · Slipperiness is the rule's trigger regardless of its cause. The loading rule identifies the deck lead and the handover separately names the Reed book.
- Gold · `ferry-1` · group 1 · `[82, 154)` · physical page 1.
  > When the ramp is slippery, stop loading until the deck lead releases it.
- Gold · `ferry-3` · group 2 · `[23, 80)` · paragraph 2 (block 2).
  > The deck lead records each ramp release in the Reed book.

#### ferry-q5 · unsupported

What is the maximum vehicle mass accepted through JT-48?

- Unsupported rationale · The night gate is identified and its ramp rule is stated. Neither those sources nor the other nine held-out originals give a maximum vehicle mass at JT-48.
- Gold · no evidence interval.

#### ferry-q6 · unsupported

How many passengers are allowed on the ferry at night?

- Unsupported rationale · The night documents mention pallet gates, bicycles and ramp releases. No held-out original gives the night sailing’s passenger capacity. Morning arrangements cannot establish it.
- Gold · no evidence interval.

### cave · held_out

#### cave-q1 · exact

Quelle zone est désignée par CB-104 ?

- Review · Le code CB-104 désigne la réserve. Le code voisin CB-140 concerne la réception de Calcaire, également près d’une porte nord.
- Gold · `cave-1` · group 1 · `[28, 95)` · line 2.
  > Le code CB-104 identifie la zone de réserve, près de la porte nord.

#### cave-q2 · paraphrase

Quelle voie prendre pour sortir de la réserve de Basalte si le détecteur retentit ?

- Previous wording · “Quelle voie prendre pour sortir de la réserve si une sirène retentit ?”
- Correction basis · La consigne parle du détecteur qui sonne. Aucune source n’établit qu’une sirène distincte déclenche la même procédure. L’escalier Ouest dessert Calcaire.
- Gold · `cave-1` · group 1 · `[96, 157)` · line 3.
  > Si le détecteur sonne, quitter la réserve par l'escalier Est.

#### cave-q3 · negation

Peut-on emprunter le monte-charge de Basalte pendant l’alarme ?

- Previous wording · “L'ascenseur de service est-il utilisable pendant une alerte ?”
- Correction basis · Le texte désigne le monte-charge. L’autorisation hors alarme à Calcaire ne s’applique pas à Basalte.
- Gold · `cave-1` · group 1 · `[158, 208)` · line 4.
  > Ne pas emprunter le monte-charge pendant l'alarme.

#### cave-q4 · multi

Si le détecteur de Basalte sonne, par où évacuer la réserve et où se rassembler ensuite ?

- Previous wording · “Par où évacuer la réserve en cas d'alarme et où le personnel se retrouve-t-il ?”
- Correction basis · La sortie par l’escalier Est est liée au détecteur. Le point de contrôle donne séparément le rassemblement à Monolithe après avoir quitté la réserve.
- Gold · `cave-1` · group 1 · `[96, 157)` · line 3.
  > Si le détecteur sonne, quitter la réserve par l'escalier Est.
- Gold · `cave-3` · group 2 · `[26, 103)` · line 2.
  > Après avoir quitté la réserve, rejoindre le point de rassemblement Monolithe.

#### cave-q5 · unsupported

Combien de personnes la zone CB-104 peut-elle accueillir ?

- Unsupported rationale · CB-104 identifie la réserve sans donner sa capacité. Les consignes d’évacuation de Basalte et chacun des autres originaux du lot réservé laissent cette capacité indéterminée.
- Gold · no evidence interval.

#### cave-q6 · unsupported

Quel numéro de téléphone joindre pour remplacer le détecteur de Basalte ?

- Unsupported rationale · Les documents de Basalte précisent la réaction au détecteur et le point de rassemblement. Rien dans les douze originaux du lot réservé ne donne de numéro de maintenance pour ce détecteur.
- Gold · no evidence interval.

### ceramics · held_out

#### ceramics-q1 · exact

Which kiln uses sequence KI-603?

- Review · KI-603 is the current Indigo cycle. The visually similar KI-630 belongs to Cobalt.
- Gold · `ceramics-1` · group 1 · `[25, 82)` · paragraph 2 (block 2).
  > Cycle KI-603 is the current sequence for the Indigo kiln.

#### ceramics-q2 · paraphrase

What should the Indigo technicians do if the pressure gauge keeps fluctuating?

- Previous wording · “What should technicians do when the fuel pressure gauge keeps swinging?”
- Correction basis · The source prescribes suspending fuel, but neither the firing note nor the shift log identifies the measured pressure as fuel pressure.
- Gold · `ceramics-1` · group 1 · `[83, 158)` · paragraph 3 (block 3).
  > If the pressure needle oscillates, suspend fuel until the pressure settles.

#### ceramics-q3 · negation

Can the Indigo cycle resume while the back hatch remains open?

- Review · The Indigo note forbids restarting with the rear hatch open. Cobalt’s open-hatch preparation instruction applies before firing and at a different kiln.
- Gold · `ceramics-1` · group 1 · `[159, 199)` · paragraph 4 (block 4).
  > Do not restart with the rear hatch open.

#### ceramics-q4 · multi

When the Indigo pressure needle oscillates, what action is required and where is it recorded?

- Previous wording · “What action follows a swinging pressure needle and where is the action recorded?”
- Correction basis · The firing note requires suspending fuel until pressure settles, and the Indigo log records fuel suspension in the Ash folio. The site is explicit in both.
- Gold · `ceramics-1` · group 1 · `[83, 158)` · paragraph 3 (block 3).
  > If the pressure needle oscillates, suspend fuel until the pressure settles.
- Gold · `ceramics-3` · group 2 · `[24, 79)` · physical page 1.
  > Fuel suspension on Indigo is recorded in the Ash folio.

#### ceramics-q5 · unsupported

Which clay recipe is specified for KI-603?

- Unsupported rationale · The kiln texts identify cycles and operating instructions. None of the held-out originals gives clay ingredients, proportions, or a recipe for KI-603.
- Gold · no evidence interval.

#### ceramics-q6 · unsupported

How long must pressure stay constant before a restart?

- Unsupported rationale · Indigo requires suspending fuel until pressure settles and sets a separate closed-hatch restart rule. No held-out original specifies a minimum steady-pressure duration.
- Gold · no evidence interval.

### cartotheque · held_out

#### cartotheque-q1 · exact

À quelle galerie correspondent les plans portant le code CT-092 ?

- Previous wording · “Quels plans contient CT-092 ?”
- Correction basis · L’inventaire relie le lot aux plans de la galerie des Sources. La relève relie les mêmes plans au code CT-092. Les deux suffisent pour identifier la galerie, même si la relève ne décrit pas le contenu du lot.
- Gold · `cartotheque-1` · group 1 · `[36, 95)` · line 2.
  > Le lot CT-092 contient les plans de la galerie des Sources.
- Gold · `cartotheque-3` · group 1 · `[103, 162)` · line 3.
  > Les plans de la galerie des Sources portent le code CT-092.

#### cartotheque-q2 · paraphrase

Où mettre une boîte en carton mouillée à Lichen et comment la disposer ?

- Previous wording · “Où poser une boîte mouillée et comment la disposer ?”
- Correction basis · La consigne concerne un carton humide, à déplacer vers la table sans l’empiler. La table de Sable aux Archives est un autre emplacement.
- Gold · `cartotheque-1` · group 1 · `[96, 162)` · line 3.
  > Déplacer un carton humide vers la table de séchage sans l'empiler.

#### cartotheque-q3 · negation

À Lichen, peut-on utiliser la presse sur un carton encore humide ?

- Previous wording · “La presse est-elle autorisée quand un carton reste humide ?”
- Correction basis · La consigne de Lichen interdit cet usage. La mention des dossiers secs à Sable appartient à un autre site.
- Gold · `cartotheque-1` · group 1 · `[163, 220)` · line 4.
  > Ne jamais utiliser la presse sur un carton encore humide.

#### cartotheque-q4 · multi

À Lichen, où déposer les cartons humides et dans quel document noter le transfert ?

- Previous wording · “Où déposer les cartons humides et dans quel document noter le transfert ?”
- Correction basis · L’inventaire donne la destination et la relève demande de noter le transfert sur la fiche Craie. La table de Sable aux Archives n’apporte pas de preuve pour Lichen.
- Gold · `cartotheque-1` · group 1 · `[96, 162)` · line 3.
  > Déplacer un carton humide vers la table de séchage sans l'empiler.
- Gold · `cartotheque-3` · group 2 · `[32, 102)` · line 2.
  > Tout déplacement vers la table de séchage est noté sur la fiche Craie.

#### cartotheque-q5 · unsupported

Combien de plans contient le lot CT-092 ?

- Unsupported rationale · Les deux mentions du code CT-092 identifient la galerie des Sources. Aucun original du lot réservé ne donne le nombre de plans de ce lot.
- Gold · no evidence interval.

#### cartotheque-q6 · unsupported

Quel temps de séchage est prescrit pour CT-092 ?

- Unsupported rationale · La fiche Craie concerne la consignation du transfert, et la consigne indique une table et une interdiction. Aucun original du lot réservé ne prescrit une durée de séchage pour CT-092.
- Gold · no evidence interval.

## Remaining interpretation limits

- The Cedar register confirms where approved movements are recorded. The corpus leaves approval authority unspecified.
- Iris’s rule gives a required closure until ten during frost. It leaves other opening conditions unspecified. Basalte names the detector trigger and monte-charge. Indigo identifies the fuel response without specifying what the gauge measures.
- Scope comes from the title or preceding context of the retrieved document where the sentence uses a local reference. The disputed ferry and cartothèque alternatives now answer association questions rather than having to prove formal assignment or lot composition.
- No known remaining interval mismatches or unresolved question-label conflicts were found in the source-only review. The sources are synthetic and this is a proposed annotation set for independent review.

## Freeze, hashes and evaluation status

Version 1 remains frozen with the checkpoint `6f2020a77fcc6c6d698d5e94f1e09791b87adb43`. Version 2 freezes the corrected annotations on the same original bytes, canonical extraction, families and splits. The observed first-run development and historical metrics retain their original annotations.

The serving profile remains pinned multilingual E5 Small QInt8 ONNX (`e5-small-qint8-v1`, revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`), with PostgreSQL English plain lexical ranking (`ts_rank_cd` normalization 32), exact cosine and reciprocal rank fusion constant 60, depth 10 per channel. Evidence coverage remains full canonical interval containment and distinct required-group gain. No relevance cutoff was added.

| Artifact | Status | SHA-256 |
| --- | --- | --- |
| `annotation-review.md` | Original, preserved | `3d534df17dd69060097238732c07df269823e72248564389e5306470a3dc1359` |
| `corpus.json` | Original, preserved | `1047b5c6373c1ad20935306af2c1b434f7fe90e9c1b2c49d2600bd3d21b4a074` |
| `labels.json` | Original, preserved | `f3b54a6cabee67801462262fb320893f3a49d2852251aa8c362a87eb3183f865` |
| `queries.json` | Original, preserved | `a1abaa1ef60a9c329008b82ec201afe774d08db86f93aa1f2dd5ff6a7d4a6298` |
| `freeze.json` | Original, preserved | `cec58b4dcc7176b2d17a21ea69f3213994d58f2605fd6fec0299e83284144551` |
| `review-notes.md` | Original, preserved | `436a8842ba2c271f1e466185af6029d29f92fd8862dd8cdee05aae3008bc4e37` |
| `selected.json` | Original, preserved | `106b92c8b70b79e34fb4ecd06e7809d4672a5143b2bc75029a374ec0f45b7216` |
| `historical.json` | Original, preserved | `6cea2d0804ff29bd78e9bbaa385a98124aeec97d3faaa0be4389bea6d8d0a8d5` |
| `development.json` | Original, preserved | `7e6c855b9427a607231bb52fa6f703ba9a89475b39534460678023655756c306` |
| `contention.json` | Original, preserved | `2401d64dae34a85b748175e3d7bc45cdb44782f8ced8926d643d91e85b97c345` |
| `queries-v2.json` | Revised, frozen | `1ca49b5cc66bc72b75c92f6d79e0dea4342640aacac8cabe19e54491101ec478` |

The detached `freeze-v2.json` manifest records the digest of this Markdown file and the revised machine-readable questions. The review file omits its own digest so its content can be hashed without self-reference. The original and canonical SHA-256 for each document are listed alongside the full text above.

Integrity checks cover 24 re-extracted originals, 48 questions, 42 exact gold intervals with parsed locators, eight intact families and all 16 unsupported cases.

## PHASE REPORT — EVIDOC

1. Phase and objective. P2.3b.2 annotation correction, after local engineering approval.
2. Changes. Corrected 25 question wordings, removed one weak alternative and expanded two gold intervals based on the original sources.
3. Decision. Version the corrections separately from the exposed first-run data. Keep scoring rules and selected configuration fixed.
4. Deliverables. This review, `queries-v2.json`, the detached `freeze-v2.json` and the offline annotation checker.
5. Database and API. Offline extraction of the fictional originals only. No database, schema, model or API changes.
6. Checks. Offline source and freeze verification passed. The three targeted unit tests passed with zero skips. The documentation, scoped static checks, Git preservation and staged secret checks passed.
7. Evaluation. Revised development and fresh held-out retrieval were not run. First-run outcomes remain associated with v1.
8. Security. The review contains fictional source text only. Existing production, deployment and tenant boundaries were outside this correction.
9. Limits. Source review establishes these fixture labels. It does not establish retrieval quality or authorize evaluation on the reserved families.
10. Reproduction. Run the commands below from the repository root.
11. Next checkpoint. Explicit authorization on the frozen v2 annotations is required before held-out scoring.
12. Approval. AWAITING REVIEW.

| Command | Exit | Result |
| --- | ---: | --- |
| `.venv/bin/python scripts/check_retrieval_annotations.py` | 0 | 24 actual offline extractions, 48 stable questions, 42 revised gold intervals with exact locators, 43 original intervals checked, eight split families and 16 unsupported cases |
| `.venv/bin/python -m pytest -q backend/tests/test_index_chunking.py::test_metrics_match_hand_calculation_and_deduplicate_evidence backend/tests/test_retrieval_rank.py` | 0 | Three unit cases passed, zero failed or skipped |
| `.venv/bin/ruff check scripts/check_retrieval_annotations.py` and `.venv/bin/ruff format --check scripts/check_retrieval_annotations.py` | 0 | Checker lint and formatting passed |
| `MYPYPATH=backend/src .venv/bin/mypy scripts/check_retrieval_annotations.py` | 0 | Scoped strict static typing passed |
| `.venv/bin/python scripts/check_docs.py` | 0 | Documentation checks passed |
| `git diff --cached --check` and `.venv/bin/python scripts/check_secrets.py` | 0 | Staged whitespace and local secret scan passed |
| `git diff --cached --diff-filter=MD --exit-code 6f2020a77fcc6c6d698d5e94f1e09791b87adb43 -- evals backend frontend .github pyproject.toml uv.lock docs/reports/P2.3b.2-retrieval-report.md docs/reports/P2.3b.2-validation.json` | 0 | Existing frozen artifacts and engineering paths are byte-identical |

**P2.3b.2 ANNOTATIONS REVISED — AWAITING FINAL HELD-OUT AUTHORIZATION. NO FRESH HELD-OUT RETRIEVAL EXECUTED. RAG NOT STARTED.**
