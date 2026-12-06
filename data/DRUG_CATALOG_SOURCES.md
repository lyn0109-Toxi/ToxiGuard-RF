# FDA drug name catalog

`drug_catalog_fda.json.gz` contains **4,192** brand or trade-name and active-ingredient combinations. The catalog supports name discovery. It describes U.S. FDA listing snapshots. Current marketing status, prescribing information, international approvals, sales, and indication-level revenue require their own sources.

## Orange Book

- Original source: [FDA Orange Book data files](https://www.fda.gov/drugs/drug-approvals-and-databases/orange-book-data-files) and [FDA original archive](https://www.fda.gov/media/76860/download?attachment=).
- Retrieved 2026-12-06 UTC from a [pinned public mirror](https://github.com/tienfd13156-creator/fda-orange-book-public-mirror/tree/15d441ac8eedd31a366c2937e52b0383a4ef263a). Its [manifest](https://github.com/tienfd13156-creator/fda-orange-book-public-mirror/blob/15d441ac8eedd31a366c2937e52b0383a4ef263a/data/latest.json) reports a 2026-12-03 retrieval from the FDA. The [pinned ZIP](https://github.com/tienfd13156-creator/fda-orange-book-public-mirror/blob/15d441ac8eedd31a366c2937e52b0383a4ef263a/data/d4dbc9d85df4fbd78c5e448f130a55b05054f529d2054a46df10735437792241.zip) matched SHA-256 `d4dbc9d85df4fbd78c5e448f130a55b05054f529d2054a46df10735437792241`. ZIP integrity checks passed. Direct FDA download returned a cloud proxy denial, so the FDA archive and the mirror could not be independently compared byte for byte.
- From 48,990 `products.txt` rows, retained 25,660 RX or OTC records with a six-digit NDA or ANDA and a dated approval or the FDA's legacy “Approved Prior to Jan 1, 1982” marker. Excluded `DISCN` records and any row without final approval evidence in this table. Retained drugs such as Tylenol (acetaminophen) and Ozempic (semaglutide). Product strength and dosage-form variants collapse to a single brand and ingredient-set result. This yields 4,046 entries.

## Purple Book

- Original source: [FDA Purple Book monthly downloads](https://purplebooksearch.fda.gov/downloads).
- Retrieved 2026-12-06 UTC from [Seal's CC0 featured biologics extract](https://github.com/opvia/fda-gxp-datasets/blob/5603d849a490874f34687df569529e1396938aae/data/fda-purple-book-featured-biologics.csv) at commit `5603d849a490874f34687df569529e1396938aae`, based on the October 2026 monthly release. Retrieved CSV SHA-256 is `5364269d41d711f2886ed168fc6f6b6487c3e15070e77f8141db66c777d8ba60`. The extract is a featured subset of the Purple Book. It contributes 146 entries after combining its 150 dated BLA rows with the Orange Book results.
- Each entry links to the FDA Drugs@FDA application or Purple Book BLA. The cloud proxy prevented direct checks of FDA destination pages.

## Deduplication

Product names and ingredients retain source spelling with whitespace normalized. Equivalence uses Unicode NFKC, case folding, and alphanumeric tokens. Ingredient sets are compared without regard to order. Orange Book ties prefer the NDA over the ANDA and then the lowest application number and product number. Purple Book ties prefer the lowest BLA number. Where both have the same brand and ingredient set, the Orange Book result takes precedence. The JSON is sorted by normalized brand and ingredient set, and gzip stores a fixed zero timestamp for repeatability.

## Company and case references

The app adds selected brand and ingredient references from SEC filings and product labels. These supply Korean and English search aliases, links to the corresponding reported revenue line where available, and references from the Telmisartan case. When a brand and ingredient set also appears in the FDA snapshot, the app uses the more specific filing or label entry from the curated catalog. Grouped SEC product amounts remain at their published scope.
