# Changelog

## 0.3.0 (2026-10-20)
- Human review queue for uncertain and high-impact predictions (`oversight.py`).
- Backup model endpoint with circuit breaker and explicit fallback response.
- Kill switch endpoint restricted to admin tokens.
- **Governance review:** the AI impact assessment and the human oversight policy were reviewed after the backup provider was added (new dependency), approved by the Model Owner on 2026-10-15. Next review is due 2027-09-15.
- **Security policy review:** `SECURITY.md` was reviewed on 2026-10-10 (annual review). Remediation deadlines are unchanged and OSV-Scanner was added to CI.

## 0.2.0 (2026-03-02)
- Data quality gates (null ratio, duplicate ratio, schema validation) and audit trail.
- Safe model serialisation (safetensors + SHA-256, no pickle).

## 0.1.0 (2025-11-04)
- First release: ridge ensemble with uncertainty.
- Initial AI impact assessment (2025-10-28).
