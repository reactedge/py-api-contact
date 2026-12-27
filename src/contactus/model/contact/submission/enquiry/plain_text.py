import re
from html.parser import HTMLParser


class PlainText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._parts: list[str] = []
        self._hidden = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self._hidden = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self._hidden = False

    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self._parts.append(data)

    def handle_entityref(self, name: str) -> None:
        self.handle_data(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.handle_data(f"&#{name};")

    @classmethod
    def clean(cls, value: str) -> str:
        parser = cls()
        parser.feed(value)
        parser.close()
        return "".join(parser._parts)

    @classmethod
    def single_line(cls, value: str) -> str:
        return re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", cls.clean(value)).strip()

    @classmethod
    def multiline(cls, value: str) -> str:
        text = cls.clean(value).replace("\r\n", "\n").replace("\r", "\n")
        return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text).strip()
