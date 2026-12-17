"""Validate bundled Noto fonts and cache the two large CJK files."""
import argparse
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1] / "fonts"
CJK = {"SC.ttf", "KR.ttf"}


def manifest():
    result = {}
    for line in (ROOT / "checksums.sha256").read_text(encoding="utf-8").splitlines():
        digest, name, url = line.split()
        if (Path(name).name != name or not name.endswith(".ttf") or name in result
                or not url.startswith("https://raw.githubusercontent.com/notofonts/")):
            raise ValueError("Invalid Noto manifest")
        result[name] = digest, url
    return result


def verify(path, expected):
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Invalid font checksum for {path.name}")


def prepare(download=False, bundled_only=False):
    for name, (digest, url) in manifest().items():
        path = ROOT / name
        if name in CJK and not path.exists():
            if bundled_only:
                continue
            if not download:
                raise FileNotFoundError("Run python -m modules.font_assets --download first")
            with NamedTemporaryFile(dir=ROOT, delete=False) as target:
                tmp = Path(target.name)
            try:
                with urlopen(url, timeout=120) as response:
                    tmp.write_bytes(response.read(32 * 1024 * 1024))
                verify(tmp, digest)
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
        verify(path, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    prepare(download=args.download)
    print("Noto checksums verified")
