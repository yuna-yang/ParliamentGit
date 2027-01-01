"""The title of a dossier, short enough for the title of a page."""
import re

from django import template

register = template.Library()

MAX = 70
KIND = re.compile(r"(?:Wetsvoorstel|Wetsontwerp|Voorstel van (?:resolutie|bijzondere wet|verklaring)|Voorstel|Resolutie|Wijziging)\b")
# The words that open the purpose of a bill. Most titles start with the law that is changed ("Wetsvoorstel tot wijziging
# van de wet van 15 december 1980 ..."): cut there, hundreds of bills would have the same title.
PURPOSE = re.compile(r"(?:,\s*|\s)(teneinde|(?:voor )?wat|met het oog op|inzake|met betrekking tot|om (?=.* te )|aangaande|omtrent)\b")
PURPOSE_FROM = 35  # earlier than this it is the beginning of the title, which is shown as it is
# A title does not end on one of these.
SMALL_WORDS = re.compile(r"(?:\s(?:de|het|een|der|van|voor|en|of|in|op|te|tot|met|aan|bij|door|over|om|tussen|betreffende))+$")


def _cut(text: str, length: int) -> str:
    if len(text) <= length:
        return text
    words = text[:length].rsplit(" ", 1)[0]
    return SMALL_WORDS.sub("", words.rstrip(" ,;:(-")).rstrip(" ,;:(-") + "…"


@register.filter
def short_title(title: str) -> str:
    """The title in its own words, at most MAX characters; what is left out is marked with an ellipsis."""
    title = " ".join(title.split()).rstrip(".")
    if len(title) <= MAX:
        return title
    kind = KIND.match(title)
    found = [m for m in PURPOSE.finditer(title) if m.start() >= PURPOSE_FROM]
    if kind and found:
        purpose = next((m for m in found if m.group(1) == "teneinde"), found[-1])
        head = f"{kind.group(0)} … "
        return head + _cut(title[purpose.start(1):], MAX - len(head))
    return _cut(title, MAX)
