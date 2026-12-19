"""Typography shared by PDF layout, measurement and rendering."""
import re

from .pdf_theme import INK, LINK, RULE
from .font_assets import ROOT, prepare
from .pdf_fpdf import FPDF

FALLBACKS = (
    "SC", "KR", "NotoSansArabic-Regular", "Devanagari", "NotoSansSymbols2-Regular",
    "NotoSansSymbols-Regular", "Math", "Samaritan", "CanadianAboriginal",
    "EgyptianHieroglyphs",
)
COMPLEX = re.compile(r"[\u0600-\u06ff\u0900-\u097f]")


def _configure_pdf_fonts(pdf):
    prepare(download=True)
    pdf.add_font("NotoSans", fname=ROOT / "NotoSans-Regular.ttf")
    pdf.add_font("NotoSans", style="B", fname=ROOT / "NotoSans-Bold.ttf")
    for family in FALLBACKS:
        pdf.add_font(family, fname=ROOT / (family + ".ttf"))
    pdf.set_fallback_fonts(list(FALLBACKS), exact_match=False)
    pdf.coverage = set().union(*(font.cmap for font in pdf.fonts.values()))
    pdf.unsupported = set()


def _set_pdf_font(pdf, bold=False, size=11):
    pdf.set_font("NotoSans", style="B" if bold else "", size=size)


if FPDF is not None:
    class OSINTPDF(FPDF):
        """FPDF subclass with a standard footer."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.set_text_color(*INK)
            self.home_link = self.add_link(page=1)
            self.footer_text = ""
            self.footer_show_page_number = True

        # Measure and draw complex scripts with the same shaping settings.
        def get_string_width(self, s, *args, **kwargs):
            if not COMPLEX.search(s):
                return super().get_string_width(s, *args, **kwargs)
            previous = self.text_shaping
            self.set_text_shaping(True)
            try:
                return super().get_string_width(s, *args, **kwargs)
            finally:
                self.text_shaping = previous

        def cell(self, w=None, h=None, text="", *args, **kwargs):
            if not COMPLEX.search(text):
                return super().cell(w, h, text, *args, **kwargs)
            previous = self.text_shaping
            self.set_text_shaping(True)
            try:
                return super().cell(w, h, text, *args, **kwargs)
            finally:
                self.text_shaping = previous

        def header(self):
            self.set_fill_color(*LINK)
            self.rect(self.l_margin, 5, 18, 1.3, 'F')
            self.set_draw_color(*RULE)
            self.line(self.l_margin+20, 5.65, self.w-self.r_margin, 5.65)

        def footer(self):
            footer_text = getattr(self, "footer_text", "")
            show_page_number = getattr(self, "footer_show_page_number", True)
            if not footer_text and not show_page_number:
                return

            self.set_y(-12)
            self.set_draw_color(*RULE)
            self.line(self.l_margin, self.h-13, self.w-self.r_margin, self.h-13)
            if footer_text:
                _set_pdf_font(self, bold=False, size=9)
                self.set_text_color(*INK)
                self.cell(0, 10, text=footer_text, align="L", link=self.home_link)

            if show_page_number:
                page_no = str(self.page_no())
                self.set_y(-12)
                _set_pdf_font(self, bold=True, size=9)
                self.set_text_color(*INK)
                self.cell(0, 10, text="OSINTech   /   " + page_no, align="R", link=self.home_link)
else:
    OSINTPDF = None
