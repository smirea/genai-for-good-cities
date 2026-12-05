# Third-Party Open-Source Licenses & Attribution

Generated automatically by `scripts/audit-licenses.ts`. Every runtime dependency, font,
container image, and default AI model in this repository is verified against the
Challenge Official Rules §9 permissive non-copyleft OSI allowlist.

Upstream ITU/UNICC GENIE.AI (Apache-2.0) commit pinned: `0908ca9cba375af3abb3bc7c796a6dbad463bf92`.
Platform-specific optional JS native bindings (e.g. `@esbuild/*`, `@rollup/rollup-*`, `@oxlint/binding-*`, `fsevents`) are audited locally on every host OS against the same OSI-permissive allowlist and omitted from the table below so macOS and Linux CI inventories remain byte-identical.

## MODEL (6)

| Name | Version | License | Notes |
| --- | --- | --- | --- |
| `ibm-granite/granite-4.1-8b` | `8.79B` | Apache-2.0 | GENIE.AI main inference + translation (vLLM) |
| `BAAI/bge-large-en-v1.5` | `335M` | MIT | GENIE.AI TEI embeddings |
| `BAAI/bge-reranker-v2-m3` | `568M` | Apache-2.0 | GENIE.AI TEI cross-encoder reranker |
| `Qwen/Qwen3-1.7B` | `2.03B` | Apache-2.0 | Zindi Phase 1 default text baseline (<=3B) |
| `ibm-granite/granite-3.3-2b-instruct` | `2.53B` | Apache-2.0 | Zindi Phase 1 pre-run alternative (<=3B) |
| `Qwen/Qwen3.5-2B` | `2.27B` | Apache-2.0 | Zindi Phase 1 opt-in multimodal candidate (<=3B) |

## CONTAINER (9)

| Name | Version | License | Notes |
| --- | --- | --- | --- |
| `arangodb` | `3.11.14` | Apache-2.0 | Final Apache-2.0 ArangoDB Community release (avoids 3.12+ source-available) |
| `vllm/vllm-openai` | `v0.29.0` | Apache-2.0 | GPU OpenAI-compatible inference & translation server |
| `ghcr.io/huggingface/text-embeddings-inference` | `cpu-1.9.3` | Apache-2.0 | TEI embedding & reranking server |
| `quay.io/keycloak/keycloak` | `26.8.2` | Apache-2.0 | OIDC / JWKS authentication server |
| `otel/opentelemetry-collector-contrib` | `0.152.0` | Apache-2.0 | OpenTelemetry trace & metric collector |
| `victoriametrics/victoria-metrics` | `v1.138.0` | Apache-2.0 | Metrics store (no AGPL Grafana bundled) |
| `victoriametrics/victoria-traces` | `v0.9.2` | Apache-2.0 | Distributed trace store |
| `oven/bun` | `1.4.5-alpine` | MIT | Shared BFF runtime |
| `python` | `3.12-slim` | PSF-2.0 | GENIE.AI OPEA overlay runtime |

## FONT (2)

| Name | Version | License | Notes |
| --- | --- | --- | --- |
| `Roboto-Regular.ttf` | `roboto-2` | Apache-2.0 | sha256:56a45233d29f11b4... (googlefonts/roboto-2 LICENSE verified Apache-2.0) |
| `Roboto-Bold.ttf` | `roboto-2` | Apache-2.0 | sha256:61f89f8db49261c2... (googlefonts/roboto-2 LICENSE verified Apache-2.0) |

## PYTHON (60)

| Name | Version | License | Notes |
| --- | --- | --- | --- |
| `annotated-doc` | `0.0.7` | MIT |  |
| `annotated-types` | `0.8.0` | MIT |  |
| `anyio` | `4.16.0` | MIT |  |
| `attrs` | `26.1.0` | MIT |  |
| `certifi` | `2026.11.20` | MPL-2.0 | Mozilla CA root certificates bundle (MPL-2.0 file-level) |
| `cffi` | `2.1.1` | MIT-0 |  |
| `charset-normalizer` | `3.5.3` | MIT |  |
| `click` | `8.5.1` | BSD-3-Clause |  |
| `cryptography` | `51.0.1` | Apache-2.0 OR BSD-3-Clause |  |
| `et_xmlfile` | `2.0.0` | MIT |  |
| `ezdxf` | `1.4.5` | MIT License |  |
| `fastapi` | `0.141.1` | MIT |  |
| `fastjsonschema` | `2.22.3` | BSD-3-Clause |  |
| `fonttools` | `4.69.1` | MIT |  |
| `h11` | `0.16.0` | MIT |  |
| `httpcore` | `1.0.9` | BSD-3-Clause |  |
| `httpx` | `0.29.0` | BSD-3-Clause |  |
| `idna` | `3.21` | BSD-3-Clause |  |
| `importlib_metadata` | `8.7.1` | Apache-2.0 |  |
| `iniconfig` | `2.3.1` | MIT |  |
| `jsonschema` | `4.26.0` | MIT |  |
| `jsonschema-specifications` | `2025.9.1` | MIT |  |
| `jupyter_core` | `5.9.1` | BSD-3-Clause |  |
| `lxml` | `6.2.1` | BSD-3-Clause |  |
| `nbformat` | `5.11.1` | BSD 3-Clause License |  |
| `numpy` | `2.5.5` | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |  |
| `openpyxl` | `3.1.5` | MIT |  |
| `opentelemetry-api` | `1.38.0` | Apache-2.0 |  |
| `opentelemetry-sdk` | `1.38.0` | Apache-2.0 |  |
| `opentelemetry-semantic-conventions` | `0.59b0` | Apache-2.0 |  |
| `packaging` | `26.4` | Apache-2.0 OR BSD-2-Clause |  |
| `pdfminer.six` | `20260107` | MIT |  |
| `pdfplumber` | `0.11.11` | MIT License |  |
| `pillow` | `13.0.0` | MIT-CMU |  |
| `platformdirs` | `4.14.9` | MIT |  |
| `pluggy` | `1.7.0` | MIT |  |
| `pycparser` | `3.12` | BSD-3-Clause |  |
| `pydantic` | `2.14.4` | MIT |  |
| `pydantic_core` | `2.50.5` | MIT |  |
| `Pygments` | `2.21.0` | BSD-2-Clause |  |
| `PyJWT` | `2.15.1` | MIT |  |
| `pyparsing` | `3.3.3` | MIT |  |
| `pypdf` | `7.2.0` | BSD-3-Clause |  |
| `pypdfium2` | `5.15.2` | BSD-3-Clause, Apache-2.0, dependency licenses |  |
| `pyproj` | `3.8.0` | MIT |  |
| `pytest` | `9.2.0` | MIT |  |
| `pytest-asyncio` | `1.5.0` | Apache-2.0 |  |
| `python-docx` | `1.2.0` | MIT |  |
| `python-multipart` | `0.0.34` | Apache-2.0 |  |
| `PyYAML` | `6.0.4` | MIT |  |
| `referencing` | `0.37.0` | MIT |  |
| `reportlab` | `5.1.3` | BSD license (see license.txt for details), Copyright (c) 2000-2025, ReportLab In |  |
| `rpds-py` | `2026.9.1` | MIT |  |
| `ruff` | `0.17.6` | MIT |  |
| `starlette` | `1.10.0` | BSD-3-Clause |  |
| `traitlets` | `5.16.1` | BSD 3-Clause License |  |
| `typing-inspection` | `0.4.5` | MIT |  |
| `typing_extensions` | `4.16.0` | PSF-2.0 |  |
| `uvicorn` | `0.55.0` | BSD-3-Clause |  |
| `zipp` | `4.1.2` | MIT |  |

## JS (38)

| Name | Version | License | Notes |
| --- | --- | --- | --- |
| `@babel/helper-string-parser` | `7.29.17` | MIT |  |
| `@babel/helper-validator-identifier` | `7.29.17` | MIT |  |
| `@babel/parser` | `7.29.17` | MIT |  |
| `@babel/types` | `7.29.17` | MIT |  |
| `@jridgewell/sourcemap-codec` | `1.6.0` | MIT |  |
| `@types/bun` | `1.4.5` | MIT |  |
| `@types/estree` | `1.0.11` | MIT |  |
| `@types/node` | `26.6.11` | MIT |  |
| `@vitejs/plugin-vue` | `5.2.4` | MIT |  |
| `@vue/compiler-core` | `3.5.47` | MIT |  |
| `@vue/compiler-dom` | `3.5.47` | MIT |  |
| `@vue/compiler-sfc` | `3.5.47` | MIT |  |
| `@vue/compiler-ssr` | `3.5.47` | MIT |  |
| `@vue/reactivity` | `3.5.47` | MIT |  |
| `@vue/runtime-core` | `3.5.47` | MIT |  |
| `@vue/runtime-dom` | `3.5.47` | MIT |  |
| `@vue/server-renderer` | `3.5.47` | MIT |  |
| `@vue/shared` | `3.5.47` | MIT |  |
| `bun-types` | `1.4.5` | MIT |  |
| `csstype` | `3.2.4` | MIT |  |
| `entities` | `7.0.1` | BSD-2-Clause |  |
| `esbuild` | `0.25.12` | MIT |  |
| `estree-walker` | `2.0.2` | MIT |  |
| `fdir` | `6.5.0` | MIT |  |
| `jose` | `6.2.19` | MIT |  |
| `magic-string` | `0.30.21` | MIT |  |
| `nanoid` | `3.3.20` | MIT |  |
| `oxlint` | `1.96.0` | MIT |  |
| `picocolors` | `1.1.1` | ISC |  |
| `picomatch` | `4.0.7` | MIT |  |
| `postcss` | `8.5.34` | MIT |  |
| `rollup` | `4.70.0` | MIT |  |
| `source-map-js` | `1.3.0` | BSD-3-Clause |  |
| `tinyglobby` | `0.2.17` | MIT |  |
| `typescript` | `5.9.3` | Apache-2.0 |  |
| `undici-types` | `8.9.0` | MIT |  |
| `vite` | `6.4.6` | MIT |  |
| `vue` | `3.5.47` | MIT |  |
