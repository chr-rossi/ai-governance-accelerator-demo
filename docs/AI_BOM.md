# AI bill of materials

| component | item | version | provenance and license |
|---|---|---|---|
| training data | synthetic-v1 (`data/molecules.csv`) | DVC md5 f3676741… | generated in-house, MIT |
| model | ridge ensemble, 5 members | 0.3.0 | trained in-house, no pre-trained weights |
| backup model | ridge ensemble | 0.2.0 | previous in-house release |
| libraries | numpy, pandas, pydantic, pyyaml, safetensors | pinned in requirements.txt | PyPI, BSD/MIT/Apache-2.0 licenses |
| runtime | python:3.12.8-slim-bookworm | see Dockerfile | Docker Official Image |
| hardware and cloud | CPU only, 1 vCPU and 512 MB per pod | | Kubernetes, `chemprop-lite-prod` namespace |

No external AI APIs or third-party models are used. The backup endpoint is an internal deployment of our own previous release.
