# RoleFizz

**RoleFizz** is a web-first career preparation platform for students in India (initial target: **50–100 students/month**). Every student gets **one free ATS-friendly résumé** (upload or build from scratch, review honest readability and job-description checks, and export a readable PDF) and can book a **live human practice interview** in IST (paid in INR via Razorpay or via a college-sponsored seat) with a human-reviewed feedback report and improvement plan.

> **Repository Status:** Documentation & Architecture Handoff (no application code committed yet).

---

## Start Here: Reading Order for the Team

| Order | Document | What It Covers | Who Should Read First |
| :--- | :--- | :--- | :--- |
| **1** | [01-product-requirements.md](./docs/rolefizz/01-product-requirements.md) | Student problem, free vs. paid offer, launch rules (`REQ-01`–`REQ-10`), metrics, and open decisions (`DEC-01`–`DEC-04`) | **Everyone** (Product, Engineering, QA, College Ops) |
| **2** | [02-portals-and-workflows.md](./docs/rolefizz/02-portals-and-workflows.md) | Public pages, all 4 portals (Student, Interviewer, Admin, College), branching flows, and edge-case UI states | **Frontend Engineer**, **Product Lead**, **College Ops**, **QA** |
| **3** | [03-technical-architecture.md](./docs/rolefizz/03-technical-architecture.md) | System diagram, proposed monorepo layout, API-to-DB mapping, concurrency guards, AI fallback, and hosting plan | **Backend Engineer**, **Frontend Engineer**, **Architecture Reviewer** |
| **4** | [04-delivery-and-testing.md](./docs/rolefizz/04-delivery-and-testing.md) | Role-based ownership, Nov 29 prototype milestone, 12-week delivery plan, and 10-case QA test matrix | **QA & Release Lead**, **All Engineers**, **Product Lead** |

---

## Platform Overview

* **Four Portals:** **Student**, **Interviewer**, **Admin**, and **College** (plus Public landing and sign-in pages).
* **Planned Tech Stack:**
  * **Frontend:** Next.js (planned host: Vercel)
  * **Backend:** FastAPI (planned host: Render)
  * **Auth, Database & Private CV Storage:** Supabase (Auth, Postgres with Row-Level Security, Private Storage)
  * **Payments:** Razorpay (INR checkout & idempotent webhooks)
  * **Proposed Providers:** Daily (embedded live video, recording **off**) and Gemini (grounded résumé edits & feedback drafts)

## Proposed Repository Layout

```text
├── README.md                     # This overview
├── docs/rolefizz/                # PRD, portals, architecture, delivery & QA plan
├── apps/web/                     # (Planned) Next.js frontend
└── services/api/                 # (Planned) FastAPI backend
```

## Key Milestones

1. **Prototype Milestone (29 Nov 2026):** Live sign-in, private CV upload, basic ATS scan, readable PDF export (preserving free allowance on failed export), Razorpay Test Mode, and clearly labeled sample booking/feedback screens.
2. **12-Week Launch:** Full 4-portal release supporting 50–100 students/month with live human interviews, college cohorts, and human-reviewed feedback.
