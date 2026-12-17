---
document_id: RISK-NVA-02
title: "Nova Sprint 02 Risk and Dependency Report"
team: Nova
sprint: Sprint 02
date: 2026-10-04
document_type: risk
provenance: synthetic_csv_grounded
---
# Nova Sprint 02 Risk and Dependency Report

## Record

Synthetic narrative: observations, root-cause hypotheses, and actions below are realistic illustrative context derived from CSV delivery signals; they are not recorded team statements.

## Exposure snapshot

- 7 work item(s) are marked with a non-None dependency; dependency categories: Infrastructure: 2, Other squad: 2, Vendor: 3.
- 7 item(s) were blocked for 15 cumulative day(s); 5 item(s) are marked as spillover.
- Dependency references: PLAT-1247 (Fix logging infrastructure), PLAT-1249 (Refactor API monitoring), PLAT-1251 (Upgrade database migration), PLAT-1255 (Enable logging infrastructure), PLAT-1257 (Simplify integration adapter).

## Risk narrative

Synthetic assessment: the material risk is a constraint reaching the team after work has started, producing an integration wait, a coordination delay, or late test feedback. This affects platform reliability and integration modernisation and can make integration adapter, deployment pipeline, API monitoring, service reliability, observability difficult to complete within a two-week sprint. The CSV supports the presence of flags and durations; it does not establish cause-and-effect.

## Controls and owners

1. In refinement, record dependency type, named contact, expected response date, fallback, and the work-item ID.
2. Before start, verify access, API contract, environment, or vendor readiness for PLAT-1247 (Fix logging infrastructure), PLAT-1249 (Refactor API monitoring).
3. At the daily flow review, escalate any blocked item before it accumulates another blocked day; the delivery lead owns escalation and the engineer owns technical evidence.

## Watch indicators

Monitor blocked days, number of flagged dependencies, spillover count, and defect-severity items together. A reduction in one metric that shifts work into unrecorded review queues should not be treated as improvement.
