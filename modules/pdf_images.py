"""Place the OSINTech lockup beside the first-page credits."""

from PIL import Image


def _draw_header_image(pdf, image_path, y_top, text_width, max_width, line_height):
    """Align visible artwork with the right text edge, preserving its aspect ratio."""
    available = max_width - text_width - 2 * pdf.c_margin - 3
    if available <= 0:
        return
    with Image.open(image_path) as source:
        logo = source.crop(source.getbbox())
    # The two credit lines have a 1 mm gap. Center the mark on both lines.
    center = y_top + line_height + 0.5
    width = min(available, 9.2 * logo.width / logo.height)
    height = width * logo.height / logo.width
    right = pdf.l_margin + max_width - pdf.c_margin
    pdf.image(logo, x=right - width, y=center - height / 2, w=width, h=height)
