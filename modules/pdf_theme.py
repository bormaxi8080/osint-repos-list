"""Shared print colors in FPDF channel order."""
import json
from pathlib import Path

theme = json.loads(Path(__file__).with_name('print.json').read_text())
colors = theme['colors']
INK = tuple(bytes.fromhex(colors[theme['print']['body']][1:]))
LINK = tuple(bytes.fromhex(colors[theme['print']['heading']][1:]))
RULE = tuple(bytes.fromhex(colors['caption'][1:]))
