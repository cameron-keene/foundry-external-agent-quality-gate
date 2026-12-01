# Contributing

1. Use synthetic data only.
2. Add tests for behavior changes.
3. Keep Azure resource identifiers configurable through environment variables or Bicep parameters.
4. Never commit `.env`, access keys, deployment outputs, tenant IDs, private endpoints, or customer content.
5. Run `make check` before opening a pull request.
6. Pin GitHub Actions to full commit SHAs.
7. Keep AI proposals separate from deterministic authorization and human approval.

Pull requests must describe the threat model and quality-gate impact of the change.
