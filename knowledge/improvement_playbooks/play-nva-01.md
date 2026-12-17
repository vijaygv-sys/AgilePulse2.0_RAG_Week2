---
document_id: PLAY-NVA-01
title: "Nova Agile Improvement Playbook"
team: Nova
sprint: null
date: 2026-12-02
document_type: playbook
provenance: synthetic_csv_grounded
---
# Nova Agile Improvement Playbook

## Record

Synthetic narrative: observations, root-cause hypotheses, and actions below are realistic illustrative context derived from CSV delivery signals; they are not recorded team statements.

## Trigger

Use this playbook when dependency friction, blocked flow, review congestion, quality rework, or spillover threatens sprint delivery for platform reliability and integration modernisation. The largest recorded blocked-day total for this team is 20 in Sprint 05; this is a data fact, while the response guidance is synthetic.

## Diagnose the constraint

1. Identify the affected work-item IDs, dependency category, blocked duration, and current workflow state.
2. Separate a technical defect from an external wait, environment problem, vendor/API uncertainty, or cross-squad decision.
3. Check whether scope, acceptance criteria, test evidence, and release readiness are sufficiently explicit.

## Intervene within one day

- Create a short dependency contract: owner, consumer, expected artifact, date, escalation route, and fallback.
- Pair on the smallest verifiable slice for integration adapter, deployment pipeline, API monitoring, service reliability, observability; avoid starting a second large item to mask a blocked first item.
- Add focused tests or observability evidence where rework or defect severity is present.

## Inspect and adapt

Review blocked days, spillover, completed story points, dependency count, and defect-severity items at the retrospective. Keep the intervention only if it improves flow without moving delay into an invisible queue. Cite issue IDs and sprint names so future RAG searches can connect the lesson to delivery evidence.
