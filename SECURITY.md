# Security Policy

Do not open public issues for vulnerabilities. Use GitHub Security Advisories on
this repository.

## Scope notes for this project

- `data/raw/` holds third-party extracts and is never committed.
- The corpus is data, not executable code. Consumers must treat imported prose
  (Wikipedia, programme scans, reviews) as untrusted text and must not render it
  as HTML.
- Source URLs in the data are references; they are not fetched by this
  repository at read time.
- The separate `open-broadway-web` repository owns its own API and frontend
  security policy.
