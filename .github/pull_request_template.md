## Summary

Describe the change and the quality-gate behavior it affects.

## Synthetic-data check

- [ ] No customer or employee data
- [ ] No tenant, subscription, endpoint, or resource identifiers
- [ ] No secrets or deployment output
- [ ] All new sample content is visibly fictional

## Verification

- [ ] `make check`
- [ ] `az bicep build --file infra/main.bicep` (when infrastructure changes)
- [ ] Dependency audit
- [ ] Threat/security impact reviewed

## Demo impact

Which scene, category threshold, attack objective, or model-router measurement changed?
