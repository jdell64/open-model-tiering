# Open Model Tiering (OMT) Governance

## 1. Guiding Principles

Open Model Tiering is maintained as a neutral, transparent, community-stewarded standard. No single AI model provider or commercial vendor may hold veto power over tier definitions or classification outcomes.

## 2. Roles

- **Users & Adopters:** Model routers, agent frameworks, enterprises, and researchers consuming `data/models.json` or `SPECIFICATION.md`.
- **Contributors:** Individuals submitting bug fixes, provider adapters, tests, documentation, or methodology proposals.
- **Maintainers:** Stewards responsible for reviewing PRs, maintaining CI/automation integrity, and approving specification/methodology releases.

## 3. Specification & Methodology Amendments

1. **Proposal (RFC):** Any change to `SPECIFICATION.md` or `methodology/*.json` MUST be opened as a GitHub Pull Request or Issue tagged `rfc`.
2. **Empirical Evidence:** Algorithmic or parameter changes (e.g., cohort window length, uncertainty thresholds) MUST include reproducible backtest results demonstrating impact on cluster validity and stability.
3. **Review Period:** Non-trivial specification changes require a minimum **7-day public comment period** before merge.
4. **Versioning:** Approved changes MUST increment the specification/methodology version according to Semantic Versioning and preserve prior `methodology/v*.json` files for historical reproducibility.

## 4. Provider Inclusion Policy

New `BenchmarkProvider` implementations may be added when the upstream source:
- Is independent of frontier model labs.
- Publishes a documented composite capability score.
- Has clear attribution and licensing terms compatible with open-source tooling.
