# Changelog

## [0.2.0](https://github.com/bormaxi8080/osint-repos-list/tree/v0.2.0) - 2026-12-17

- Move the diagram, summary and sample into data/. Move local datasets, state, cache and the complete pdf/ directory there before generating. Stop tracking the contributor cache.
- Anchor all paths to the project, filter non-public stars on refresh, add --version and a PDF --preview mode that preserves the dated archive and counts.
- Fix CI workflow parsing and test offline conversion outside the project root.

## [0.1.0](https://github.com/bormaxi8080/osint-repos-list/tree/v0.1.0) - 2026-12-17

- Start versioning the generator. Remove the proprietary font from the public history and switch to verified OFL Noto fonts. Reclone old checkouts and preserve private data separately.
- Use Python 3.11+ and reinstall the pinned packages. Add offline preparation, script fallbacks, missing glyph warnings and automated font checks. Historical PDF issues remain unchanged.
