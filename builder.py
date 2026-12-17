"""Build starred repos/contributors markdown and JSON from GitHub API."""

import argparse
import concurrent.futures
import json
import os
import random
import shutil
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import requests
from colorama import Fore, init
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from modules.json_builder import save_json
from modules.markdown_builder import build_repos_markdown, build_contributors_markdown
from modules.pdf_builder import save_pdf_from_data

# Initialize Colorama
init(autoreset=True)

GITHUB_API_HEADER_ACCEPT = "Accept: application/vnd.github+json"
GITHUB_API_URL = "https://api.github.com"
GITHUB_API_STARRED = "/user/starred"
GITHUB_API_CONTRIBUTORS = "/users/"
GITHUB_REPO_URL = "https://github.com/bormaxi8080/osint-repos-list"

MD_DOCUMENT_HEADER = "List of GitHub Starred Repositories and Contributors"
MD_DOCUMENT_GENERATION = (
    f"This document generated automatically, see [{GITHUB_REPO_URL}]({GITHUB_REPO_URL}) for details"
)
MD_DOCUMENT_LINE_SEPARATOR = "\r\n"
MD_DOCUMENT_GROUP_SEPARATOR = "----"

MD_DOCUMENT_WARNING = (
    "**Legal and ethical note.** All tools, programs and techniques published in this repository "
    "are used for informational, educational purposes or for information security purposes. "
    "The authors are not responsible for the activities that users of these tools "
    "and techniques may carry out, and urge them not to use them to carry out "
    "harmful or destructive activities directed against other users or groups "
    "on the Internet."
)
DESCRIPTION_TEXT = (
    "This list catalogs your GitHub starred repositories and their owners, "
    "including descriptions, topics, stars, and update dates."
)
CURRENT_YEAR = datetime.now().year
COPYRIGHT_TEXT = f"(c) OSINTech, {CURRENT_YEAR}, All rights reserved"
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
REPOS_SUMMARY_PATH = DATA_DIR / "repos_summary.json"
PDF_NAME_PREFIX = "OSINT_Repositories_"
PDF_OUTPUT_DIR = DATA_DIR / "pdf"
STARRED_REPOS_JSON_PATH = DATA_DIR / "starred_repos.json"
STARRED_REPOS_PREVIOUS_JSON_PATH = DATA_DIR / "starred_repos_previous.json"
STARRED_CONTRIBUTORS_JSON_PATH = DATA_DIR / "starred_contributors.json"
STARRED_TOPICS_JSON_PATH = DATA_DIR / "starred_topics.json"
STARRED_REPOS_HTML_PATH = DATA_DIR / "starred_repos.html"
STARRED_REPOS_STATE_PATH = DATA_DIR / "starred_repos_state.json"
CONTRIBUTOR_CACHE_PATH = DATA_DIR / "contributor_cache.json"


def _load_generation_state():
    """Load generation checkpoint state from disk."""
    if not os.path.exists(STARRED_REPOS_STATE_PATH):
        return None
    try:
        with open(STARRED_REPOS_STATE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _save_generation_state(state):
    """Save generation checkpoint state to disk."""
    try:
        with open(STARRED_REPOS_STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
        return True
    except OSError as e:
        print(Fore.RED + f"Failed to save state: {e}")
        return False


def _clear_generation_state():
    """Remove generation checkpoint state file."""
    try:
        if os.path.exists(STARRED_REPOS_STATE_PATH):
            os.remove(STARRED_REPOS_STATE_PATH)
    except OSError:
        pass


def _load_contributor_cache():
    """Load contributor cache from disk."""
    if not os.path.exists(CONTRIBUTOR_CACHE_PATH):
        return {}
    try:
        with open(CONTRIBUTOR_CACHE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def _save_contributor_cache(cache):
    """Save contributor cache to disk."""
    try:
        with open(CONTRIBUTOR_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
        return True
    except OSError as e:
        print(Fore.RED + f"Failed to save contributor cache: {e}")
        return False


def _parse_pdf_date_from_name(filename):
    """Parse PDF date from name like OSINT_Repositories_YYYY.MM.DD.pdf."""
    if not filename.startswith(PDF_NAME_PREFIX) or not filename.endswith(".pdf"):
        return None
    date_part = filename[len(PDF_NAME_PREFIX):-4]
    try:
        return datetime.strptime(date_part, "%Y.%m.%d").date()
    except ValueError:
        return None


def _normalize_repos_summary(raw_data):
    """Normalize summary data into a list of entries with parsed dates."""
    entries = []
    if isinstance(raw_data, dict):
        for name, count in raw_data.items():
            if not isinstance(name, str):
                continue
            date_value = _parse_pdf_date_from_name(name)
            if date_value is None:
                continue
            try:
                count_value = int(count)
            except (TypeError, ValueError):
                continue
            entries.append(
                {
                    "pdf": name,
                    "repos_count": count_value,
                    "date": date_value
                }
            )
        return entries

    if isinstance(raw_data, list):
        for item in raw_data:
            if not isinstance(item, dict):
                continue
            name = item.get("pdf") or item.get("file")
            if not isinstance(name, str):
                continue
            try:
                count_value = int(item.get("repos_count"))
            except (TypeError, ValueError):
                continue
            date_value = item.get("date")
            if isinstance(date_value, str):
                try:
                    date_value = datetime.strptime(date_value, "%Y-%m-%d").date()
                except ValueError:
                    date_value = None
            if date_value is None:
                date_value = _parse_pdf_date_from_name(name)
            if date_value is None:
                continue
            entries.append(
                {
                    "pdf": name,
                    "repos_count": count_value,
                    "date": date_value
                }
            )
    return entries


def _load_repos_summary(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw_data = json.load(handle)
        return _normalize_repos_summary(raw_data)
    except (OSError, json.JSONDecodeError):
        return []


def _write_repos_summary(path, entries):
    payload = [
        {
            "pdf": entry["pdf"],
            "repos_count": entry["repos_count"],
            "date": entry["date"].isoformat()
        }
        for entry in sorted(
            entries,
            key=lambda item: (item["date"], item["pdf"])
        )
    ]
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)


def _get_previous_repos_count(entries, current_date):
    previous_entries = [entry for entry in entries if entry["date"] < current_date]
    if not previous_entries:
        return None
    previous_entry = max(previous_entries, key=lambda item: item["date"])
    return previous_entry["repos_count"]


def create_session_with_retries():
    """Создает сессию с автоматическими повторными попытками"""
    session = requests.Session()

    # Настройка стратегии повторных попыток
    retry_strategy = Retry(
        total=5,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS"]
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    return session


# Создаем глобальную сессию с retry механизмом
SESSION = create_session_with_retries()


class GitHubRateLimiter:
    """Smart rate limiter using GitHub API rate limit headers. Thread-safe."""

    def __init__(self, min_remaining=10, max_wait=60):
        self.min_remaining = min_remaining
        self.max_wait = max_wait  # Maximum wait time in seconds
        self.reset_time = 0
        self.remaining = 5000  # Default GitHub limit
        self.limit = 5000
        self._lock = threading.Lock()
        self._print_lock = threading.Lock()

    def update_from_response(self, response):
        """Update rate limit state from GitHub API response headers."""
        headers = response.headers
        with self._lock:
            if 'X-RateLimit-Remaining' in headers:
                self.remaining = int(headers['X-RateLimit-Remaining'])
            if 'X-RateLimit-Reset' in headers:
                self.reset_time = int(headers['X-RateLimit-Reset'])
            if 'X-RateLimit-Limit' in headers:
                self.limit = int(headers['X-RateLimit-Limit'])

    def wait_if_needed(self):
        """Wait if rate limit is low, using reset time from headers. Thread-safe."""
        import time
        now = time.time()

        with self._lock:
            if self.remaining <= self.min_remaining:
                wait_time = max(0, self.reset_time - now) + 1
                # Cap maximum wait time
                wait_time = min(wait_time, self.max_wait)
                if wait_time > 0:
                    with self._print_lock:
                        print(Fore.YELLOW + f"Rate limit low ({self.remaining} remaining). Waiting {wait_time:.0f}s (max {self.max_wait}s)...", flush=True)
                    # Release lock during sleep
                    pass  # Will sleep after releasing lock
                else:
                    return
            else:
                # No artificial delay when not near limit
                return

        # Sleep outside the lock to avoid blocking other threads
        if wait_time > 0:
            time.sleep(wait_time)
            with self._lock:
                self.remaining = self.limit  # Assume reset after wait


# Global rate limiter instance
RATE_LIMITER = GitHubRateLimiter(min_remaining=10)


def _get_github_headers():
    """Build GitHub API headers from environment token."""
    token = os.environ.get("GITHUB_API_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_API_TOKEN environment variable is not set.")
    return {
        "Accept": GITHUB_API_HEADER_ACCEPT,
        "Authorization": f"token {token}"
    }


def fetch_contributor(contributor_login, headers, max_retries=3):
    """Fetch GitHub contributor data with retry handling."""
    for attempt in range(max_retries):
        try:
            # Use smart rate limiter instead of fixed sleep
            RATE_LIMITER.wait_if_needed()

            res = SESSION.get(
                url=f"{GITHUB_API_URL}{GITHUB_API_CONTRIBUTORS}{contributor_login}",
                headers=headers,
                timeout=(10, 30)
            )

            # Update rate limiter from response headers
            RATE_LIMITER.update_from_response(res)

            result = res.json()
            if res.ok and isinstance(result, dict) and result.get("login"):
                return result
            return None

        except (requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                requests.exceptions.ChunkedEncodingError) as e:
            print(
                Fore.RED
                + f"Ошибка при запросе контрибьютора {contributor_login}: {e}",
                flush=True
            )
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                print(
                    Fore.YELLOW
                    + f"Повторная попытка через {wait_time} секунд... "
                    f"({attempt + 1}/{max_retries})",
                    flush=True
                )
                time.sleep(wait_time)
            else:
                print(
                    Fore.RED
                    + (
                        f"Не удалось получить данные контрибьютора "
                        f"{contributor_login} после {max_retries} попыток"
                    ),
                    flush=True
                )
                return None

        except requests.exceptions.RequestException as e:
            print(
                Fore.RED
                + f"Ошибка при запросе контрибьютора {contributor_login}: {e}",
                flush=True
            )
            return None

        except ValueError as e:
            print(
                Fore.RED
                + f"Ошибка разбора ответа контрибьютора {contributor_login}: {e}",
                flush=True
            )
            return None

    return None


def fetch_starred_repos(page="", headers=None, max_retries=3):
    """Fetch starred repositories for the authenticated user."""
    if headers is None:
        headers = _get_github_headers()
    params = None
    if page != '':
        params = {"page": page}

    for attempt in range(max_retries):
        try:
            # Use smart rate limiter instead of fixed sleep
            print(Fore.CYAN + f"[DEBUG] Page {page}: waiting for rate limiter...", flush=True)
            RATE_LIMITER.wait_if_needed()
            print(Fore.CYAN + f"[DEBUG] Page {page}: making request...", flush=True)

            res = SESSION.get(
                url=f"{GITHUB_API_URL}{GITHUB_API_STARRED}",
                params=params,
                headers=headers,
                timeout=(10, 30)
            )

            # Update rate limiter from response headers
            RATE_LIMITER.update_from_response(res)
            print(Fore.CYAN + f"[DEBUG] Page {page}: rate limit remaining={RATE_LIMITER.remaining}", flush=True)

            res.raise_for_status()

            last_page = True
            if 'rel="next"' in res.headers.get("Link", ""):
                last_page = False

            return {
                "last_page": last_page,
                "repos": res.json()
            }

        except (requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                requests.exceptions.ChunkedEncodingError) as e:
            print(Fore.RED + f"Ошибка при запросе репозиториев (страница {page}): {e}", flush=True)
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                print(
                    Fore.YELLOW
                    + f"Повторная попытка через {wait_time} секунд... "
                    f"({attempt + 1}/{max_retries})", flush=True
                )
                time.sleep(wait_time)
            else:
                print(Fore.RED + f"Не удалось получить репозитории после {max_retries} попыток", flush=True)
                return {"last_page": True, "repos": []}

        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 429:
                # Use rate limiter's reset time instead of hardcoded 60s
                wait_time = min(RATE_LIMITER.max_wait, max(1, RATE_LIMITER.reset_time - int(time.time()) + 1))
                print(Fore.YELLOW + f"Rate limit превышен (429). Ожидание {wait_time} секунд...", flush=True)
                time.sleep(wait_time)
                # Update rate limiter state after waiting
                RATE_LIMITER.remaining = RATE_LIMITER.limit
                if attempt < max_retries - 1:
                    continue
            print(Fore.RED + f"HTTP ошибка: {e}", flush=True)
            return {"last_page": True, "repos": []}

        except requests.exceptions.RequestException as e:
            print(Fore.RED + f"Ошибка при запросе репозиториев (страница {page}): {e}", flush=True)
            return {"last_page": True, "repos": []}

        except ValueError as e:
            print(Fore.RED + f"Ошибка разбора ответа репозиториев (страница {page}): {e}", flush=True)
            return {"last_page": True, "repos": []}

    return {"last_page": True, "repos": []}


def _save_document(path, document_data):
    """Write a UTF-8 text document to disk."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(document_data)
    print(Fore.GREEN + f"Document saved: {path}")
    return


def _save_json_document(path, json_data):
    """Write JSON data to disk and log success."""
    save_json(path, json_data)
    print(Fore.GREEN + f"Document saved: {path}")
    return


def _load_json_document(path):
    """Load JSON content from disk."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _repo_identity(repo):
    """Build a stable repository identity key for diffing."""
    if not isinstance(repo, dict):
        return ("unknown", "")
    repo_id = repo.get("id")
    if repo_id is not None:
        return ("id", str(repo_id))
    full_name = repo.get("full_name")
    if isinstance(full_name, str) and full_name != "":
        return ("full_name", full_name)
    html_url = repo.get("html_url")
    if isinstance(html_url, str) and html_url != "":
        return ("html_url", html_url)
    owner = repo.get("owner") or {}
    owner_login = ""
    if isinstance(owner, dict):
        owner_login = str(owner.get("login", ""))
    return ("name_owner", str(repo.get("name", "")), owner_login)


def _get_newly_added_repositories(current_repos, previous_repos):
    """Return repositories that exist in current list but not in previous."""
    if not isinstance(current_repos, list):
        return []
    if not isinstance(previous_repos, list):
        previous_repos = []
    previous_repo_keys = {_repo_identity(repo) for repo in previous_repos}
    return [
        repo
        for repo in current_repos
        if _repo_identity(repo) not in previous_repo_keys
    ]


def _save_previous_repos_snapshot(
    repos_json_path=STARRED_REPOS_JSON_PATH,
    previous_path=STARRED_REPOS_PREVIOUS_JSON_PATH
):
    """Copy current repos JSON into previous snapshot file."""
    if not os.path.exists(repos_json_path):
        print(
            Fore.YELLOW
            + f"Previous snapshot skipped: missing file {repos_json_path}"
        )
        return None
    try:
        shutil.copyfile(repos_json_path, previous_path)
    except OSError as exc:
        print(
            Fore.RED
            + f"Failed to save previous repos snapshot {previous_path}: {exc}"
        )
        return False
    print(Fore.GREEN + f"Previous repos snapshot saved: {previous_path}")
    return True


def _resolve_contributors_json_path(path):
    """Resolve contributors JSON filename variations to an existing path."""
    if os.path.exists(path):
        return path
    base = os.path.basename(path)
    directory = os.path.dirname(path)
    if base == "starred_contributors.json":
        alt = os.path.join(directory, "starred_contributor.json")
    elif base == "starred_contributor.json":
        alt = os.path.join(directory, "starred_contributors.json")
    else:
        alt = None
    if alt and os.path.exists(alt):
        return alt
    return path


def _public_repos(repos):
    """Do not include private stars in distributable outputs."""
    return [
        r for r in repos
        if r.get("private") is False and r.get("visibility", "public") == "public"
    ]


def generate_markdown_documents(
    repos_json_path=STARRED_REPOS_JSON_PATH,
    contributors_json_path=STARRED_CONTRIBUTORS_JSON_PATH
):
    """Generate markdown (and random) files from existing JSON data."""
    if not os.path.exists(repos_json_path):
        print(Fore.RED + f"Missing file: {repos_json_path}")
        return False
    contributors_json_path = _resolve_contributors_json_path(contributors_json_path)
    if not os.path.exists(contributors_json_path):
        print(Fore.RED + f"Missing file: {contributors_json_path}")
        return False

    print(Fore.GREEN + "Welcome to GitHub starred repos builder!")
    print(Fore.CYAN + f"See {GITHUB_REPO_URL} for details")

    repos = _load_json_document(repos_json_path)
    contributors = _load_json_document(contributors_json_path)

    print(Fore.CYAN + f"Repos loaded: {len(repos)}")
    print(Fore.CYAN + f"Contributors loaded: {len(contributors)}")

    # Sort array by repository name
    sorted_repos = sorted(repos, key=lambda x: x['name'])

    print(Fore.YELLOW + "Generating repos data...")

    document_date = f"Generated at: {datetime.now().date().strftime('%Y-%m-%d')}"

    markdown_config = {
        "header": MD_DOCUMENT_HEADER,
        "generation_text": MD_DOCUMENT_GENERATION,
        "description_text": DESCRIPTION_TEXT,
        "line_separator": MD_DOCUMENT_LINE_SEPARATOR,
        "group_separator": MD_DOCUMENT_GROUP_SEPARATOR,
        "warning_text": MD_DOCUMENT_WARNING,
        "copyright_text": (
            f"**{COPYRIGHT_TEXT}** "
            "[Substack: https://substack.com/@osintech](https://substack.com/@osintech)"
        ),
        "section_repos_title": "## Starred Repositories",
        "section_contributors_title": "## Starred Contributors"
    }

    md_document = build_repos_markdown(
        repos=sorted_repos,
        repos_count=len(repos),
        document_date=document_date,
        owners_names=None,
        config=markdown_config
    )

    print(Fore.YELLOW + "Saving document data...")
    _save_document(DATA_DIR / "starred_repos.md", md_document)
    print(Fore.GREEN + "Done")

    print(Fore.YELLOW + "Generating random repos data...")
    public_repos = _public_repos(repos)
    random_sample_size = min(100, len(public_repos))
    random_indices = sorted(
        random.sample(range(len(public_repos)), k=random_sample_size)
    )
    random_repos = [public_repos[idx] for idx in random_indices]
    random_sorted_repos = sorted(random_repos, key=lambda x: x['name'])
    md_document_random = build_repos_markdown(
        repos=random_sorted_repos,
        repos_count=len(random_repos),
        document_date=document_date,
        owners_names=None,
        config=markdown_config
    )

    print(Fore.YELLOW + "Saving random document data...")
    _save_json_document(DATA_DIR / "starred_repos_random.json", random_repos)
    _save_document(DATA_DIR / "starred_repos_random.md", md_document_random)
    print(Fore.GREEN + "Done")

    print(Fore.YELLOW + "Generating contributors data...")

    md_document_contributors = build_contributors_markdown(
        contributors=contributors,
        document_date=document_date,
        config=markdown_config
    )

    print(Fore.YELLOW + "Saving document data...")
    _save_document(DATA_DIR / "starred_contributors.md", md_document_contributors)
    print(Fore.GREEN + "Done")
    return True


def _owner_records(repos, contributors):
    """Fall back to repository owner metadata instead of rendering API errors."""
    valid = {row["login"]: row for row in contributors if row.get("login") and row.get("html_url")}
    owners = {r["owner"]["login"]: r["owner"] for r in repos}
    return [
        valid[login] if login in valid and valid[login].get("id") == owner.get("id") else owner
        for login, owner in sorted(owners.items())
    ]


def generate_json_documents(create_new_version=False, rewrite_contributors=False):
    """Fetch GitHub data and generate JSON files with checkpoint/resume support."""
    print(Fore.GREEN + "Welcome to GitHub starred repos builder!")
    print(Fore.CYAN + f"See {GITHUB_REPO_URL} for details")

    headers = _get_github_headers()

    if rewrite_contributors:
        print(Fore.YELLOW + "--rewrite-contributors: forcing re-fetch of all contributors")
        # Clear contributor cache when rewrite is requested
        _save_contributor_cache({})

    # Try to load existing checkpoint state
    state = _load_generation_state()
    if state:
        print(Fore.CYAN + f"Resuming from checkpoint: phase={state.get('phase', 'unknown')}, repos={len(state.get('repos', []))}, contributors={len(state.get('contributors', []))}")

    # Initialize or restore state
    if state and state.get("phase") == "repos":
        starred_repos = state.get("repos", [])
        fetched_page = state.get("fetched_page", 1)
        last_page = state.get("last_page", False)
    else:
        starred_repos = []
        fetched_page = 1
        last_page = False

    if state and state.get("phase") in ("contributors", "done"):
        starred_repos = _public_repos(state.get("repos", []))
        fetched_page = state.get("fetched_page", 1)
        last_page = state.get("last_page", True)
        starred_owners = state.get("contributors", [])
        completed_owners = set(state.get("completed_owners", []))
    else:
        starred_owners = []
        completed_owners = set()

    # Phase 1: Fetch repositories with checkpointing
    if not last_page:
        print(Fore.YELLOW + "Fetching GitHub starred repos...")

        # Fetch first page if starting fresh
        if fetched_page == 1 and not starred_repos:
            print(Fore.BLUE + f"Pages fetched: {fetched_page}")
            fetched_result = fetch_starred_repos(headers=headers)
            starred_repos.extend(fetched_result["repos"])
            last_page = fetched_result["last_page"]

            # Save checkpoint after first page
            _save_generation_state({
                "phase": "repos",
                "repos": starred_repos,
                "fetched_page": fetched_page,
                "last_page": last_page,
                "contributors": [],
                "completed_owners": []
            })

        # Fetch remaining pages
        while not last_page:
            fetched_page += 1
            print(Fore.BLUE + f"Pages fetched: {fetched_page}")
            fetched_result = fetch_starred_repos(page=f"{fetched_page}", headers=headers)
            starred_repos.extend(fetched_result["repos"])
            last_page = fetched_result["last_page"]

            # Save checkpoint after each page
            _save_generation_state({
                "phase": "repos",
                "repos": starred_repos,
                "fetched_page": fetched_page,
                "last_page": last_page,
                "contributors": [],
                "completed_owners": []
            })

    starred_repos = _public_repos(starred_repos)
    if not starred_repos:
        print(Fore.RED + "No public repositories fetched. Keeping existing data.")
        return False
    print(Fore.CYAN + f"Repos fetched: {len(starred_repos)}")

    # Save repos JSON
    print(Fore.YELLOW + "Saving repos JSON data...")
    if create_new_version and not (state and state.get("phase") in ("contributors", "done")):
        snapshot_result = _save_previous_repos_snapshot()
        if snapshot_result is False:
            return False
    _save_json_document(STARRED_REPOS_JSON_PATH, starred_repos)
    print(Fore.GREEN + "Done")

    # Build list of unique owners
    starred_repos_sorted = sorted(starred_repos, key=lambda x: x['name'])
    starred_owners_names = []
    for repo in starred_repos_sorted:
        owner_login = str(repo["owner"]["login"])
        if owner_login not in starred_owners_names:
            starred_owners_names.append(owner_login)
    starred_owners_names.sort()

    # Thread-safe logging for parallel workers
    log_lock = threading.Lock()

    def log_info(msg):
        with log_lock:
            print(msg, flush=True)

    def log_error(msg):
        with log_lock:
            print(Fore.RED + msg, flush=True)

    def log_warn(msg):
        with log_lock:
            print(Fore.YELLOW + msg, flush=True)

    def log_debug(msg):
        with log_lock:
            print(Fore.CYAN + msg, flush=True)

    # Load contributor cache
    contributor_cache = _load_contributor_cache()
    log_info(f"Contributor cache loaded: {len(contributor_cache)} entries")

    # Phase 2: Fetch contributors with checkpointing (parallel with 4 workers)
    if not completed_owners or completed_owners != set(starred_owners_names):
        log_info("Generating contributors data...")
        log_info(f"Total unique owners: {len(starred_owners_names)}")

        # Determine which owners need fetching
        if rewrite_contributors:
            # Re-fetch all contributors, ignore cache
            owners_to_fetch = [o for o in starred_owners_names if o not in completed_owners]
            log_warn("Rewrite mode: fetching all contributors from API")
        else:
            # Use cached data where available, only fetch missing
            cached_count = 0
            owners_to_fetch = []

            for owner_login in starred_owners_names:
                if owner_login in completed_owners:
                    # Already fetched in this session (from checkpoint)
                    continue
                if owner_login in contributor_cache:
                    # Load from cache
                    cached_data = contributor_cache[owner_login]
                    starred_owners.append(cached_data)
                    completed_owners.add(owner_login)
                    cached_count += 1
                else:
                    # Not in cache, needs API fetch
                    owners_to_fetch.append(owner_login)

            if cached_count > 0:
                log_info(f"Loaded {cached_count} contributors from cache (skipped API calls)")
            log_info(f"Need to fetch {len(owners_to_fetch)} contributors from API")

        # Debug: check cache hit rate
        cache_hits = sum(1 for o in starred_owners_names if o in contributor_cache)
        log_debug(f"Cache coverage: {cache_hits}/{len(starred_owners_names)} ({100*cache_hits/len(starred_owners_names):.1f}%)")

        # Parallel fetching with ThreadPoolExecutor (4 workers)
        max_workers = 4
        log_info(f"Using {max_workers} parallel workers...")

        # Batched checkpoint: save every N contributors to reduce IO overhead
        CHECKPOINT_BATCH_SIZE = 10
        contributors_since_checkpoint = 0

        # Create a thread-safe wrapper for checkpoint saves
        state_lock = threading.Lock()

        def save_checkpoint_if_needed():
            """Save checkpoint if batch size reached, thread-safe."""
            nonlocal contributors_since_checkpoint
            with state_lock:
                contributors_since_checkpoint += 1
                if contributors_since_checkpoint >= CHECKPOINT_BATCH_SIZE:
                    _save_generation_state({
                        "phase": "contributors",
                        "repos": starred_repos,
                        "fetched_page": fetched_page,
                        "last_page": last_page,
                        "contributors": starred_owners,
                        "completed_owners": list(completed_owners)
                    })
                    contributors_since_checkpoint = 0

        def fetch_and_save(owner_login, idx, total):
            """Fetch single contributor and return (owner_login, data)."""
            log_info(f"Fetching contributor {idx}/{total}: {owner_login}")
            owner_data = fetch_contributor(owner_login, headers=headers)
            return owner_login, owner_data

        log_debug(f"Submitting {len(owners_to_fetch)} contributors to executor...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_owner = {
                executor.submit(fetch_and_save, owner, idx, len(owners_to_fetch)): (owner, idx)
                for idx, owner in enumerate(owners_to_fetch, 1)
            }
            log_debug(f"All {len(future_to_owner)} tasks submitted, waiting for completion...")

            # Process completed futures as they finish
            completed_count = 0
            for future in concurrent.futures.as_completed(future_to_owner):
                completed_count += 1
                owner_login, idx = future_to_owner[future]
                log_debug(f"Future {completed_count}/{len(future_to_owner)} completed: {owner_login}")
                try:
                    owner_login_result, owner_data = future.result()
                    if owner_data is not None:
                        starred_owners.append(owner_data)
                        # Update cache with new data
                        contributor_cache[owner_login_result] = owner_data
                    completed_owners.add(owner_login_result)
                except Exception as e:
                    log_error(f"Error fetching contributor {owner_login}: {e}")
                    completed_owners.add(owner_login)

                # Batched checkpoint save (thread-safe)
                save_checkpoint_if_needed()

            log_debug("All futures completed, executor shutting down...")

        # Final checkpoint save for any remaining contributors
        log_debug("All contributors fetched, saving final checkpoint...")
        if contributors_since_checkpoint > 0:
            with state_lock:
                _save_generation_state({
                    "phase": "contributors",
                    "repos": starred_repos,
                    "fetched_page": fetched_page,
                    "last_page": last_page,
                    "contributors": starred_owners,
                    "completed_owners": list(completed_owners)
                })
        else:
            log_debug("No remaining contributors since last checkpoint, skipping final checkpoint save")

        # Save contributor cache to disk
        log_debug("Saving contributor cache...")
        _save_contributor_cache(contributor_cache)
        log_info(f"Contributor cache saved: {len(contributor_cache)} entries")

    log_debug("Saving final contributors JSON...")
    _save_json_document(STARRED_CONTRIBUTORS_JSON_PATH, _owner_records(starred_repos, starred_owners))
    log_info("Done")

    # Clear checkpoint on successful completion
    log_debug("Clearing generation state...")
    _clear_generation_state()
    log_debug("Generation state cleared, returning success")
    return True


def generate_topics_json(
    repos_json_path=STARRED_REPOS_JSON_PATH,
    output_path=STARRED_TOPICS_JSON_PATH
):
    """Build data/starred_topics.json from starred repos data."""
    if not os.path.exists(repos_json_path):
        print(Fore.RED + f"Missing file: {repos_json_path}")
        return False

    print(Fore.YELLOW + "Generating topics data...")

    repos = _load_json_document(repos_json_path)
    topics_map = {}
    for repo in repos:
        topics = repo.get("topics") or []
        if not isinstance(topics, list):
            continue
        full_name = repo.get("full_name")
        html_url = repo.get("html_url")
        if not isinstance(full_name, str) or not isinstance(html_url, str):
            continue
        repo_entry = {"full_name": full_name, "html_url": html_url}
        for topic in topics:
            if not isinstance(topic, str):
                continue
            topic = topic.strip()
            if not topic:
                continue
            topics_map.setdefault(topic, []).append(repo_entry)

    topics_payload = []
    for topic in sorted(topics_map, key=lambda value: value.lower()):
        repos_list = topics_map[topic]
        seen = set()
        unique_repos = []
        for item in repos_list:
            key = (item["full_name"], item["html_url"])
            if key in seen:
                continue
            seen.add(key)
            unique_repos.append(item)
        unique_repos.sort(key=lambda item: item["full_name"].lower())
        topics_payload.append({"topic": topic, "repositories": unique_repos})

    _save_json_document(output_path, topics_payload)
    print(Fore.GREEN + "Done")
    return True


def generate_startme_html(
    topics_json_path=STARRED_TOPICS_JSON_PATH,
    output_path=STARRED_REPOS_HTML_PATH,
    columns=4
):
    """Build start.me-compatible HTML bookmarks from topics JSON."""
    if not os.path.exists(topics_json_path):
        print(Fore.RED + f"Missing file: {topics_json_path}")
        return False

    print(Fore.YELLOW + "Generating start.me bookmarks...")

    topics = _load_json_document(topics_json_path)
    if not isinstance(topics, list):
        print(Fore.RED + f"Invalid topics data in {topics_json_path}")
        return False

    filtered_topics = []
    for item in topics:
        if not isinstance(item, dict):
            continue
        topic_name = item.get("topic")
        repositories = item.get("repositories")
        if not isinstance(topic_name, str) or not isinstance(repositories, list):
            continue
        if len(repositories) <= 20:
            continue
        filtered_topics.append(
            {
                "topic": topic_name,
                "repositories": repositories
            }
        )

    filtered_topics.sort(key=lambda entry: entry["topic"].lower())
    for entry in filtered_topics:
        entry["repositories"] = sorted(
            entry["repositories"],
            key=lambda repo: str(repo.get("full_name", "")).lower()
        )

    timestamp = str(int(time.time()))

    def _escape(value):
        return (
            str(value)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    lines = [
        "<!DOCTYPE NETSCAPE-Bookmark-file-1>",
        "<!-- This is an automatically generated file.",
        "     It will be read and overwritten.",
        "     DO NOT EDIT! -->",
        '<META CONTENT="text/html; charset=UTF-8" HTTP-EQUIV="Content-Type">',
        "<TITLE>Bookmarks</TITLE>",
        "<H1>Bookmarks</H1>",
        "<DL><p>",
        (
            f'<DT><H3 FOLDED="true" PAGE="true" ADD_DATE="{timestamp}" '
            f'LAST_MODIFIED="{timestamp}">Starred Repositories</H3>'
        ),
        "<DL><p>"
    ]

    for entry in filtered_topics:
        topic_name = _escape(entry["topic"])
        lines.append(
            (
                f'<DT><H3 FOLDED="true" BOOKMARKS="true" FEEDS="false" '
                f'ADD_DATE="{timestamp}" LAST_MODIFIED="{timestamp}">'
                f'{topic_name}</H3>'
            )
        )
        lines.append("<DL><p>")
        for repo in entry["repositories"]:
            full_name = repo.get("full_name")
            html_url = repo.get("html_url")
            if not isinstance(full_name, str) or not isinstance(html_url, str):
                continue
            lines.append(
                (
                    f'<DT><A HREF="{_escape(html_url)}" '
                    f'ADD_DATE="{timestamp}" LAST_MODIFIED="{timestamp}">'
                    f"{_escape(full_name)}</A>"
                )
            )
        lines.append("</DL><p>")

    lines.append("</DL><p>")
    lines.append("</DL><p>")

    _save_document(output_path, "\n".join(lines))
    print(Fore.GREEN + "Done")
    return True


def generate_pdf_from_json(
    repos_json_path=STARRED_REPOS_JSON_PATH,
    contributors_json_path=STARRED_CONTRIBUTORS_JSON_PATH,
    output_path=None,
    include_new_version_section=False,
    previous_repos_json_path=STARRED_REPOS_PREVIOUS_JSON_PATH,
    preview=False
):
    """Generate the PDF from existing JSON files."""
    if not os.path.exists(repos_json_path):
        print(Fore.RED + f"Missing file: {repos_json_path}")
        return False
    contributors_json_path = _resolve_contributors_json_path(contributors_json_path)
    if not os.path.exists(contributors_json_path):
        print(Fore.RED + f"Missing file: {contributors_json_path}")
        return False

    repos = _load_json_document(repos_json_path)
    contributors = _load_json_document(contributors_json_path)
    newly_added_repos = None
    if include_new_version_section:
        previous_repos = []
        if os.path.exists(previous_repos_json_path):
            previous_repos = _load_json_document(previous_repos_json_path)
            if not isinstance(previous_repos, list):
                print(
                    Fore.RED
                    + f"Invalid previous repos data in {previous_repos_json_path}"
                )
                previous_repos = []
        else:
            print(
                Fore.YELLOW
                + f"Missing file: {previous_repos_json_path}. "
                "All repositories will be treated as newly added."
            )
        newly_added_repos = _get_newly_added_repositories(repos, previous_repos)
        print(Fore.CYAN + f"Newly added repositories: {len(newly_added_repos)}")

    document_date = f"Generated at: {datetime.now().date().strftime('%Y-%m-%d')}"
    if preview and output_path is None:
        output_path = DATA_DIR / "preview" / "preview.pdf"
    if output_path is None:
        date_stamp = datetime.now().strftime("%Y.%m.%d")
        output_path = os.path.join(
            PDF_OUTPUT_DIR,
            f"{PDF_NAME_PREFIX}{date_stamp}.pdf"
        )
    else:
        output_dir = os.path.dirname(output_path)
        if output_dir == "":
            output_path = os.path.join(PDF_OUTPUT_DIR, output_path)

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    pdf_name = os.path.basename(output_path)
    current_date = _parse_pdf_date_from_name(pdf_name) or datetime.now().date()
    current_count = len(repos)
    summary_entries = _load_repos_summary(REPOS_SUMMARY_PATH)
    if include_new_version_section:
        newly_added = len(newly_added_repos)
    else:
        previous_count = _get_previous_repos_count(summary_entries, current_date)
        if previous_count is None:
            newly_added = current_count
        else:
            newly_added = current_count - previous_count
            if newly_added < 0:
                newly_added = 0

    print(Fore.YELLOW + "Generating PDF document...")
    pdf_config = {
        "repos_header": {
            "header": MD_DOCUMENT_HEADER,
            "description_text": DESCRIPTION_TEXT,
            "generation_text": (
                "This document generated automatically. "
                "See project repository for details:"
            ),
            "repo_url": GITHUB_REPO_URL,
            "copyright_text": COPYRIGHT_TEXT,
            "copyright_bold": True,
            "copyright_link_prefix": "Substack: ",
            "copyright_link_text": "https://substack.com/@osintech",
            "copyright_link_url": "https://substack.com/@osintech",
            "warning_text": MD_DOCUMENT_WARNING
        },
        "contributors_header": {
            "header": MD_DOCUMENT_HEADER,
            "description_text": DESCRIPTION_TEXT,
            "generation_text": "This document generated automatically. See:",
            "repo_url": GITHUB_REPO_URL,
            "copyright_text": f"(c) @OSINTech, {CURRENT_YEAR}",
            "warning_text": MD_DOCUMENT_WARNING
        },
        "section_new_repos_title": "Newly Added Repositories",
        "section_repos_title": "Starred Repositories",
        "section_contributors_title": "Starred Contributors",
        "footer_text": COPYRIGHT_TEXT,
        "footer_show_page_number": True
    }
    success = save_pdf_from_data(
        output_path,
        repos,
        contributors,
        document_date,
        pdf_config,
        newly_added,
        newly_added_repos
    )
    if success and not preview:
        summary_entries = [
            entry
            for entry in summary_entries
            if entry["pdf"] != pdf_name
        ]
        summary_entries.append(
            {
                "pdf": pdf_name,
                "repos_count": current_count,
                "date": current_date
            }
        )
        _write_repos_summary(REPOS_SUMMARY_PATH, summary_entries)
    return success


def _parse_args(argv):
    """Parse CLI arguments and normalize the mode option."""
    parser = argparse.ArgumentParser(
        description="Build starred repos/contributors markdown and PDF documents."
    )
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--preview", action="store_true",
                        help="Use with -m pdf to write data/preview/preview.pdf without changing the issue history.")
    parser.add_argument(
        "--mode",
        "-m",
        choices=["json", "markdown", "pdf", "topics", "startme", "full"],
        default="full",
        help=(
            "json: generate json only; markdown: generate md only; pdf: generate pdf only; "
            "topics: generate topics only; startme: generate start.me bookmarks only; "
            "full: json then topics then markdown then pdf then startme."
        )
    )
    parser.add_argument(
        "--new-version",
        action="store_true",
        help=(
            "Save data/starred_repos.json as "
            "data/starred_repos_previous.json before update, and include newly added "
            "repositories section in PDF."
        )
    )
    parser.add_argument(
        "--rewrite-contributors",
        action="store_true",
        help=(
            "Force re-fetch all contributors from GitHub API, ignoring cache. "
            "By default, only contributors not in cache are fetched."
        )
    )
    if not argv:
        args, unknown = parser.parse_known_args([])
        args.mode = "full"
        return args

    args, unknown = parser.parse_known_args(argv)

    for arg in unknown:
        if arg.startswith("mode="):
            mode_value = arg.split("=", 1)[1].strip().lower()
            if mode_value not in {"json", "markdown", "pdf", "topics", "startme", "full"}:
                print(Fore.RED + f"Unknown mode: {mode_value}")
                sys.exit(2)
            args.mode = mode_value
            break

    return args


def _resolve_new_version_mode(args):
    """Resolve effective new-version behavior for the selected mode."""
    if args.new_version:
        return True
    if args.mode != "full":
        return False
    if not os.path.exists(STARRED_REPOS_JSON_PATH):
        print(
            Fore.YELLOW
            + (
                "Full mode detected without existing data/starred_repos.json. "
                "New version workflow skipped for this first run."
            )
        )
        return False
    print(
        Fore.CYAN
        + (
            "Full mode detected with existing data/starred_repos.json. "
            "New version workflow enabled automatically."
        )
    )
    return True


def main():
    """Run the builder based on CLI mode."""
    args = _parse_args(sys.argv[1:])
    if args.preview and args.mode != "pdf":
        sys.exit("--preview requires --mode pdf")
    DATA_DIR.mkdir(exist_ok=True)
    new_version_mode = _resolve_new_version_mode(args)

    if args.mode == "json":
        success = generate_json_documents(
            create_new_version=new_version_mode,
            rewrite_contributors=args.rewrite_contributors
        )
        if not success:
            sys.exit(1)
        return

    if args.mode == "markdown":
        success = generate_markdown_documents()
        if not success:
            sys.exit(1)
        return

    if args.mode == "pdf":
        success = generate_pdf_from_json(
            include_new_version_section=new_version_mode, preview=args.preview
        )
        if not success:
            sys.exit(1)
        return

    if args.mode == "topics":
        success = generate_topics_json()
        if not success:
            sys.exit(1)
        return

    if args.mode == "startme":
        success = generate_startme_html()
        if not success:
            sys.exit(1)
        return

    if args.mode == "full":
        success = generate_json_documents(
            create_new_version=new_version_mode,
            rewrite_contributors=args.rewrite_contributors
        )
        if not success:
            sys.exit(1)
        success = generate_topics_json()
        if not success:
            sys.exit(1)
        success = generate_markdown_documents()
        if not success:
            sys.exit(1)
        success = generate_pdf_from_json(
            include_new_version_section=new_version_mode
        )
        if not success:
            sys.exit(1)
        success = generate_startme_html()
        if not success:
            sys.exit(1)
        return

    print(Fore.RED + f"Unsupported mode: {args.mode}")
    sys.exit(2)


if __name__ == '__main__':
    main()
