# PROJECT VISION

## Offline-First Gamified Mathematics Utility SaaS

**Document status:** Phase 0 — Product Discovery (Approved)
**Last updated:** 2026-12-08

---

## 1. Product Summary

An offline-first, gamified mathematics utility platform that improves users'
calculation speed, accuracy, problem-solving skills and confidence through
structured learning, practice, challenges and gamification.

This is a **mathematics-only** platform. It will not become a general
competitive-examination marketplace or cover unrelated subjects.

## 2. Target Audience

**Primary:** Competitive exam aspirants (SSC, Bank, Railway and similar).

**Secondary (usable by everyone):** School and college students, general
mathematics learners, mental-calculation enthusiasts, brain-training users.

**Implication:** UX prioritises speed and accuracy — minimal taps, fast
feedback, timer-based drills. Content prioritises calculation-speed topics
(tables, squares/cubes, Vedic tricks, percentage shortcuts). The product is
"exam-friendly", not "exam-only", so secondary audiences are never excluded
by branding or scope.

## 3. Core Loop (Approved)

A hybrid of two modes sharing one attempt/reward pipeline:

1. **Level-based progression** — structured, game-like learning backbone.
2. **Free practice + timed sprints** — direct jump to any downloaded/unlocked
   topic for speed work.

Rules:
- Levels are the primary backbone; free practice is secondary.
- Free practice works on any downloaded/unlocked topic.
- Free practice attempts flow through the **same** backend attempt and
  reward pipeline as level attempts (single fraud surface).

## 4. Platform Coverage

One Flutter codebase: Android, iOS, Flutter Web. Responsive layouts for
mobile, tablet and desktop.

**Launch sequence (approved):**
- v1.0: Android (Play Store) + Flutter Web
- v1.x: iOS (after Apple Developer account and Mac build availability)

Codebase is platform-complete from day one; only release validation is
sequenced.

## 5. Monetization (Approved — Phased)

| Phase | Revenue engine |
|---|---|
| MVP (v1.0) | Ads: banner + session-boundary interstitials, frequency-capped |
| v1.x | Subscriptions: "ad-free + premium" conversion hook (Play Billing / StoreKit) |
| v2.x | Digital products (formula PDFs, Vedic guides, question packs) |

Rules:
- No interstitials in the middle of practice sessions — only at session
  boundaries (e.g. after level completion).
- Rewarded ad rewards are **server-verified only**; client callbacks are
  never trusted.
- Basic offline practice never requires ads.
- Payment verification always happens on the backend.

## 6. Multi-Tenancy (Approved — Sequenced)

- **Schema-level tenant scoping from day one:** `organization_id` and a
  permission model designed in Phase 2 (database design).
- **Org-facing features later:** org dashboard, teacher roles, org billing
  ship in Phase 17 — not in MVP.
- The public student platform is the first (platform-managed) tenant.
- Result: no painful data migration later, MVP scope unchanged.

## 7. MVP Scope (Lean — Approved)

**In v1.0:**
- Authentication (email/password, Google, Apple where platform permits)
- Offline content download and offline practice
- Levels + free practice (hybrid core loop)
- XP, coins, badges (basic gamification)
- Basic leaderboard
- Ads (as per monetization plan)
- CMS-lite (landing page, basic dynamic content)
- Admin SaaS foundation (users, content, levels, gamification config)

**Deferred (post-launch):**
- Subscriptions and digital products
- Push notifications
- Full public website CMS + blog
- Organization/tenant SaaS features
- Advanced analytics and reporting
- Store listing management
- iOS release

## 8. Non-Negotiable Principles

1. Mathematics is the only core learning subject.
2. One Flutter codebase, one FastAPI backend.
3. PostgreSQL is the primary database; Redis for cache/temp/background only.
4. Offline-first is mandatory — downloaded content works offline; progress
   survives restarts; sync prevents duplicate attempts/rewards.
5. Backend is authoritative for rewards and unlock validation.
6. Normal content and monetization settings are admin-managed — no
   hardcoded questions, rewards, pricing or unlock rules in Flutter.
7. Multi-tenant isolation is mandatory (schema-level from Phase 2).
8. No fake integrations, no unapproved architecture changes, no phase
   skipping, no coding before discovery and architecture approval.
9. Modular monolith first — no premature microservices.
10. Economical to operate without sacrificing essential security.

## 9. Honest Maintenance Note

The platform is designed for low day-to-day maintenance through the Admin
SaaS, but **zero maintenance is not promised**. New features, security
updates, OS changes, third-party API changes, infrastructure upgrades and
app-store policy changes will still require technical work.
