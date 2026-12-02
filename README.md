# Open Model Tiering (OMT)

**Open Model Tiering (OMT)** is an open-source, vendor-neutral standard for classifying AI models into four universally recognizable capability tiers using deterministic, independently reproducible clustering over published evaluation data.

## The Four Tiers

| ID | Name | Explanatory Description |
|---|---|---|
| `T1` | **Lite** | Lower-capability models suitable for simple tasks and delegation |
| `T2` | **Core** | Capable general-purpose models suitable for everyday workloads |
| `T3` | **Flagship** | High-capability models suitable for complex professional workloads |
| `T4` | **Apex** | Frontier models suitable for the most demanding workloads |

Models lacking sufficient verified evaluation evidence are designated **`Unrated`**.

## Why OMT?

Applications, agent frameworks, and AI gateways frequently hardcode model names (e.g., `claude-fable-5.2`, `gpt-6.2-astra`) that quickly become stale. OMT lets systems target stable capability tiers instead:

```json
{
  "orchestrator": "apex",
  "developer": "flagship",
  "reviewer": "core",
  "summarizer": "lite"
}
```

## Quickstart

```bash
pip install -e ".[dev]"

# Fetch latest open-licensed evaluations (Epoch Capabilities Index, CC BY 4.0)
omt update --provider epoch_eci

# Deterministically classify models and write an immutable historical snapshot
omt classify --snapshot

# Validate registry against schemas/model-registry.schema.json
omt validate

# Inspect tiers and individual models
omt list --tier apex
omt show anthropic/claude-fable-5-2
```

### Using Artificial Analysis (Optional)

OMT includes a pluggable `ArtificialAnalysisProvider` (`--provider artificial_analysis`) for users with an `ARTIFICIAL_ANALYSIS_API_KEY`. Note that public redistribution of Artificial Analysis data requires an authorized commercial license under their Data Platform Terms.

## Repository Structure

```text
open-model-tiering/
├── README.md
├── SPECIFICATION.md        # Formal OMT v1.0.0 standard (CC BY 4.0)
├── GOVERNANCE.md           # Neutral governance & RFC amendment process
├── CONTRIBUTING.md
├── LICENSE                 # MIT (code) + CC BY 4.0 notice (spec)
├── IMPLEMENTATION_PLAN.md
├── methodology/            # Machine-readable methodology configs (v1.0.0.json)
├── schemas/                # JSON Schema definitions
├── research/               # Phase 1 provider research & empirical backtest
├── data/
│   ├── models.json         # Latest classified registry
│   └── history/            # Immutable monthly snapshots
├── src/omt/                # Pure-Python reference implementation & CLI
├── tests/                  # Unit & integration test suite
├── website/                # Static GitHub Pages specification & registry explorer
└── .github/workflows/      # CI, monthly registry refresh, and Pages deployment
```

## Attribution & Licensing

- **Reference Implementation & CLI:** [MIT License](LICENSE)
- **Specification & Methodology:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Primary Public Benchmark Data:** Epoch AI, *Capabilities & benchmarking* ([epoch.ai/benchmarks](https://epoch.ai/benchmarks)), licensed under CC BY 4.0.
