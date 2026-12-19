import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import builder


class Layout(unittest.TestCase):
    def test_release(self):
        self.assertIn("## [" + builder.VERSION + "]", (builder.ROOT / "CHANGELOG.md").read_text())
        for key in dir(builder):
            if key.endswith("_PATH") or key == "PDF_OUTPUT_DIR":
                self.assertEqual(getattr(builder, key).parent, builder.DATA_DIR)

    def test_api_errors_never_become_empty_owner_cards(self):
        owner = {"login": "example", "id": 42, "html_url": "https://example.com"}
        repos = [{"owner": owner}] * 2
        for row in ({"message": "Not Found"}, dict(owner, id=1)):
            self.assertEqual(builder._owner_records(repos, [row]), [owner])
        full = dict(owner, name="Example")
        self.assertEqual(builder._owner_records(repos, [full]), [full])

    def test_public_files(self):
        allowed = {"repos_summary.json", "starred_repos_random.json",
                   "starred_repos_random.md", "ai_github_indexer_architecture.pdf"}
        tracked = subprocess.check_output(["git", "ls-files", "data"]).decode().splitlines()
        self.assertEqual(set(tracked) - {"data/starred_repos_random.pdf"}, {"data/" + n for n in allowed})
        sample = json.loads((builder.DATA_DIR / "starred_repos_random.json").read_text())
        self.assertEqual(builder._public_repos(sample), sample)
        self.assertFalse(builder._public_repos([{"private": True}, {}, {"private": False, "visibility": "internal"}]))

    def test_offline_outputs_from_another_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            data = root / "data"
            data.mkdir(parents=True)
            (root / "img").mkdir()
            for name in ("builder.py", "VERSION", "img/lockup-on-light.png"):
                shutil.copyfile(builder.ROOT / name, root / name)
            shutil.copytree(builder.ROOT / "modules", root / "modules")
            (root / "fonts").symlink_to(builder.ROOT / "fonts", target_is_directory=True)
            sample = json.loads((builder.DATA_DIR / "starred_repos_random.json").read_text())
            (data / "starred_repos.json").write_text(json.dumps(sample[:2]))
            (data / "starred_repos_previous.json").write_text(json.dumps(sample[:1]))
            (data / "starred_contributors.json").write_text("[]")
            for mode in ("topics", "startme", "markdown", "pdf"):
                cmd = [sys.executable, "-B", str(root / "builder.py"), "-m", mode]
                if mode == "pdf":
                    cmd.extend(["--preview", "--new-version"])
                subprocess.run(cmd, cwd=tmp, check=True, stdout=subprocess.PIPE)
            for name in ("starred_repos.html", "starred_topics.json", "starred_repos.md",
                         "starred_repos_random.json", "starred_repos_random.md",
                         "starred_contributors.md", "preview/preview.pdf"):
                self.assertTrue((data / name).stat().st_size)
            raw = (data / "preview/preview.pdf").read_bytes()
            self.assertIn(b"/Width 1264", raw)
            self.assertIn(b"/Height 222", raw)
            self.assertFalse((data / "pdf").exists())
            self.assertFalse((data / "repos_summary.json").exists())
            self.assertEqual(list(Path(tmp).iterdir()), [root])
