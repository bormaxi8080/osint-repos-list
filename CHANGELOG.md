# Changelog

## [0.4.0](https://github.com/bormaxi8080/osint-repos-list/tree/v0.4.0) - 2026-12-19

- Replace the portrait with the right-aligned OSINTech lockup on the PDF contents page and link the public sample PDF.

## [0.3.0](https://github.com/bormaxi8080/osint-repos-list/tree/v0.3.0) - 2026-12-19

- Style research PDFs with the OSINTech print palette, linked running folios and section bookmarks.

## [0.2.3](https://github.com/bormaxi8080/osint-repos-list/tree/v0.2.3) - 2026-12-17

- Update project documentation.

## [0.2.2](https://github.com/bormaxi8080/osint-repos-list/tree/v0.2.2) - 2026-12-17

- Separate project releases from dataset publication. Add a read-only release check to reject mixed commits and version tags on data updates.

## [0.2.1](https://github.com/bormaxi8080/osint-repos-list/tree/v0.2.1) - 2026-12-17

- Refresh the public 100-entry sample and dated count for 17 December. The full release remains private.
- Use repository owner details when the profile API returns errors or stale identities. Preserve the comparison baseline when resuming contributor collection.

## [0.2.0](https://github.com/bormaxi8080/osint-repos-list/tree/v0.2.0) - 2026-12-17

- Move the diagram, summary and sample into data/. Move local datasets, state, cache and the complete pdf/ directory there before generating. Stop tracking the contributor cache.
- Anchor all paths to the project, filter non-public stars on refresh, add --version and a PDF --preview mode that preserves the dated archive and counts.
- Fix CI workflow parsing and test offline conversion outside the project root.

## [0.1.0](https://github.com/bormaxi8080/osint-repos-list/tree/v0.1.0) - 2026-12-17

- Start versioning the generator. Remove the proprietary font from the public history and switch to verified OFL Noto fonts. Reclone old checkouts and preserve private data separately.
- Use Python 3.11+ and reinstall the pinned packages. Add offline preparation, script fallbacks, missing glyph warnings and automated font checks. Historical PDF issues remain unchanged.
