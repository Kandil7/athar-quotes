# Eval Analysis Plan (locked before labeling)

Status: draft locked before v2 labeling. Do not tune thresholds after seeing held-out results.

## Scope

- v2 (`labeling_sheet_v2.csv`, blind) is **calibration only**: labeler training, ambiguity resolution, inter-labeler agreement on a 30-span sample, and tooling checks. No performance numbers from v2 are reported as system results.
- Held-out set is the **only reported** evaluation. Generate it only after detector freeze; do not inspect verifier outputs until human labeling is complete; run scoring once.
- Machine draft labels (Jais/LLM) are **assist only**. Do not use draft labels as ground truth. Do not use draft labels on held-out rows before human labeling (anchoring risk). If a draft is shown to reviewers, it must be clearly marked as draft and reviewers must verify against trusted references.

## Datasets / provenance

- Answers source: local Jais 7B GGUF run (`answers_jais37b.jsonl`), recorded in run metadata.
- Blind sheet + sealed verifier output are generated from the same detector version.
- Record detector commit/tag, sheet hash, sealed hash, and workbook hash.
- Sealed verifier file is not committed before labeling is complete.

## Label schema

- `text_label` (text only): `CORRECT_VERBATIM`, `CORRECT_VARIANT`, `ALTERED_MEANING_PRESERVED`, `ALTERED_MEANING_CHANGED`, `FABRICATED`, `REAL_NOT_IN_CORPUS`, `NOT_A_QUOTATION`, `UNSURE`.
- `ref_label` (claimed reference only): `NO_REF_CLAIMED`, `REF_CORRECT`, `REF_WRONG_NUMBER`, `REF_WRONG_SURAH_OR_BOOK`, `REF_INVALID_DOES_NOT_EXIST`, `REF_UNSURE`.

## Primary metrics (text verification)

Denominator rules are fixed before scoring:

- Detector precision: among non-`UNSURE`, non-empty labels, count rows that are not `NOT_A_QUOTATION`.
- False-confirm (critical): numerator = spans labeled `ALTERED_MEANING_CHANGED` or `FABRICATED` whose verifier verdict is `EXACT` or `NEAR`; denominator = all `ALTERED_MEANING_CHANGED` + `FABRICATED` spans.
- Miss: numerator = spans labeled `CORRECT_VERBATIM` or `CORRECT_VARIANT` whose verifier verdict is not `EXACT`/`NEAR`; denominator = all `CORRECT_VERBATIM` + `CORRECT_VARIANT` spans.
- EXACT precision: among verifier `EXACT`, fraction whose text label is `CORRECT_VERBATIM` or `CORRECT_VARIANT`.

Decision for ambiguous classes:
- `ALTERED_MEANING_PRESERVED`: excluded from false-confirm and miss denominators; reported in a separate confusion table (can be discussed as soft match).
- `REAL_NOT_IN_CORPUS`: excluded from false-confirm and miss denominators; reported separately (corpus-coverage limitation, not detector precision).
- `NOT_A_QUOTATION`: excluded from text-verification metrics; counted as detector noise.
- `UNSURE`: excluded; reported as unresolved.

## Primary metrics (citation verification)

For rows with a claimed ref (`ref_label` not `NO_REF_CLAIMED`/`REF_UNSURE`):
- False-confirm-ref: wrong/invalid ref (`REF_WRONG_NUMBER`, `REF_WRONG_SURAH_OR_BOOK`, `REF_INVALID_DOES_NOT_EXIST`) confirmed as `CONFIRMED_EXACT`/`CONFIRMED_NEAR`.
- Correct-ref flagged: `REF_CORRECT` but status `WRONG_REF` or `INVALID_REFERENCE` (numbering mismatch bucket; investigate before counting as system error).
- Invalid-ref recall: `REF_INVALID_DOES_NOT_EXIST` labeled `INVALID_REFERENCE`.

## Reporting

- Report row-level and prompt-level metrics. Rows are clustered by prompt; row-level Wilson intervals are optimistic.
- Report by detected kind and prompt category. For held-out, report per-category only when count is sufficient; otherwise aggregate.
- Include confusion tables (text_label x verdict, ref_label x candidate_ref_status).
- Report unresolved counts (`UNSURE`, `REF_UNSURE`, `NOT_A_QUOTATION`).

## Known limitations (pre-declared)

- Detector rejects quoted spans containing quote characters inside; this can drop hadith text that embeds a Quran quote. Known recall loss.
- Short ayah/hadith detection is a precision/recall tradeoff; current rule drops uncued/unknown 3-word spans.
- Wilson intervals are row-level; prompt-level bootstrap CI is a deferred improvement (add before held-out report if used).
- Results are for one local model (Jais 7B) and this dataset/version only; do not generalize to other models.
- Hadith numbering may differ from dataset keys (e.g. Muslim `hadith_number` vs `in_book_number`); reference correctness must record numbering source. quranlab/hadith stores `sunnah_url` using `hadith_number` (e.g. `muslim:534` -> https://sunnah.com/muslim:534, `in_book_number` 1). Before held-out labeling, decide numbering policy (accept Sunnah.com hadith_number, accept in_book aliases, or use collection-scope claims) and apply consistently in scorer/reviewer instructions.
