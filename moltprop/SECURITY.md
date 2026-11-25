# Security policy

## Reporting a vulnerability

Do not open a public issue. Report a vulnerability privately through GitHub Security Advisories ("Report a vulnerability" on the Security tab). We acknowledge within 2 business days.

## Vulnerability management policy for third-party libraries

**Scope:** every Python dependency in `requirements.txt` and `pyproject.toml`, the base image of the `Dockerfile`, and the GitHub Actions used in CI.

**Scanning frequency:**
- `pip-audit` and OSV-Scanner run on every push and pull request.
- Trivy scans the container image on every build and **weekly** on a schedule (`.github/workflows/ci.yml`), so new CVEs are caught even without commits.
- Dependabot opens update pull requests weekly, and immediately for security advisories.

**Remediation deadlines by severity (CVSS v3):**

| severity | CVSS | deadline from disclosure |
|---|---|---|
| Critical | 9.0 to 10.0 | 7 days |
| High | 7.0 to 8.9 | 30 days |
| Medium | 4.0 to 6.9 | 90 days |
| Low | below 4.0 | next planned release |

The CI fails on HIGH and CRITICAL findings in the image and on any known vulnerability reported by `pip-audit`.

**Responsibilities:** the **ML Platform Lead** owns dependency updates and approves Dependabot PRs. The **Security Champion** of the team triages scan findings within 2 business days and decides on risk acceptance.

**Risk acceptance:** when a fix is not available, the Security Champion records the CVE, the justification, compensating controls and an expiry date (at most 90 days) in `docs/security/risk-acceptances.md`. Expired acceptances are reviewed at the monthly security review.

## Advisories from AI providers and upstream projects

We subscribe to the PyTorch security bulletins, the Hugging Face security advisories and the GitHub advisories for numpy, pandas and pydantic. The Security Champion reads incoming notices and assesses them within 2 business days, applying the deadlines above. Users of the prediction API are informed through the release notes (`CHANGELOG.md`) and, for High or Critical issues, by email to the registered lab contacts within 24 hours.

## Review

This policy is reviewed at least once a year and after any significant change, such as adopting a new ML framework. See the revision history in `CHANGELOG.md`.
