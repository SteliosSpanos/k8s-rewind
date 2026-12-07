from html.parser import HTMLParser

_SKIP = {"script", "style"}


class _TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in _SKIP:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag.lower() in _SKIP and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)


def html_to_text(html: str | None, max_chars: int = 2000) -> str:
    """Plain text from an HTML fragment. Never store or forward raw HTML"""
    if not html:
        return ""

    collector = _TextCollector()
    collector.feed(html)
    collector.close()

    # Turns every space/tab/newline into one space
    return " ".join(" ".join(collector.parts).split())[:max_chars]
