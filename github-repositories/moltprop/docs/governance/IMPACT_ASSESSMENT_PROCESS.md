# AI impact assessment process

## Scope and triggers
The process covers every AI system the research IT group deploys, chemprop-lite included. An assessment is carried out:
- before first deployment;
- after a significant change: a new use case, a new data source, a new model or provider;
- at least once a year (the `next_review` field in `governance/ai_system.yaml`, enforced by the CI compliance gate).

## Roles
| activity | role |
|---|---|
| conducts the assessment | System Owner (ML Platform Lead) |
| approves it | AI Governance Officer (independent of the System Owner) |
| consulted | Data Protection Officer, Legal, Lead Medicinal Chemist |
| informed of results | research leadership and the users of the system, through the CHANGELOG |

The same person can never conduct and approve the same assessment.

## Criteria and risk-based depth
The depth of the assessment follows the risk class:
- **high risk** (Annex III use, or decisions about people): full Fundamental Rights Impact Assessment (FRIA), a DPIA if personal data are involved, and approval by the AI ethics committee;
- **limited risk:** a simplified assessment, covering the five impact dimensions and the affected groups (the template of IMPACT_ASSESSMENT.md);
- **minimal risk:** a checklist entry in the AI inventory.

## Regulatory alignment
The process implements:
- **EU AI Act Art. 9** (risk management system);
- **Art. 27** (FRIA for deployers of high-risk systems);
- **Art. 14** (human oversight);
- **Art. 50** (transparency obligations);
- **GDPR Art. 35** (DPIA), when personal data are processed;
- **ISO/IEC 42001:2023**, clauses 6.1.4 (AI system impact assessment) and 8.4.

## Communication of results
The approved assessment is committed to `docs/governance/` and recorded in `CHANGELOG.md`. Its status is written to `governance/ai_system.yaml`, so CI blocks deployment if it is missing, not approved or overdue.

## Process KPIs
These KPIs are reported quarterly to the AI Governance Officer:

| KPI | target |
|---|---|
| share of deployed AI systems with an approved, in-date assessment | 100% |
| average completion time of an assessment | at most 15 working days |
| open findings versus closed findings | 0 open findings older than 90 days |
| coverage of the five impact dimensions | 100% |
