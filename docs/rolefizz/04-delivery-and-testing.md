# RoleFizz Delivery Plan and Testing Matrix

**Status:** 12-week execution plan | **Milestone 1:** Before Sunday, 13 December 2026 (Prototype — 2-week sprint)  
**Related Docs:** [01-product-requirements.md](./01-product-requirements.md) | [02-portals-and-workflows.md](./02-portals-and-workflows.md) | [03-technical-architecture.md](./03-technical-architecture.md)

---

## 1. Team Roles (No Personal Names)

| Role Title | Primary Responsibility |
| :--- | :--- |
| **Product Lead** | Scope, technical contracts, integration, GTM coordination, release acceptance |
| **Frontend Engineer** | Web interface (Next.js) and browser journeys |
| **Backend Engineer** | API (FastAPI), Postgres database, access rules, and external integrations |
| **ATS & Metrics Lead** | ATS test cases, feedback quality standards, and product metrics |
| **QA & Release Lead** | Coordination, end-to-end testing, and release tracking |
| **Interviewer & College Ops Lead** | Interviewer inputs and college pilot requirements |
| **Onboarding & Copy Lead** | Student/college onboarding, product copy, and launch communication |
| **Architecture Reviewer** | Architecture review and release readiness sign-off |
| **Product Strategy Advisor** | Product strategy advisory |
| **Commercial & Sponsor Approver** | Sponsor budget and commercial terms approval |

---

## 2. Prototype Milestone: Before Sunday, 13 December 2026

**Goal:** Prove the core student résumé journey works live end-to-end within two Sundays (by **13 Dec 2026**), while clearly labeling sample booking/feedback screens.

### What Must Work Live by 13 Dec 2026
1. **Sign-In (`REQ-01`):** Student signs in via Supabase Auth and lands on Student Dashboard.
2. **Private CV Upload (`REQ-02`):** Priya (a final-year undergraduate student) uploads a CV; FastAPI stores it in private Supabase Storage.
3. **Basic ATS Scan (`REQ-03`):** FastAPI extracts text, runs readability/section checks + basic JD keyword match, and returns findings.
4. **Readable PDF Export (`REQ-02`):** Student edits text and downloads a clean, readable PDF (failed export preserves the free allowance).
5. **Test-Mode & Sample Labels:** Razorpay runs in **Test Mode** only. Booking slots and feedback report screens are **clearly labeled as sample data** (`SAMPLE — Prototype Preview`).

---

## 3. 12-Week Delivery Plan

| Phase | Task & Deliverable | Owner | Dependency | Definition of Done |
| :--- | :--- | :--- | :--- | :--- |
| **Wk 1 (By Sun, 6 Dec)** | Repo scaffold, Supabase Auth, private CV upload & basic ATS scan | **Backend Engineer** (API) & **Frontend Engineer** (UI) | Technical contract from **Product Lead** | Priya signs in, uploads CV privately, and views extracted text + basic scan findings. |
| **Wk 1 (By Sun, 6 Dec)** | Sample ATS test CVs & expected findings | **ATS & Metrics Lead** | None | 3 sample CVs (including Priya, with no work experience) documented with expected checks. |
| **Wk 2 (By Sun, 13 Dec)** | Editable CV text, readable PDF export (failed-export guard) & Razorpay Test Mode | **Backend Engineer** & **Frontend Engineer** | Wk 1 scan API | **Prototype live:** Priya edits text, downloads readable PDF, and sees clearly labeled sample booking/feedback screens. |
| **Wk 2 (By Sun, 13 Dec)** | Prototype review & open-decision lock (`DEC-01`, `DEC-02`) | **Architecture Reviewer** & **Product Lead** | Live prototype demo | `DEC-01` (retry vs. 2 rounds) & `DEC-02` (transcription) resolved before billing work starts. |
| **Wk 2 (By Sun, 13 Dec)** | Commercial terms & INR price approval (`DEC-03`) | **Commercial & Sponsor Approver** & **Product Strategy Advisor** | Cost estimate from **Product Lead** | Final INR price, refund, and no-show rules approved in writing. |
| **Wk 3–4** | Grounded Gemini ATS suggestions + fallback (`REQ-03`) | **Backend Engineer** | Sample CVs from **ATS & Metrics Lead** | AI suggestions never invent facts; fallback works when Gemini fails. |
| **Wk 3–4** | Student Onboarding & UI copy | **Onboarding & Copy Lead** | Page wireframes from **Frontend Engineer** | Plain-English labels for ATS estimate, IST times, and retry status reviewed. |
| **Wk 5–6** | Interviewer availability, slot locking & IST booking (`REQ-04`) | **Backend Engineer** & **Frontend Engineer** | DB schema approved by **Architecture Reviewer** | Two concurrent bookings on one slot allow only 1 winner; times shown in IST. |
| **Wk 5–6** | Razorpay Live/Test checkout & idempotent webhooks (`REQ-05`) | **Backend Engineer** | `DEC-03` pricing | Replaying `payment.captured` twice creates only 1 booking. |
| **Wk 7–8** | College portal, cohorts, invites & sponsored seats (`REQ-06`) | **Backend Engineer** & **Frontend Engineer** | Pilot requirements from **Interviewer & College Ops Lead** | Sponsored student books for ₹0; College A cannot see College B. |
| **Wk 7–8** | Embedded Daily room (recording off) & tech events (`REQ-08`, `REQ-09`) | **Backend Engineer** & **Frontend Engineer** | Daily account setup | Video room works in browser with recording off; disconnect logs event + context form. |
| **Wk 9–10** | Interviewer notes, AI draft + manual publish, 1+1 retry (`REQ-07`, `REQ-10`) | **Backend Engineer** & **Frontend Engineer** | Rubric from **Interviewer & College Ops Lead** & **ATS & Metrics Lead** | Unsuccessful 1st attempt unlocks 1 free retry; published report visible to student. |
| **Wk 9–10** | Admin portal (issues, interrupted sessions, reconciliation) | **Frontend Engineer** & **Backend Engineer** | Event & payment logs | Admin can inspect `connection_lost` context and restore an attempt. |
| **Wk 11** | Full End-to-End QA & 10-case Test Matrix execution | **QA & Release Lead** | All portals deployed to staging | All 10 test cases below pass with zero P0/P1 bugs. |
| **Wk 12** | Release readiness sign-off & 50–100 student cohort launch | **Architecture Reviewer**, **Product Lead**, **Interviewer & College Ops Lead** | QA sign-off from **QA & Release Lead** | Production deployed on Vercel/Render; first college cohort invited. |

---

## 4. Test Matrix (Tied to Requirement IDs)

**Owner:** QA & Release Lead (with test data from ATS & Metrics Lead).

| # | Scenario | Req ID | Test Steps | Expected Result |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Student with no work experience** | `REQ-03` | Priya (final-year student, 0 jobs, 2 projects) runs ATS + JD scan. | Score labeled "estimate"; no fake job experience suggested; projects highlighted. |
| **2** | **Unreadable CV** | `REQ-03` | Upload a scanned image-only PDF or corrupted file. | Clear error shown (*"Could not read text from this PDF"*); student prompted to start from scratch or upload text PDF; allowance preserved. |
| **3** | **Failed export** | `REQ-02` | Simulate PDF generator timeout during the student's first export. | Error message shown; `free_exports_remaining` remains `1`. |
| **4** | **Repeated downloads** | `REQ-02` | Student exports their 1st résumé, edits a typo, and exports again. | Second download succeeds for ₹0 without requiring payment (`DEC-04`). |
| **5** | **Two students choosing one slot** | `REQ-04` | Student A and Student B click "Book" on 5:00 PM IST simultaneously. | Only 1 booking succeeds; the other sees *"Slot no longer available"*. |
| **6** | **Duplicate payment events** | `REQ-05` | Replay the same Razorpay `payment.captured` webhook payload twice. | Only 1 `orders` row marked `paid` and 1 booking/entitlement created. |
| **7** | **Interrupted call** | `REQ-09` | Drop Wi-Fi mid-interview; submit context note; inspect Admin Issues. | `connection_lost` logged (no cheating score); Admin sees note and can restore attempt. |
| **8** | **Failed AI draft** | `REQ-10` | Block Gemini API key; interviewer clicks "Draft Feedback." | Graceful fallback notice; interviewer writes/edits notes manually and publishes report. |
| **9** | **Included retry** | `REQ-07` | Mark student's 1st attempt `unsuccessful`; book retry; mark retry `unsuccessful`. | 1st retry books for ₹0; after 2nd `unsuccessful`, booking requires new payment/seat. |
| **10** | **College accessing another cohort** | `REQ-06`, `REQ-01` | College A coordinator calls `/api/college/cohorts` with College B's ID. | Backend returns `403 Forbidden`; zero College B data leaked. |
