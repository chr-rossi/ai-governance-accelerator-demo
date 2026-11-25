# AI impact assessment: chemprop-lite 0.3.0

| field | value |
|---|---|
| system | chemprop-lite, solubility estimation for research molecules |
| version assessed | 0.3.0 (backup provider and review queue included) |
| risk class | limited (EU AI Act); no Annex III use, no Art. 5 practice |
| assessment type | simplified assessment (limited risk), see IMPACT_ASSESSMENT_PROCESS.md |
| conducted by | ML Platform Lead |
| approved by | AI Governance Officer, 2026-09-15 |
| completion date | 2026-09-15 |
| next review | 2027-09-15, or earlier after a significant change |

## Impact dimensions assessed

| dimension | finding | mitigation | residual risk |
|---|---|---|---|
| ethical | no decisions about people; the risk is over-reliance on an estimate | AI disclosure on every response; review of uncertain predictions | low |
| societal | an indirect effect only, if a poor estimate steers research away from a useful compound | lead selection and toxicity screening always go to human review | low |
| operational | model or provider outage stalls lab triage | backup endpoint, explicit fallback, health check, failure alerts | low |
| legal | transparency (AI Act Art. 50); no personal data, so GDPR Art. 35 does not apply | disclosure text and `X-AI-Generated` header | low |
| security | tampered model files; dependency CVEs | checksum-verified safetensors, no pickle, pip-audit and Trivy in CI | low |

## Impact by affected group

| group | how they are affected | specific risk | measure |
|---|---|---|---|
| medicinal chemists (direct users) | use estimates to rank molecules | automation bias on high-uncertainty outputs | uncertainty is shown; anything above 0.35 is reviewed |
| toxicology team | receive molecules selected with model support | a poorly soluble compound reaches assays | toxicity screening is never auto-released |
| junior lab staff | less able to challenge model outputs | over-trust | onboarding module on reading uncertainty (see RACI.md) |

No group of natural persons is the subject of the model's outputs.

## Results
The system is fit for its intended use under the mitigations above. No finding is open.
