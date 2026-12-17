---
document_id: RISK-NVA-01
title: "Nova Sprint 01 Risk and Dependency Report"
team: Nova
sprint: Sprint 01
date: 2026-09-20
document_type: risk
provenance: synthetic_csv_grounded
---
# Nova Sprint 01 Risk and Dependency Report

## Record

Synthetic narrative: observations, root-cause hypotheses, and actions below are realistic illustrative context derived from CSV delivery signals; they are not recorded team statements.

## Exposure snapshot

- 8 work item(s) are marked with a non-None dependency; dependency categories: External API: 1, Infrastructure: 4, Other squad: 1, Vendor: 2.
- 8 item(s) were blocked for 19 cumulative day(s); 3 item(s) are marked as spillover.
- Dependency references: PLAT-1229 (Implement integration adapter), PLAT-1231 (Simplify API monitoring), PLAT-1232 (Enable integration adapter), PLAT-1233 (Refactor deployment pipeline), PLAT-1234 (Enable integration adapter).

## Risk narrative

Synthetic assessment: the material risk is a constraint reaching the team after work has started, producing an integration wait, a coordination delay, or late test feedback. This affects platform reliability and integration modernisation and can make integration adapter, deployment pipeline, API monitoring, service reliability, observability difficult to complete within a two-week sprint. The CSV supports the presence of flags and durations; it does not establish cause-and-effect.

## Controls and owners

1. In refinement, record dependency type, named contact, expected response date, fallback, and the work-item ID.
2. Before start, verify access, API contract, environment, or vendor readiness for PLAT-1229 (Implement integration adapter), PLAT-1231 (Simplify API monitoring).
3. At the daily flow review, escalate any blocked item before it accumulates another blocked day; the delivery lead owns escalation and the engineer owns technical evidence.

## Watch indicators

Monitor blocked days, number of flagged dependencies, spillover count, and defect-severity items together. A reduction in one metric that shifts work into unrecorded review queues should not be treated as improvement.
