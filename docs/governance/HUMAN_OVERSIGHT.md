# Human oversight

## Definition
chemprop-lite uses **human-in-the-loop (HITL)** review for high-risk predictions and **human-on-the-loop (HOTL)** monitoring for low-risk ones.

- **Who supervises:** the reviewers are the Lead Medicinal Chemist and the senior chemists who hold a reviewer key. The ML Platform Lead monitors the oversight metrics.
- **Scope:** every prediction served by the API.
- **Objectives:** to stop an uncertain estimate from driving a lab decision on its own, to catch model degradation early, and to keep a reviewable record of every human decision.

## Which decisions require human review
A prediction is held as `PENDING_REVIEW`, and is not released, when any of the following holds:
1. the use case is `lead_selection` or `toxicity_screening`;
2. the ensemble uncertainty is above `oversight.uncertainty_threshold` (0.35);
3. the uncertainty is missing.

The reviewer approves, rejects or overrides the prediction, and must give a reason. The decision is written to the tamper-evident audit log.

## Oversight by risk level

| risk level | use cases | oversight | logging |
|---|---|---|---|
| high | toxicity screening, lead selection | HITL: mandatory approval before release | every decision with operator, time and reason |
| medium | exploration with uncertainty above 0.35 | HITL: approval before release | as above |
| low | exploration with uncertainty of 0.35 or less | HOTL: automatic release, weekly sample review | every prediction (hashed input) |

## Intervention and kill switch
An admin can stop all predictions immediately with `POST /admin/kill-switch` (admin token required) or by setting `CHEMPROP_LITE_PREDICTIONS_ENABLED=false`. The service then answers `503` with an explanatory message.

## Mapping to regulation

| requirement | how chemprop-lite complies |
|---|---|
| AI Act Art. 14(4)(a), understand capacities and limitations | model card limitations; uncertainty on every output |
| Art. 14(4)(b), awareness of automation bias | disclosure text; high-risk use cases are never auto-released |
| Art. 14(4)(d), decide not to use or to override the output | reviewer `reject` / `override` decisions |
| Art. 14(4)(e), interrupt the system | kill switch, restricted to admins |
| ISO/IEC 42001, Annex A.9 (use of AI systems) | review queue metrics reported monthly |

## Effectiveness
The `oversight_metrics()` function reports the number of interventions, the override and rejection rates and the mean response time. The metrics endpoint exports them for the dashboard. An alert fires when more than 25 predictions wait for review, or when one waits more than 4 hours.
