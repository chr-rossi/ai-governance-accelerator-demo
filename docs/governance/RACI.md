# Roles and responsibilities (RACI)

R = responsible, A = accountable, C = consulted, I = informed.

| activity | ML Platform Lead | AI Governance Officer | Lead Medicinal Chemist | Security Champion | DPO |
|---|---|---|---|---|---|
| development and training | R/A | I | C | C | I |
| model release to production | R | A | C | C | I |
| human review of predictions | I | I | R/A | | |
| monitoring and alerts | R/A | I | I | C | |
| dependency and vulnerability management | A | I | | R | |
| impact assessment | R | A | C | C | C |
| incident response | R | A | C | R | I |

## System owner and decision authority
The **ML Platform Lead** is the System Owner. They have documented authority to roll back the model, to switch the system off with the kill switch, and to approve critical changes, and they are reachable through the on-call rota. The AI Governance Officer can order a shutdown independently.

## Training of the team
All reviewers complete the internal onboarding course on data quality and on reading model uncertainty before they receive a reviewer key. The completion records are kept by HR.
