# Encryption policy for training data and models

- **At rest:** datasets and model artefacts are stored in the `chemprop-lite-datasets` bucket, encrypted with **AES-256** (SSE-KMS, customer-managed key, rotated yearly). Uploads without KMS encryption are denied by the bucket policy (`infra/dataset-bucket-policy.json`).
- **In transit:** all access to the bucket, the model registry and the API goes over **TLS 1.2 or higher**. Requests without TLS are denied by the bucket policy (`aws:SecureTransport`).
- **Access:** least privilege. The training role has read-only access, the Data Steward has read and write access, and the serving pod can read only its own secret (`infra/k8s-rbac.yaml`).
- **Keys and secrets:** API keys and tokens live in the secret store and are injected as environment variables. They are never committed (`.env` is git-ignored, and only `.env.example` is versioned).
