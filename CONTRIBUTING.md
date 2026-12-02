# Contributing to Open Model Tiering (OMT)

Thank you for contributing to Open Model Tiering!

## Ways to Contribute

1. **Provider Adapters:** Add or improve `BenchmarkProvider` implementations in `src/omt/providers/`.
2. **Reference Implementation & Tests:** Improve CLI ergonomics, schema validation, or cross-implementation test vectors in `tests/`.
3. **Methodology Research:** Submit empirical analyses in `research/` evaluating new composite benchmarks or stability metrics.
4. **Website & Integrations:** Improve `website/` accessibility or add integration examples.

## Ground Rules

- **No subjective overrides:** Never submit PRs that manually hardcode or override a model's tier. All tiers MUST be computed deterministically from published evaluation data.
- **Preserve history:** Never modify or delete existing files in `data/history/`.
- **Respect third-party licenses:** Always include required attribution and never commit data from sources whose terms prohibit redistribution.

## Local Development

```bash
python -m pip install -e ".[dev]"
pytest
omt validate
```
