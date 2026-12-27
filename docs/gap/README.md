# Literature search: digital SRAM CIM for keyword spotting, and RISC-V SoCs with CIM (2024–2026)

Run 2026-12-15 (logged in UTC: 2026-12-14 16:13–16:21). Scope: 2024–2026 publications on (A) compute-in-memory (CIM)
for keyword spotting (KWS), with digital SRAM CIM as the focus, and (B) RISC-V SoCs or microcontrollers with a CIM macro.

## Files

| File | What it holds |
|---|---|
| `sources.csv` | 511 unique records, deduplicated by DOI, then arXiv id, then normalised title. For each: the automatic screen, the manual screen, the queries and ranks that found it (`found_by`), and `in_lit_review` (its DOI or arXiv id appears in `LITERATURE_REVIEW.md`, `NOVELTY_SYSTEM.md` or `figures/lit_data.py`) |
| `queries.csv` | Every call: run, query id, database, query text, endpoint, parameters, access time (UTC), HTTP status, error, the total the database reported, the number retrieved, the raw file |
| `raw/` | Every raw response (and a `.meta.json` per successful call); `raw/queries_run1.csv` is run 1's log as written |
| `search.py` | The search: `python3 search.py` (no API key; Crossref without `mailto`). A rerun reuses every response already saved with HTTP 200 and repeats only the failed calls |
| `screen_manual.py` | The manual screen as an explicit title → decision table: `python3 screen_manual.py` after `search.py` |

## Queries

| Id | Topic | Query (OpenAlex, Semantic Scholar, Crossref) | arXiv `search_query` |
|---|---|---|---|
| A1 | CIM-KWS | digital SRAM compute-in-memory keyword spotting | `all:"compute-in-memory" AND all:SRAM AND all:"keyword spotting"` |
| A2 | CIM-KWS | compute-in-memory keyword spotting | `all:"compute-in-memory" AND all:"keyword spotting"` |
| A3 | CIM-KWS | in-memory computing keyword spotting | `all:"in-memory computing" AND all:"keyword spotting"` |
| A4 | CIM-KWS | computing-in-memory macro keyword spotting chip | `all:"computing-in-memory" AND all:"keyword spotting"` |
| B1 | RISC-V-CIM | RISC-V compute-in-memory SoC | `all:"RISC-V" AND all:"compute-in-memory"` |
| B2 | RISC-V-CIM | RISC-V in-memory computing accelerator | `all:"RISC-V" AND all:"in-memory computing"` |
| B3 | RISC-V-CIM | RISC-V SRAM computing-in-memory processor | `all:"RISC-V" AND all:"computing-in-memory"` |

The year range is set in each database: OpenAlex `filter=publication_year:2024-2026`; Semantic Scholar
`year=2024-2026`; arXiv `submittedDate:[202401010000 TO 202612312359]`; Crossref
`filter=from-pub-date:2024,until-pub-date:2026`. Every call takes the first 50 records by relevance.

## Calls and counts

34 calls: 28 in run 1, then 6 repeats of the failed Semantic Scholar calls in run 2.

| Database | Calls with HTTP 200 | Records retrieved | Reported totals |
|---|---|---|---|
| OpenAlex (`/works?search=`) | 7 of 7 | 350 | 376 to 14,466 per query |
| Semantic Scholar (`/graph/v1/paper/search`) | **2 of 7** (B2; A3 on the retry) | 100 | 50 (A3, as returned) and 790 (B2) |
| arXiv (`/api/query`) | 7 of 7 | 56 (every match) | 2 to 15 per query |
| Crossref (`/works?query.bibliographic=`) | 7 of 7 | 350 | 101,182 to 649,994 per query |

- **This is a bounded search, not an exhaustive one.** OpenAlex and Crossref rank by relevance, and their totals count
  any partial match (Crossref's counts are most of its 2024–2026 index), so only their first 50 are read. arXiv's
  totals are small, and every match was read.
- **The screens:**
  - *Automatic* (`screen`): a CIM term together with a KWS term or a RISC-V term, in the title or abstract, and a year
    in range. It included 68 records.
  - *Manual* (`relevance`), by Claude from title and abstract (and the project's notes, marked "proj"), to be checked by
    the student:
    - **31 core**: 12 CIM for KWS, 17 RISC-V with CIM, and 2 both (CIMR-V; the RISC-V/eFlash CIM work);
    - **44 related**: KWS chips without CIM, near-memory RISC-V designs, tools, and CIM works that use KWS only as a
      benchmark;
    - **10 off**: they matched the words only.

## Warnings

- **Semantic Scholar failed on 5 of 7 queries** (A1, A2, A4, B1, B3): HTTP 429, after one retry each. The shared pool
  without a key was saturated, so its coverage is partial. A free key (`S2_API_KEY`,
  https://www.semanticscholar.org/product/api#api-key-form) would allow a rerun; `search.py` repeats only those calls.
- **IEEE Xplore and the ACM Digital Library were not searched,** because they have no open API that this search can
  use. Most CIM chips are published by the IEEE (ISSCC, JSSC, VLSI, TCAS, CICC, ESSCIRC). OpenAlex and Crossref index
  their metadata, but often without abstracts, so a manual IEEE Xplore search remains the stronger check.
- **No abstract:** Crossref abstracts are often missing. 11 of the 75 core and related records have none (for example
  KSPiM and the on-chip-training KWS chip), so their screen rests on the title alone.
- **Memory type and compute domain** are filled in only where the title or abstract states them; "?" means it is not
  stated, not that it is absent. Check the papers before using these columns in a table.
- The finding that few works are *digital SRAM* CIM for KWS rests on this bounded search, so it is not proof of
  absence.

## Limitations appraisal (2026-12-15)

- `LIMITATIONS.md`: method, column counts, candidate gaps, combinations, biases, and what would settle open cells.
- `limitations_matrix.csv`: 57 papers from the search, 3 it missed (iMCU, Fu et al., Li et al.; rows M1 to M3) and a HopCIM row; 19 properties as `code: note`; stated and unstated
  limitations.
- `limitations_tables.md`: the same matrix as tables (generated).
- Scripts:
  - `collect_abstracts.py` writes `appraisal_texts.json` and `abstract_lookups.csv`.
  - `appraise.py` writes the CSV and the tables.
