# Security Policy

Do not open public issues for vulnerabilities. Use GitHub Security Advisories on
this repository.

## Scope notes for this project

- `data/raw/` holds third-party extracts and is never committed.
- The site is static and reads pre-built JSON; it must not execute third-party
  HTML from data files.
- Imported prose (Wikipedia, programme scans) is untrusted input: render it as
  text, never as HTML.
