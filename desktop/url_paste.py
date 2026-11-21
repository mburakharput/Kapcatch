"""Plain-text URL input for the batch page, including rich browser hyperlinks.

Browsers may copy a hyperlink as text/plain=<video title> and text/html=<a
href=...>. QTextEdit's default rich paste displays the title, silently losing
its destination. This widget deliberately keeps only the real link URLs.
"""
from html.parser import HTMLParser
from urllib.parse import urlsplit

from PySide6.QtWidgets import QTextEdit


class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != 'a':
            return
        href = dict(attrs).get('href')
        if isinstance(href, str) and href.lower().startswith(('https://', 'http://')):
            self.links.append(href)


def clipboard_urls(mime) -> str | None:
    """Extract URLs without interpreting link labels as separate URLs.

    Prefer explicit URL clipboard formats, then visible URL text. For rich
    browser links where plain text is the title, recover the hyperlink target.
    Returns None for ordinary text, allowing it to be inserted as plain text.
    """
    if mime.hasUrls():
        links = [url.toString() for url in mime.urls()
                 if url.scheme().lower() in ('https', 'http')]
        if links:
            return '\n'.join(links)
    plain = mime.text() if mime.hasText() else ''
    if 'https://' in plain or 'http://' in plain:
        # Preserve full pasted URLs and their original line/space separators.
        return plain
    if mime.hasHtml():
        parser = _LinkParser()
        parser.feed(mime.html())
        parser.close()
        if parser.links:
            return '\n'.join(dict.fromkeys(parser.links))
    return None


class BatchUrlTextEdit(QTextEdit):
    """Paste browser hyperlinks as actual URLs, never as rich linked titles."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptRichText(False)

    def insertFromMimeData(self, source):
        links = clipboard_urls(source)
        if links is None and not source.hasText():
            super().insertFromMimeData(source)
            return
        pasted = links if links is not None else source.text()
        cursor = self.textCursor()
        # If the cursor is already after an URL, the next paste begins on a
        # fresh line instead of concatenating two media links.
        if pasted and cursor.positionInBlock() and not cursor.hasSelection():
            before = cursor.block().text()[:cursor.positionInBlock()]
            if before.strip() and not before.endswith((' ', '\t', '\n')):
                pasted = '\n' + pasted
        # Leave the cursor ready on the next line after pasted URL(s).
        if pasted and ('http://' in pasted or 'https://' in pasted):
            pasted = pasted.rstrip('\r\n') + '\n'
        cursor.insertText(pasted)
        self.setTextCursor(cursor)
