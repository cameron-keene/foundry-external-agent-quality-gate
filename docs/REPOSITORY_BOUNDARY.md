# Public repository boundary

The repository contains only a portable, fictional sample.

Allowed:

- synthetic documents and product names;
- example environment variable names;
- Bicep, application, test, workflow, and documentation code;
- redacted screenshots;
- aggregate quality and cost results.

Never commit:

- customer or employee names, emails, transcripts, meeting notes, or real policies;
- tenant, subscription, resource, endpoint, or private-network identifiers;
- credentials, tokens, keys, connection strings, OIDC subject details, or deployment outputs;
- real documents, images, invoices, products, prices, or account data;
- unredacted traces containing prompts or tool outputs;
- customer-specific Sage source or presenter notes.

Before making the repository public or tagging a release, scan both the working tree and full Git history. Keep migration notes for an existing internal agent in a separate private location.
