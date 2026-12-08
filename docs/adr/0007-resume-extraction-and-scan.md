# 0007 — Text-extraction first résumé pipeline, deterministic scan

- Status: Accepted
- Date: 2026-12-09

## Context

The prototype has to prove the core loop: a student brings a résumé, gets honest
feedback, fixes it, and exports an ATS-friendly PDF. Budget is one week and the
deployment target is Render, where installing Poppler/Tesseract/LaTeX is heavy
and slow. Candidates are largely Indian engineering students uploading PDFs
produced by Word, Google Docs, or Canva.

Two failure modes must be avoided:

1. Telling a student their résumé is "optimized for 97% of ATS" when nothing of
   the sort was measured.
2. Accepting a scanned, image-only PDF and returning an empty résumé.

## Decision

- **Extraction is PDF text only.** `pypdf` first, `pdfplumber` as a fallback,
  both pure Python. A PDF whose extracted text is under 40 characters raises
  `unreadable_pdf` (HTTP 422) with a human-readable message telling the student
  to export a text-based PDF. **OCR is explicitly out of scope for Release 1.**
- **Scan output is decomposed, never collapsed.** The response separates
  `readability` (word/bullet counts, metrics, weak phrases, action verbs),
  `sections` (present/missing), and `jd_match` (keyword coverage against a
  supplied job description). The single number is `estimated_score` and every
  response carries `score_label: "estimate"`.
- **Scans are persisted.** `resume_scans` stores the engine version and the
  three JSON payloads so a result can be replayed and compared after a change.
- **Export is ours.** `reportlab` renders a single-column, Helvetica PDF with
  real text objects and headings, round-tripping through the same extractor in
  tests. No external binary, no LaTeX, no DOCX in Release 1.
- **CPU-bound work runs off the event loop** via `asyncio.to_thread`.

## Consequences

- A scanned résumé is rejected with a clear reason instead of silently scoring
  an empty document. This is a product limitation we state plainly.
- Scores are reproducible: same text plus same engine version gives the same
  output, so support can reproduce a complaint.
- Students cannot mistake the estimate for a guarantee, because the label
  travels with the number.
- Search-based keyword match is shallow compared with embeddings. Accepted for
  the prototype; `engine_version` makes an upgrade visible to stored rows.

## Alternatives considered

- **OCR via Tesseract**: adds a system dependency to Render, roughly 5–10 s per
  page, and still needs layout heuristics. Deferred to a later release.
- **DOCX support**: `python-docx` would cover a common format, but the export
  contract is PDF, so the prototype keeps one input path.
- **A single opaque "ATS score"**: cheapest to build, and dishonest.
