# AI incident management plan

**Scope:** wrong or harmful outputs, unexpected behaviour, security incidents and outages of chemprop-lite.

1. **Detect:** an alert fires, a reviewer reports a problem, or a user files a report.
2. **Contain:** the System Owner decides within 1 hour whether to switch predictions off (kill switch) or roll back the model (MODEL_FAILURE.md).
3. **Assess impact:** which predictions were affected (the prediction log, hashed inputs, from the time window and `review_id`), which lab decisions relied on them, and whether a released prediction needs to be recalled.
4. **Mitigate:** notify the affected lab contacts within 24 hours, re-review the affected predictions, and fix the root cause.
5. **Learn:** write a post-incident review within 10 working days, update the risk register, and add a regression test.
