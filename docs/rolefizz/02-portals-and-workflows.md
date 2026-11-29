# RoleFizz Portals and Workflows

**Status:** Draft for 12-week launch | **Source:** Aligned with the RoleFizz Platform Architecture diagram and [01-product-requirements.md](./01-product-requirements.md)  
**Related Docs:** [01-product-requirements.md](./01-product-requirements.md) | [03-technical-architecture.md](./03-technical-architecture.md) | [04-delivery-and-testing.md](./04-delivery-and-testing.md)

---

## 1. Public Pages & Four Portals

RoleFizz has public marketing/sign-in pages and **four role-based portals**: **Student**, **Interviewer**, **Admin**, and **College**. Every page enforces `REQ-01` (role-based access).

| Role | Page | Main Action | Information Shown | Permission Boundary |
| :--- | :--- | :--- | :--- | :--- |
| **Public** | Landing & Pricing | Learn about RoleFizz; click Sign In | Free résumé offer, live human interview overview, INR pricing (when finalized per `DEC-03`) | Anyone on the internet; no student/user data exposed. |
| **Public** | Sign-In / Sign-Up | Authenticate via Supabase Auth | Email/password or magic-link login; college invite code entry | Unauthenticated; routes user to their role portal after sign-in. |
| **Student** | Dashboard & Profile | View next step; update degree/target role | Priya's current status (résumé state, upcoming booking in IST, retry status), profile details | Own student record only (`user_id = auth.uid()`). |
| **Student** | Résumé Builder | Create from scratch or upload CV; edit text; export PDF | Structured sections (Contact, Education, Skills, Projects), editable text, free export allowance (`REQ-02`) | Own résumé versions only. |
| **Student** | ATS Review (ATS Findings) | Paste a Job Description (JD); run scan; apply grounded edits | Separate Readability/Section findings vs. JD Match findings, estimated score, AI suggestions (`REQ-03`) | Own résumé and scan results only. |
| **Student** | Booking & Retry Status | Pick an IST slot; apply college seat or pay; book retry | Available interviewer slots in IST, package/retry eligibility (`REQ-07`), sponsored seat status (`REQ-06`) | Can only book for self; cannot view other students' bookings. |
| **Student** | Device Check | Test camera, mic, and internet before joining | Pass/fail check for browser mic/cam permissions and network latency | Own browser session only. |
| **Student** | Interview Room | Join live human interview; submit interruption context | Embedded video call (recording off, `REQ-08`), timer, "Report technical issue" button (`REQ-09`) | Only the student assigned to that active booking. |
| **Student** | Billing | Pay via Razorpay; view receipts | Order status (`pending`, `paid`, `failed`), INR receipt, sponsored seat indicator (`REQ-05`) | Own orders and receipts only. |
| **Student** | Feedback & Improvement Plan | Read published report; follow practice exercises | Interviewer outcome (`successful` / `unsuccessful`), strengths, gaps, specific exercises (`REQ-10`) | Only visible once interviewer clicks **Publish**. |
| **Student** | *Compare Attempts (Later)* | *Future feature — out of scope for Release 1* | *Placeholder/disabled in Release 1* | *Not built in 12-week launch.* |
| **Interviewer** | Availability | Set open time slots in IST | Weekly calendar of available slots, booked vs. open status (`REQ-04`) | Own interviewer schedule only. |
| **Interviewer** | Assigned Sessions & Selected Résumé | Review upcoming interviews; read student's CV | Student name, target role (e.g., Priya — Junior Developer), selected résumé PDF/text, slot time in IST | Only sessions assigned to this interviewer. |
| **Interviewer** | Interview Room | Conduct live interview; take private notes | Embedded video call (recording off, `REQ-08`), live private notes box | Only the assigned interviewer for that booking. |
| **Interviewer** | Notes & Scorecard | Complete structured rubric after the call | Private notes, rubric scores, technical event log (`REQ-09`), "Draft with AI" button | Only for sessions they conducted. |
| **Interviewer** | Reports Awaiting Review & Publish | Edit AI draft; set outcome; publish report | Draft feedback, exercises, outcome selector (`successful` / `unsuccessful`), **Publish** button (`REQ-10`) | Cannot alter payment or college data; can only publish own assigned reports. |
| **Admin** | Team & Access (Role Management) | Assign or update user roles | List of users, current roles (`student`, `interviewer`, `admin`, `college`), invite controls (`REQ-01`) | `admin` role only. |
| **Admin** | Bookings & Refunds | View all bookings; trigger manual refund or reschedule | All bookings in IST, payment status, refund action (`DEC-03`) | `admin` role only. |
| **Admin** | Payments & Receipts (Reconciliation) | Verify Razorpay orders vs. webhook events | Order ID, Razorpay Payment ID, webhook state, duplicate-event audit (`REQ-05`) | `admin` role only. |
| **Admin** | Interrupted Sessions & Issues Needing Action | Review technical events; restore attempt if valid | Technical event logs (`connection_lost`, `mic_muted`), student context note, "Restore Attempt" action (`REQ-09`) | `admin` role only. |
| **Admin** | Colleges & Reports (Seat Allocations) | Create colleges/cohorts; allocate sponsored seats | College list, cohort seat quotas, used vs. remaining seats (`REQ-06`) | `admin` role only. |
| **College** | Cohorts & Student Invitations | Create/view batch; send or manage student invites | Cohort name (e.g., "Class of 2027"), invited emails/codes, join status (`REQ-06`) | Own college's cohorts only (`college_id` scoped). |
| **College** | Sponsored Seats | Track seat usage for the cohort | Total allocated seats, claimed seats, remaining seats | Own college only. |
| **College** | Attendance & Reminders | View interview attendance; send reminders | Aggregate/cohort attendance status (scheduled, attended, missed) | Own college only; no private interview notes. |
| **College** | Cohort Progress | Track overall readiness of sponsored students | Aggregate résumé completion, interviews completed, retry usage | Own college only; no cross-college visibility (`REQ-06`). |

---

## 2. Key Branching Workflows

### Flow 1: Sign-In and Role Routing (`REQ-01`)
```mermaid
flowchart TD
    A[User signs in via Supabase Auth] --> B[FastAPI checks user role in Postgres]
    B --> C{Role?}
    C -->|student| D[Student Dashboard]
    C -->|interviewer| E[Interviewer Assigned Sessions]
    C -->|admin| F[Admin Issues & Operations]
    C -->|college| G[College Cohort Dashboard]
    C -->|no role / invalid| H[Show access error & contact support]
```

### Flow 2: Free Résumé Export (`REQ-02`, `REQ-03`)
```mermaid
flowchart TD
    A[Priya uploads CV or starts from scratch] --> B[Text extracted & editable in Builder]
    B --> C[Run Readability & JD Match checks]
    C --> D[Click Export PDF]
    D --> E{Allowance > 0 or same résumé repeat?}
    E -->|No| F[Show upgrade / limit message]
    E -->|Yes| G[FastAPI generates PDF]
    G --> H{Export succeeded?}
    H -->|Yes| I[Deliver PDF; mark 1st résumé exported]
    H -->|No| J[Show error; preserve free allowance]
```

### Flow 3: Paid vs. Sponsored Booking (`REQ-04`, `REQ-05`, `REQ-06`)
```mermaid
flowchart TD
    A[Priya selects 5:00 PM IST slot] --> B{Valid college seat?}
    B -->|Yes| C[Bypass Razorpay; reserve slot & consume seat]
    B -->|No| D[Create pending order & open Razorpay Checkout]
    D --> E{Payment captured & verified?}
    E -->|Yes| F[Confirm booking & lock slot]
    E -->|Pending| G[Hold slot briefly; show Payment Pending]
    E -->|Failed / Expired| H[Release slot; show Retry Payment]
```

### Flow 4: Interview Outcome with Retry (`REQ-07`, `REQ-10`)
```mermaid
flowchart TD
    A[Interview ends] --> B[Interviewer reviews notes & optional AI draft]
    B --> C[Interviewer sets outcome & clicks Publish]
    C --> D{Outcome?}
    D -->|successful| E[Student sees report; cycle complete]
    D -->|unsuccessful| F{Was this 1st attempt?}
    F -->|Yes| G[Unlock 1 included retry for ₹0]
    F -->|No - already retry| H[Require new purchase or sponsored seat]
```

---

## 3. Edge-Case States: What the Student Sees

| Situation | What Happens in the System | What the Student Sees in the Student Portal |
| :--- | :--- | :--- |
| **Payment is pending** | Razorpay checkout was started, but `payment.captured` webhook hasn't arrived yet. | On **Billing** & **Booking**: *"Payment processing — we are confirming your ₹ payment with Razorpay. Your slot is held for 10 minutes. Do not pay again yet."* |
| **Paid slot expires** | The student's held slot timed out before payment completed, or the student missed the slot window (`DEC-03`). | On **Booking**: *"This slot hold expired before confirmation. No booking was created. If money was deducted, it will be reconciled under Billing."* |
| **Connection drops** | Daily reports a disconnect (`REQ-09`); a `connection_lost` technical event is logged with timestamp. | In **Interview Room**: *"Connection lost — trying to reconnect."* Plus a simple form: *"Tell us what happened (e.g., Wi-Fi dropped)"* which sends context to Support/Admin. |
| **Feedback is awaiting review** | Interview finished; interviewer or Gemini draft is not yet published (`REQ-10`). | On **Feedback & Improvement Plan**: *"Interview completed! Your interviewer is reviewing your notes and preparing your feedback report (target: within 48 hours)."* |

