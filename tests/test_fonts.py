import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from modules import font_assets
from modules.pdf_fonts import OSINTPDF, _configure_pdf_fonts, _set_pdf_font
from modules.pdf_sanitize import _sanitize_pdf_text


class Typography(unittest.TestCase):
    def test_only_approved_fonts(self):
        files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
        fonts = {f for f in files if f.lower().endswith((".ttf", ".otf", ".ttc", ".woff", ".woff2"))}
        expected = {"fonts/" + n for n in font_assets.manifest() if n not in font_assets.CJK}
        self.assertEqual(fonts, expected)
        font_assets.prepare(bundled_only=True)
        for name in ("noto-fonts-OFL.txt", "noto-cjk-OFL.txt", "COPYRIGHT.txt"):
            self.assertIn("fonts/" + name, files)

    def test_reject_changed_bytes(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "font.ttf"
            path.write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                font_assets.verify(path, "0" * 64)

    def test_multilingual_pdf(self):
        pdf = OSINTPDF()
        _configure_pdf_fonts(pdf)
        pdf.add_page()
        for bold in (False, True):
            _set_pdf_font(pdf, bold)
            for sample in ("Поиск", "情報収集", "中文", "한글", "العربية", "भारत", "⋮"):
                text = _sanitize_pdf_text(sample, pdf)
                self.assertEqual(text, sample)
                self.assertGreater(pdf.get_string_width(text), 0)
                pdf.cell(0, 8, text=text, new_x="LMARGIN", new_y="NEXT")
        self.assertFalse(pdf.unsupported)
        _sanitize_pdf_text(chr(0x10ffff), pdf)
        self.assertIn(0x10ffff, pdf.unsupported)
        raw = bytes(pdf.output())
        self.assertIn(b"NotoSans", raw)
        self.assertNotIn(b"Arial", raw)
