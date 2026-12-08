"""Local SVG cover artwork generated from book catalog details."""

import textwrap
from html import escape
from typing import List

from app.models import Book

PALETTES = (
    ("#3157a4", "#70d6c5"),
    ("#7656d6", "#ffd166"),
    ("#0d756d", "#8ce0d4"),
    ("#b64f66", "#ffd1a8"),
    ("#a85e16", "#ffe08a"),
)


def _wrapped_lines(value: str, width: int, max_lines: int) -> List[str]:
    lines = textwrap.wrap(value.strip(), width=width, break_long_words=True)
    if not lines:
        return ["Unknown"]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = textwrap.shorten(lines[-1], width=width, placeholder="...")
    return lines


def _render_lines(lines: List[str], x: int, line_height: int) -> str:
    return "".join(
        f'<tspan x="{x}" dy="{0 if index == 0 else line_height}">{escape(line)}</tspan>'
        for index, line in enumerate(lines)
    )


def render_book_cover(book: Book) -> str:
    """Create a 2:3 placeholder cover without external images or services."""
    category = (book.book_type or "Library").strip() or "Library"
    palette_index = sum(ord(char) for char in category.casefold()) % len(PALETTES)
    background, accent = PALETTES[palette_index]
    title = (book.title or "").strip() or "Untitled"
    author = (book.author or "").strip() or "Unknown author"
    title_lines = _wrapped_lines(title, width=20, max_lines=4)
    author_lines = _wrapped_lines(author, width=23, max_lines=2)
    title_markup = _render_lines(title_lines, x=22, line_height=25)
    author_markup = _render_lines(author_lines, x=22, line_height=15)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="200" height="300" viewBox="0 0 200 300" role="img">
<title>{escape(title)} by {escape(author)}</title>
<defs><linearGradient id="cover" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{background}"/><stop offset="1" stop-color="#172554"/></linearGradient></defs>
<rect width="200" height="300" rx="8" fill="url(#cover)"/>
<rect x="10" y="10" width="180" height="280" rx="5" fill="none" stroke="#ffffff" stroke-opacity=".38"/>
<rect x="16" y="18" width="4" height="264" rx="2" fill="{accent}"/>
<circle cx="160" cy="52" r="23" fill="{accent}" fill-opacity=".72"/>
<path d="M137 52h46M160 29v46" stroke="#ffffff" stroke-opacity=".42" stroke-width="2"/>
<text x="22" y="44" fill="#ffffff" fill-opacity=".82" font-family="Arial,sans-serif" font-size="9" font-weight="700" letter-spacing="1.5">LIBRARY EDITION</text>
<text x="22" y="102" fill="#ffffff" font-family="Georgia,serif" font-size="17" font-weight="700">{title_markup}</text>
<path d="M22 208h58" stroke="{accent}" stroke-width="3" stroke-linecap="round"/>
<text x="22" y="242" fill="#ffffff" fill-opacity=".9" font-family="Arial,sans-serif" font-size="10">{author_markup}</text>
<text x="22" y="280" fill="{accent}" font-family="Arial,sans-serif" font-size="9" font-weight="700">{escape(category.upper())}</text>
</svg>"""
