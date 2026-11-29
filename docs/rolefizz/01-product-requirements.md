# RoleFizz Product Requirements Document (PRD)

**Status:** Draft for 12-week launch | **Target Audience:** Product, Engineering, QA, and College Operations  
**Related Docs:** [02-portals-and-workflows.md](./02-portals-and-workflows.md) | [03-technical-architecture.md](./03-technical-architecture.md) | [04-delivery-and-testing.md](./04-delivery-and-testing.md)

---

## 1. Plain-English Overview

RoleFizz is a web-first career preparation platform for students in India. It starts with a focused cohort of **50–100 students per month**.

### Running Example: Priya
Across all four documents, we follow **Priya**, a **final-year undergraduate student** in India preparing for a **junior developer interview**. Priya has built two college projects, has no formal industry work experience, and wants to know if her résumé will pass recruiter screening and how she will perform in a real technical interview.

### The Problem
1. **Students** like Priya often apply to jobs with poorly formatted CVs (Curriculum Vitae / résumés) that automated hiring software rejects before a human ever reads them. They also rarely get realistic, honest practice with a real interviewer before facing an actual company.
2. **Colleges** want higher placement rates for their graduating batches, but placement cells lack the time and specialist interviewers to give every student structured résumé reviews and 1-on-1 mock interviews.

### Why the Model Works
* **Free Offer (Lead & Value):** Every student gets **one free ATS-friendly résumé** (*ATS = Applicant Tracking System*, software employers use to scan and filter CVs). Priya can start from scratch or upload an existing CV, fix any text extraction errors, review clear suggestions, and download a clean, readable PDF.
* **Why a Student Pays:** Once Priya's résumé is ready, she wants real human validation. She pays in **INR (Indian Rupees)** for a **live practice interview** with a real human interviewer inside RoleFizz, followed by a reviewed report and specific practice exercises.
* **Why a College Sponsors Seats:** A college can buy or sponsor seats for a **cohort** (a specific batch of students, such as "Class of 2027"). Sponsored students bypass individual payment, and the college sees aggregate attendance and progress without invading individual interview privacy.

### What a Successful First Release Delivers
A working, reliable web application where:
1. A student signs in, builds or uploads one résumé, reviews honest ATS and job-description checks, and downloads a readable PDF.
2. A student books a live human interview (by paying via Razorpay or using a college-sponsored seat) in **IST (Indian Standard Time)**.
3. The student and interviewer meet in an embedded video room inside RoleFizz (with video recording turned **off**), and the interviewer publishes a reviewed feedback report and improvement plan.
4. An unsuccessful first attempt unlocks **one included retry** under the working package rule.

---

## 2. Scope: Approved vs. Proposed vs. Future

> **Note:** No application code exists in this repository yet. Proposed folder paths and provider choices below are architectural proposals, not evidence of completed features.

| Category | Item | Status | Notes |
| :--- | :--- | :--- | :--- |
| **Platform** | Web-first application (Next.js + FastAPI + Supabase) | **Approved** | Desktop and mobile-web browsers; no native app at launch. |
| **Free Résumé** | 1 free ATS-friendly résumé (upload or build from scratch) + PDF export | **Approved** | Failed exports must not consume the free allowance. |
| **Free Résumé Edits** | Free edits and repeat PDF downloads of that same 1st résumé | **Proposed** | Recommended working policy; confirm before launch. |
| **Paid Interview** | Live human interview inside RoleFizz + reviewed report + exercises | **Approved** | Video recording is **off** for release 1. |
| **Retry Policy** | 1 paid attempt + 1 included retry after an unsuccessful 1st attempt | **Working Rule** | Open decision vs. "2 compulsory rounds" (see Section 5). |
| **Payments** | INR checkout via Razorpay; college-sponsored seats bypass payment | **Approved** | Prototype uses Razorpay test mode. |
| **Video & AI Providers** | Daily (embedded video) and Gemini (text suggestions & feedback drafts) | **Proposed** | Selected for initial build; subject to prototype verification. |
| **Hosting** | Vercel (frontend) and Render (backend) | **Planned** | Upgrade path defined in [03-technical-architecture.md](./03-technical-architecture.md). |
| **Transcription** | Live interview transcription | **Optional / Open** | Awaits decision on consent, cost, and data retention. |
| **Future Backlog** | LaTeX résumé generation, native mobile app, automated job applications, employer comparisons, comparing interview attempts | **Future (Out of Scope)** | Explicitly excluded from the 12-week launch. |

---

## 3. Launch Requirements (Business Rules)

Each requirement below is defined **once** here and referenced by its ID in the other four documents.

### `REQ-01`: Role-Based Sign-In and Access
* **User Need:** Users need to sign in securely and land only on the tools meant for their role.
* **Business Rule:** Every account has one assigned role (`student`, `interviewer`, `admin`, or `college`). Access checks happen on the backend API (Application Programming Interface) and database, not just in the browser.
* **Acceptance Condition:** When Priya signs in as a `student`, she lands on the Student Dashboard and receives a `403 Forbidden` response if she requests any Interviewer, Admin, or College endpoint.

### `REQ-02`: One Free ATS-Friendly Résumé Allowance
* **User Need:** A student wants to create or fix one résumé for free without worrying about losing their chance if a download glitches.
* **Business Rule:** Each student gets **1 free résumé slot**. They may start from scratch or upload a CV, edit the extracted text, and export a readable PDF. Under the **proposed policy**, repeat edits and repeat downloads of that same résumé remain free. A **failed export** must never consume the free allowance.
* **Acceptance Condition:** Priya uploads a PDF, edits project bullets, triggers an export that fails mid-way (simulated server error), and `free_exports_remaining` remains `1`. When she retries and succeeds, she can re-download that same résumé without paying.

### `REQ-03`: Honest, Grounded Résumé Checks
* **User Need:** A student needs to know why a résumé might be rejected and how well it fits a specific job, without fake scores or invented skills.
* **Business Rule:** RoleFizz runs two separate checks:
  1. **Document Readability & Section Checks:** Formatting, readable text extraction, contact info, education, skills, and project/experience sections.
  2. **Job Description (JD) Match:** Keyword and skill overlap against a job description the student pastes.
  The RoleFizz score is explicitly labeled an **estimate**. AI suggestions must only rewrite or organize **facts the student provided**—never invent employers, degrees, or skills.
* **Acceptance Condition:** When Priya (who has no work experience) pastes a "Junior Developer" JD, the UI displays Readability/Section findings separately from JD Match findings, labels the score as an estimate, and AI suggestions only reference her listed degree and college projects.

### `REQ-04`: Live Human Interview Booking (INR & IST)
* **User Need:** A student wants to book a clear time slot with a human interviewer in their local timezone.
* **Business Rule:** All interview slots are displayed in **IST (Indian Standard Time)** and priced in **INR**. A slot can be booked by at most one student (**no double booking**).
* **Acceptance Condition:** If two students click "Book" on the same 5:00 PM IST slot simultaneously, only one booking succeeds; the second student sees a clear "Slot no longer available" message and is not charged or has their order refunded/released.

### `REQ-05`: Payment & Idempotency (Razorpay)
* **User Need:** A student needs reliable checkout without being charged twice or losing a booking if a payment notification arrives late or twice.
* **Business Rule:** Student checkout uses Razorpay. The backend verifies Razorpay's cryptographic signature and processes payment events **idempotently** (*idempotent* = processing the same payment event twice produces the exact same single booking/grant, never a duplicate).
* **Acceptance Condition:** Replaying the same Razorpay `payment.captured` webhook twice creates only **one** paid order and **one** interview entitlement for the student.

### `REQ-06`: College-Sponsored Seats & Cohort Isolation
* **User Need:** Colleges want to sponsor a batch of students and track aggregate progress without exposing one college's data to another.
* **Business Rule:** A valid sponsored seat from a college cohort **bypasses Razorpay checkout** for the student. A college user can only view cohorts, invitations, seat counts, attendance, and aggregate progress belonging to their own college.
* **Acceptance Condition:** When Priya redeems a valid invite from her college's cohort, she books the interview with ₹0 due. A college coordinator from College A receives `403 Forbidden` when requesting cohort data for College B.

### `REQ-07`: Working Retry Rule (1 Paid + 1 Included Retry)
* **User Need:** A student who fails their first practice interview needs a clear path to practice again and improve.
* **Business Rule (Working Rule):** One paid booking or redeemed sponsored seat grants **1 first attempt**. If the interviewer marks the first attempt **unsuccessful**, the system automatically unlocks **1 included retry** at no extra charge. If the retry is also marked unsuccessful, a **new purchase or new sponsored seat** is required. *(See Open Decision `DEC-01` below.)*
* **Acceptance Condition:** After Priya's first attempt is published as `unsuccessful`, her Retry Status changes to `1 retry available` and she can book a second slot for ₹0. If that retry is also marked `unsuccessful`, the booking page requires a new payment or seat.

### `REQ-08`: Privacy-First Interview Room (No Video Recording)
* **User Need:** Students and interviewers need a safe, low-anxiety space for practice interviews without heavy surveillance.
* **Business Rule:** Video recording is **off** for the first release. Interviewers take structured notes during the session. Live transcription is **off** by default until the team resolves `DEC-02`.
* **Acceptance Condition:** Starting an interview room session in Daily (proposed) does not create or store any video recording file.

### `REQ-09`: Technical Events & Interrupted Sessions (No Auto-Cheating Scores)
* **User Need:** Real-world internet drops or muted mics happen; students need a fair way to explain issues rather than being automatically penalized.
* **Business Rule:** A hidden browser tab, lost connection, or muted microphone may log a **technical event** with a timestamp. RoleFizz **must not** compute automatic cheating scores from gaze, background noise, or tab switches, and **must not** promise browser-extension detection. Students can submit brief context for an interruption, and Admin/Support reviews interrupted sessions to decide whether to restore an attempt.
* **Acceptance Condition:** If the student's Wi-Fi drops for 3 minutes during the interview, a `connection_lost` event is logged, no cheating score is shown anywhere, the student sees a form to explain what happened, and Admin can view the session under "Interrupted Sessions" and mark it for reschedule if valid.

### `REQ-10`: Human-Reviewed Feedback & Exercises
* **User Need:** A student wants actionable, trustworthy feedback—not raw, unchecked AI output.
* **Business Rule:** AI (Gemini, proposed) may draft feedback and exercises from the interviewer's notes and scorecard, **but only the human interviewer** can verify the evidence, set the outcome (`successful` / `unsuccessful`), and publish the report. If AI drafting fails, the interviewer can write and publish the report manually.
* **Acceptance Condition:** The student cannot see any feedback report while its state is `awaiting_review`. Once the interviewer edits the draft, sets the outcome, and clicks "Publish," the student sees the report and exercises on their Feedback page.

---

## 4. Launch Success Metrics (Proposals)

All numeric targets below are **proposals** for the 50–100 students/month launch phase and should be confirmed by the Product Lead and ATS & Metrics Lead.

| Metric | Definition | Proposed Launch Target |
| :--- | :--- | :--- |
| **Completed Free Exports** | Students who upload/build a résumé and successfully download their PDF | ≥ 60% of signed-up students *(Proposed)* |
| **Paid / Sponsored Bookings** | Confirmed interview bookings (Razorpay paid + valid sponsored seats) | 50–100 bookings/month *(Target volume)* |
| **Completed Interviews** | Scheduled interviews that finish without unresolved technical drop | ≥ 85% of confirmed bookings *(Proposed)* |
| **Feedback Turnaround** | Time from interview end to interviewer publishing the reviewed report | ≤ 48 hours *(Proposed)* |
| **Retry Use** | Eligible students (unsuccessful 1st attempt) who book their included retry | ≥ 70% within 14 days *(Proposed)* |

---

## 5. Open Decisions Log

| ID | Topic | Unclear Rule / Conflict | Working Assumption | Who Decides | What It Affects |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DEC-01` | **Interview Package Structure** | Working rule is **1 paid attempt + 1 included retry**; earlier discussions mentioned **2 compulsory rounds**. | Use **1 paid attempt + 1 included retry** across all builds and demos. | **Architecture Reviewer & Product Lead** (before production billing) | Pricing page copy, `entitlements` table, retry booking logic, Razorpay order value. |
| `DEC-02` | **Live Transcription** | Whether to enable live audio-to-text transcription in the interview room. | Keep transcription **off** in Release 1; rely on interviewer notes. | **Product Lead, Architecture Reviewer & Backend Engineer** | Consent UI, Daily/transcription cost, data retention policy, AI draft inputs. |
| `DEC-03` | **INR Pricing & Commercial Terms** | Final selling price per student, college bulk pricing, cancellation window, and no-show policy. | Use placeholder INR price in Razorpay test mode; Admin handles manual refunds/reschedules. | **Commercial & Sponsor Approver & Product Strategy Advisor** (with Product Lead) | Razorpay checkout amount, refund rules, slot release timing. |
| `DEC-04` | **Repeat Free Downloads** | Whether edits and repeat PDF downloads of the 1st résumé stay free forever. | Allow free edits and repeat downloads of the **same** 1st résumé. | **Product Lead & Product Strategy Advisor** | `export_allowances` counter logic and Student UI messaging. |
