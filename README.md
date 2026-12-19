# OSINT Repos Intelligence Dataset

A repository-metadata collection and Python generator for OSINT, data collection, cybersecurity, automation, DevOps, and related development tools.

The collection is built from GitHub starred repositories and their owners. Metadata supports discovery and comparison; inclusion or a star does not establish that a tool is safe, maintained, or suitable for a particular investigation.

Dataset updates use dates only. They never change the [project version](VERSION), changelog or release tags. See [release rules](VERSIONING.md).

## Public sample and full collection

| Resource | What it contains |
| --- | --- |
| [Public sample](data/starred_repos_random.md) · [PDF](data/starred_repos_random.pdf) | Up to 100 public repositories with a generation date in the sample |
| Linked Substack release, 14 November 2026 | 4,484 repositories; the release reports 15 additions since the previous update |
| Python generator | Code for building your own collection from GitHub stars |

See [dated counts](data/repos_summary.json) for each full snapshot. The linked November publication describes an earlier issue.

[Full release and available downloads](https://osintech.substack.com/p/osint-repos-intelligence-dataset-62b) · [Publication and subscription details](https://osintech.substack.com/about)

The referenced full release includes a PDF for paid subscribers. Available files, formats, and current access terms are stated on Substack; generator output formats below do not imply that every paid release includes every format.

## What the generator does

`builder.py` collects GitHub starred-repository information and generates reusable research references:

- JSON metadata;
- Markdown repository and contributor descriptions;
- PDF archive;
- topic lists;
- start.me bookmark HTML.

Repository names and owners, descriptions, topics, popularity indicators, and update timestamps help organize a changing technical collection.

![Repository metadata example](./img/starred_repos.json.png)

## Quick start

Clone this repository and configure a GitHub API token in the `GITHUB_API_TOKEN` environment variable. Keep the token outside tracked files. See [GitHub token documentation](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token).

Use Python 3.11+ from the project root. For a fresh environment run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
python -m modules.font_assets --download
```

Run the generator from the repository directory:

```bash
python3 builder.py
```

Full generation runs JSON → Topics → Markdown → PDF → start.me HTML. This project works with GitHub, not GitLab or Bitbucket. Large collections can take time to process.

The first page uses the OSINTech on-light lockup from osintech-brand v1.16.0, aligned to the right of the credits. The public PDF sample contains only records and owner fields from the public JSON sample.

## Output modes

```bash
# Full generation (default)
python3 builder.py -m full

# Refresh JSON metadata
python3 builder.py -m json

# Generate Markdown from existing JSON files
python3 builder.py -m markdown

# Generate PDF from existing JSON files
python3 builder.py -m pdf

# Generate topics
python3 builder.py -m topics

# Generate start.me bookmarks
python3 builder.py -m startme
```

## File layout

All dataset paths resolve from the directory containing `builder.py`, including when run from another directory. See the [architecture diagram](data/ai_github_indexer_architecture.pdf) and [dated counts](data/repos_summary.json).

| Path under `data/` | Contents |
| --- | --- |
| `starred_repos.json`, `starred_repos_previous.json` | Full snapshot and comparison baseline |
| `starred_contributors.json`, `starred_topics.json` | Owner and topic data |
| `starred_repos.md`, `starred_contributors.md`, `starred_repos.html` | Full exports |
| [Sample JSON](data/starred_repos_random.json) and [Markdown](data/starred_repos_random.md) | Up to 100 public repositories |
| `pdf/OSINT_Repositories_YYYY.MM.DD.pdf` | Dated issues. Summary entries store basenames relative to this folder |
| `contributor_cache.json`, `starred_repos_state.json` | Local cache and resumable checkpoints |

Keep full files, previews and caches out of public commits. Only the sample pair, dated counts and diagram are tracked here. For an existing installation, move your local exports and the complete `pdf/` directory into `data/` before rebuilding. Preserve newer copies if names collide. Use `python builder.py -m pdf --preview` for an isolated check at `data/preview/preview.pdf` without updating the archive or summary. Add `--new-version` to include additions.

## Compare snapshots

If `data/starred_repos.json` already exists, full mode automatically enables the new-version workflow:

1. Copy the current JSON to `data/starred_repos_previous.json` before refreshing.
2. Compare the current and previous snapshots.
3. Include a newly added repositories section in the PDF, followed by the full repository and contributor sections.

You can explicitly request this workflow:

```bash
python3 builder.py -m full --new-version
```

Refreshes keep public repositories only. If GitHub does not return a usable owner profile, the generator uses the repository’s owner login and link.

The flag also works with `-m json` and `-m pdf`. Markdown generation remains unchanged. Preserve the relevant snapshot files when comparing releases.

## Explore the results

Open the [public sample](data/starred_repos_random.md) and use your browser’s Find function to search names, descriptions, or topics. The generated collection can also be searched as Markdown or processed as JSON. Image badges were removed from generated Markdown to keep large documents manageable.

![Markdown output example](./img/starred_repos.md.2.png)

## Related projects

- [github-starred-repos-loader](https://github.com/bormaxi8080/github-starred-repos-loader): pull starred repositories locally.
- [git-repos-updater](https://github.com/bormaxi8080/git-repos-updater): update collected local repositories.
- [OSINTech’s Timeline](https://github.com/bormaxi8080/osint-timeline): weekly OSINT tools, resources, and investigations.

## Intended use

Tools and techniques are documented for informational, educational, and information security purposes. Users are responsible for complying with applicable laws and ethical standards. Evaluate third-party repositories before using them; metadata and popularity are research signals, not quality guarantees.

## Support and contact

[OSINTech on Substack](https://substack.com/@osintech) · [LinkedIn](https://www.linkedin.com/in/osintech/) · [Support OSINTech](https://www.buymeacoffee.com/osintech)

## Rights and reuse

The [MIT License](LICENSE) covers the original generator. Repository descriptions and externally sourced metadata retain their original terms. See the [Noto licenses and setup](fonts/README.md) for PDF typography.

## Migration and releases

The proprietary font was removed from Git history on 17 December 2026. Preserve your local datasets and independent changes before switching to a fresh clone. Never merge an old branch into the rewritten history. Historical PDFs remain unchanged.

[Release process](VERSIONING.md) · [Changelog](CHANGELOG.md)
