---
document_id: RISK-NVA-06
title: "Nova Sprint 06 Risk and Dependency Report"
team: Nova
sprint: Sprint 06
date: 2026-11-29
document_type: risk
provenance: synthetic_csv_grounded
---
# Nova Sprint 06 Risk and Dependency Report

## Record

Synthetic narrative: observations, root-cause hypotheses, and actions below are realistic illustrative context derived from CSV delivery signals; they are not recorded team statements.

## Exposure snapshot

- 5 work item(s) are marked with a non-None dependency; dependency categories: External API: 2, Infrastructure: 1, Other squad: 1, Vendor: 1.
- 5 item(s) were blocked for 17 cumulative day(s); 7 item(s) are marked as spillover.
- Dependency references: PLAT-1317 (Refactor service caching), PLAT-1324 (Correct integration adapter), PLAT-1332 (Simplify integration adapter), PLAT-1333 (Upgrade service caching), PLAT-1336 (Resolve integration adapter).

## Risk narrative

Synthetic assessment: the material risk is a constraint reaching the team after work has started, producing an integration wait, a coordination delay, or late test feedback. This affects platform reliability and integration modernisation and can make integration adapter, deployment pipeline, API monitoring, service reliability, observability difficult to complete within a two-week sprint. The CSV supports the presence of flags and durations; it does not establish cause-and-effect.

## Controls and owners

1. In refinement, record dependency type, named contact, expected response date, fallback, and the work-item ID.
2. Before start, verify access, API contract, environment, or vendor readiness for PLAT-1317 (Refactor service caching), PLAT-1324 (Correct integration adapter).
3. At the daily flow review, escalate any blocked item before it accumulates another blocked day; the delivery lead owns escalation and the engineer owns technical evidence.

## Watch indicators

Monitor blocked days, number of flagged dependencies, spillover count, and defect-severity items together. A reduction in one metric that shifts work into unrecorded review queues should not be treated as improvement.
