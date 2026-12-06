<div align="center">

# RoleFizz

**Web-First Career Preparation & Live Practice Interview Platform**

[![Status](https://img.shields.io/badge/Stage-12--Week%20Build-0f766e?style=flat-square)](#key-milestones)
[![Frontend](https://img.shields.io/badge/Frontend-Next.js%20%7C%20Vercel-111827?style=flat-square)](#tech-stack)
[![Backend](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Render-059669?style=flat-square)](#tech-stack)
[![Data](https://img.shields.io/badge/Data-Supabase%20Postgres%20%2B%20Auth-3ecf8e?style=flat-square)](#tech-stack)
[![Payments](https://img.shields.io/badge/Payments-Razorpay%20(INR)-2563eb?style=flat-square)](#tech-stack)

*Helping college students in India go from an ATS-ready résumé to a real, human-evaluated practice interview.*

</div>

---

## What RoleFizz Delivers

RoleFizz launches with a focused cohort of **50–100 students per month** (individual students and college-sponsored cohorts):

1. **Free ATS-Friendly Résumé:** Every student gets **1 free résumé**—upload an existing CV or build from scratch, review honest Readability/Section checks separately from Job Description (JD) Match, apply grounded AI suggestions, and export a readable PDF. *(A failed export never consumes the free allowance.)*
2. **Live Human Practice Interviews (INR & IST):** Students book a 1-on-1 live interview with a human interviewer in **Indian Standard Time (IST)** via **Razorpay** or a **college-sponsored seat** (which bypasses checkout).
3. **Privacy-First & Fair Support:** Video recording is **off** in Release 1. Network or mic hiccups log timestamped technical events with student context—never automatic cheating scores.
4. **Human-Reviewed Feedback & Retry:** Interviewers verify notes (optionally drafted by AI), set the outcome, and publish the report + exercises. Under the working rule, an unsuccessful 1st attempt unlocks **1 included retry**.

---

## Documentation Hub (Start Here)

| # | Document | What It Covers | Primary Audience |
| :-: | :--- | :--- | :--- |
| **1** | **[Product Requirements (PRD)](./docs/rolefizz/01-product-requirements.md)** | Problem statement, free vs. paid model, approved rules (`REQ-01`–`REQ-10`), metrics, and open decisions (`DEC-01`–`DEC-04`) | **All Team Members** |
| **2** | **[Portals & Workflows](./docs/rolefizz/02-portals-and-workflows.md)** | Public pages + all 4 portals (Student, Interviewer, Admin, College), Mermaid flows, and edge-case UI states | **Frontend**, **Product**, **College Ops**, **QA** |
| **3** | **[Technical Architecture](./docs/rolefizz/03-technical-architecture.md)** | System diagram, API-to-DB mapping, concurrency guards, AI fallback, hosting upgrade path, and cost assumptions | **Backend**, **Frontend**, **Architecture Reviewer** |
| **4** | **[Delivery & Testing Plan](./docs/rolefizz/04-delivery-and-testing.md)** | Role ownership, 13 Dec prototype milestone, 12-week roadmap, and 10-case QA test matrix | **QA & Release**, **Engineering**, **Product** |

---

## Repository File Structure

> **Status:** Phase 0 backend foundation is implemented. See
> [`services/api/README.md`](./services/api/README.md) for local setup, the API
> contract, tests, and CI, and [`docs/adr/`](./docs/adr/) for the architecture
> decisions behind it.

```text
RollFIzz/
├── README.md                                  # Project overview, reading order & folder guide
│
├── docs/
│   └── rolefizz/
│       ├── 01-product-requirements.md         # Rules (REQ-01..REQ-10), scope, metrics & decisions
│       ├── 02-portals-and-workflows.md        # 4-portal matrix, Mermaid flows & edge-case states
│       ├── 03-technical-architecture.md       # System diagram, endpoints, DB entities & guards
│       └── 04-delivery-and-testing.md         # Role owners, 12-week plan & 10-case QA matrix
│
├── apps/
│   └── web/                                   # Next.js (App Router) — Planned host: Vercel
│       ├── app/
│       │   ├── (public)/                      # Landing page, INR pricing, sign-in
│       │   ├── student/                       # Dashboard, résumé builder, ATS, booking, room, billing, feedback
│       │   ├── interviewer/                   # Availability, assigned sessions, room, notes, publish review
│       │   ├── admin/                         # Role management, bookings, payments, interrupted sessions, colleges
│       │   └── college/                       # Cohorts, student invites, sponsored seats, attendance & progress
│       ├── components/                        # Shared UI, device check widget, PDF preview
│       └── lib/                               # API client, Supabase Auth helper, IST date formatter
│
├── services/
│   └── api/                                   # FastAPI backend — Planned host: Render
│       ├── app/
│       │   ├── core/                          # JWT verification, role guards (REQ-01), config
│       │   ├── routers/                       # resumes, bookings, payments, interviews, colleges, admin
│       │   ├── services/                      # ATS scanner, PDF exporter, Razorpay, Daily, Gemini
│       │   └── db/                            # Postgres models & transaction helpers
│       └── tests/                             # Pytest suite mapped 1-to-1 to REQ-01..REQ-10
│
└── supabase/
    └── migrations/                            # SQL schema, RLS policies & concurrency indexes
```

### Where Each Role Works

| Role | Primary Folders | First Deliverable |
| :--- | :--- | :--- |
| **Frontend Engineer** | `apps/web/app/`, `apps/web/components/`, `apps/web/lib/` | Sign-in routing, CV upload UI, ATS review, PDF download |
| **Backend Engineer** | `services/api/app/`, `supabase/migrations/` | Auth JWT guard, private storage upload, basic scan, PDF export |
| **ATS & Metrics Lead** | `docs/rolefizz/` & `services/api/tests/` | Sample CVs (including no-work-experience) & expected findings |
| **QA & Release Lead** | `docs/rolefizz/04-delivery-and-testing.md` & `services/api/tests/` | End-to-end verification of the 10-case Test Matrix |

---

## Tech Stack

```mermaid
flowchart LR
    Web["Next.js (Vercel)"] --> API["FastAPI (Render)"]
    API --> SB["Supabase\nAuth · Postgres (RLS) · Private Storage"]
    API --> RP["Razorpay\nINR Checkout · Webhooks"]
    API --> Daily["Daily (Proposed)\nLive Video · Recording OFF"]
    API --> Gemini["Gemini (Proposed)\nGrounded Edits · Feedback Drafts"]
```

---

## Key Milestones

| Milestone | Target | What Must Work |
| :--- | :--- | :--- |
| **Prototype** | **Before 13 Dec 2026** | Live sign-in, private CV upload, basic ATS scan, readable PDF export (allowance preserved on failure), Razorpay **Test Mode**, and clearly labeled sample booking/feedback screens. |
| **12-Week Launch** | **Week 12** | All 4 portals live for **50–100 students/month**, concurrent-safe IST slot booking, idempotent Razorpay payments, college cohorts, Daily video room (recording off), and 1+1 retry flow. |
