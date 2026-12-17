# Project releases and dataset updates

## Dataset updates

Changes under `data/` have no effect on the project version. This includes additions, updates, moves and removals of snapshots, samples, PDF files, checksums, caches and indexes. Identify an issue by date. Check the staged paths and commit the selected data files separately, then push the branch. Leave `VERSION`, `CHANGELOG.md` and release tags untouched. A dataset update can advance main without a corresponding version tag.

## Project releases

Use semantic versions for generator code, output layout and release tooling. Before 1.0, use a minor increment for features or incompatible changes and a patch for fixes. Commit project changes with `VERSION` and `CHANGELOG.md`, run `python3 tools/check_release.py` on the commit and push the branch and annotated `vX.Y.Z` tag atomically. Never move an existing tag.

GitHub checks release metadata and version tags without reading data files. A release commit must contain both metadata files and no changes under `data/`. Existing historical tags remain unchanged.
