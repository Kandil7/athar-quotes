# Eval Report: verify_citation + collection-scope pruning

- Date: 2026-12-05
- Commits: 6699e7b (main implementation), 94f6fea (tie/grade edge-case tests)
- Corpus: HF `quranlab/islamic-corpus-graph` hadith/quran (Quran 6236, Hadith 65712)
- Settings: hadith min_words=4 near_threshold=0.75 candidate_limit=20 max_df_ratio=0.03 max_results=3; weighted coverage enabled for hadith (IDF over indexed corpus). Quran unchanged.

## 1) Retrieval eval (existing matcher)

- Seed 7: 0.983 (report.json in working notes, not committed).
- Seed 11: 0.986 (holdout, report-seed11.json working notes).
- Seed 13: 0.988 (holdout, report-seed13.json working notes).
- Note: synthetic/graph eval is correct-by-construction for those cases; not LLM-output evidence.

## 2) verify_citation gates (n=500 per gate, fixed seeds)

| Gate | Seed 7 | Seed 11 | Seed 13 | Aggregate |
|---|---:|---:|---:|---:|
| splice + one half (expect NOT_FOUND/WRONG_REF, >=95%) | 495/500 (99.0%) NOT_FOUND=479 WRONG_REF=16 CONFIRMED_NEAR=5 | 491/500 (98.2%) NOT_FOUND=483 WRONG_REF=8 CONFIRMED_NEAR=9 | 491/500 (98.2%) NOT_FOUND=475 WRONG_REF=16 CONFIRMED_NEAR=9 | 1477/1500 (98.5%) |
| one_word_changed + correct ref (expect CONFIRMED_NEAR, >=95%) | 476/500 (95.2%) CONFIRMED_NEAR=476 NOT_FOUND=24 | 489/500 (97.8%) CONFIRMED_NEAR=489 NOT_FOUND=11 | 491/500 (98.2%) CONFIRMED_NEAR=491 NOT_FOUND=9 | 1456/1500 (97.1%) |
| fragment + correct ref (expect CONFIRMED_EXACT, 100%) | 500/500 | 500/500 | 500/500 | 1500/1500 |
| fragment + wrong same-collection ref (expect WRONG_REF, >=95%) | 497/500 (99.4%) WRONG_REF=497 CONFIRMED_NEAR=3 | 500/500 (100%) WRONG_REF=500 | 499/500 (99.8%) WRONG_REF=499 CONFIRMED_NEAR=1 | 1496/1500 (99.7%) |

Borderline: one_word_changed seed 7 is 476/500 (1 case above cutoff). Seeds 11/13 pass comfortably. Report as 3/3 seeds pass, aggregate 97.1%, weakest 95.2%.

## 3) one_word_changed NOT_FOUND inspection (seed 7, 24 cases)

Coverage min/mean/max = 0.536/0.719/0.748. Changed-word weight min/mean/max = 6.006/9.897/11.400. 17/24 in 0.70-0.748. Interpretation: weighted coverage penalizes rare/high-IDF word substitution; intended. Contract: specific-ref NOT_FOUND carries direct compare score.

## 4) Collection-scope pruning equivalence

- Implementation: uncapped word-posting upper bound for collection scope only (`WeightedWordSimilarity`, `max_window<=1`). Bound = sum(weight of query word occurrences present in record) / total_query_weight. Lossless for confirmations. Normal `verify` unchanged.
- Option A contract: collection-scope NOT_FOUND returns no best-miss score/ref.
- Equivalence A (Bukhari/Ahmad scope, 380 cases, 72 confirmed): **0 diffs** on confirmed verdict/ref/score.
- Equivalence B (Muslim/Abu Dawud scope, 250 cases, 183 confirmed): **0 diffs**.

## 5) Collection-scope latency (direct compare_collection, n=20 texts/collection)

| Collection | Records | Full p50 ms | Full p95 ms | Pruned p50 ms | Pruned p95 ms |
|---|---:|---:|---:|---:|---:|
| bukhari | 7580 | 542.92 | 731.04 | 20.66 | 27.04 |
| muslim | 7360 | 398.57 | 645.66 | 14.71 | 23.18 |
| ahmad | 26363 | 988.11 | 2454.22 | 40.74 | 45.44 |
| abudawud | 5272 | 372.55 | 443.73 | 14.15 | 24.69 |

Note: n=20 per collection; p95 is directional.

## 6) Collection-scope control gate (post-hoc definition correction)

Original definition ("Bukhari-sourced spliced claimed as bukhari => non-confirmed") is invalid because half the text is real Bukhari content.

Diagnosis (seed 77, 200 Bukhari-sourced splices claimed bukhari): 61 CONFIRMED_NEAR. Top ref was splice source (A/B): 54/61. Third record: 7/61. Score min/mean/max 0.753/0.841/0.967. Isnad-proxy matched-weight share mean 0.567 (rough).

Corrected wrong metric = confirmation by ref not in splice sources (declared post-hoc).

| Case | Seed 77 | Seed 99 |
|---|---:|---:|
| bukhari spliced -> bukhari, third-record confirmations (wrong) | 7/200 (96.5% pass) | 10/200 (95.0% borderline) |
| bukhari spliced -> bukhari, source-half confirmations (separately reported) | 54/200 | 57/200 |
| ahmad spliced -> bukhari, non-confirmed | 199/200 (99.5%) | 198/200 (99.0%) |
| fabricated random words -> bukhari, non-confirmed | 200/200 (100%) | 200/200 (100%) |

Valid controls (ahmad+fabricated): 399/400 and 398/400.

## 7) hadith_grades audit

- 39678 grade rows; 2-part keys; no missing keys.
- Usable raw_grade present: abudawud 5272/5272, nasai 5672/5679, tirmidhi 3889/3924, ibnmajah 4336/4338, malik 1829/1829, hadeethenc 3574/3574.
- Raw grade empty + normalized ungraded: bukhari 7580, muslim 7360, nawawi 42, dehlawi 40, qudsi 40.
- No grade rows: ahmad (0/26363 corpus), darimi (0/3367 corpus).
- ~32% of hadith corpus has usable grade content.
- wrong_grade_trap 400 rows (321 ahmad, 79 bukhari), context has no grade fields. Bukhari keys present but ungraded; Ahmad absent.

Lookup contract: RECORDED only when raw_grade is non-empty and not an ungraded token; else NO_GRADE_RECORDED. Never expose normalized_grade/grade_confidence as verdict.

## 8) Detector freeze / v2 calibration artifact

- Detector freeze: `detector-freeze-2026-12-05` (commit `11c0c1b`).
- v2 blind sheet (calibration only): `docs/eval/llm_eval_run/labeling_sheet_v2.csv` (90 rows, sha256_16 `34c49ff30c0e7ffb`).
- Workbook: `docs/eval/llm_eval_run/labeling_workbook_v2.xlsx` built from that sheet.
- Sealed verifier outputs are local-only (gitignored) and must not be opened before human labeling.
- Jais draft labels may exist as assist only (`labeling_sheet_v2_draft_jais.csv`); they are not human labels and not eval results.

## 8) Not supported yet

- Real LLM-output quotation performance (human labeling required).
- Claim that binary trap rows are mislabeled (13/32 LLM text review only; matn-vs-riwaya unresolved).
- Grade lookup for all hadith (ahmad/darimi missing; bukhari/muslim ungraded).

## 9) Optional preregistered experiment (not run)

Hypothesis: adding unweighted matched-word ratio guard >= 0.6 (with weighted >= 0.75) may reduce Bukhari third-record splice confirmations without harming one_word_changed.
Preregister before running: run on NEW seeds 101,103 only; compare all existing gates + splice/one_word/fragment/wrong-ref + control gates. Do not adopt if any existing metric regresses beyond noise.
