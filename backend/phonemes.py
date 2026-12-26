"""Pronunciation tags in spoken text.

The rules in knowledge/ (e.g. knowledge/mma/russian/tts_rules.md) fix some
stresses with an SSML IPA phoneme, written right in the text:

    <phoneme alphabet="ipa" ph="ˈvolkəf">Волков</phoneme>

Azure TTS gets the tag as real SSML (everything else is escaped); Piper and
length estimates get just the word inside it.
"""

from __future__ import annotations

import re
from typing import Callable
from xml.sax.saxutils import escape, quoteattr

PHONEME_RE = re.compile(
    r"""<phoneme\b[^>]*?\bph\s*=\s*(["'])(?P<ph>[^"'<>]*)\1[^>]*>(?P<word>[^<]*)</phoneme>""",
    re.IGNORECASE,
)


def plain(text: str) -> str:
    """The text with every phoneme tag replaced by the word inside it."""
    return PHONEME_RE.sub(lambda m: m.group("word"), text)


def to_ssml(text: str, transform: Callable[[str], str] = lambda s: s) -> str:
    """Escaped SSML for `text`, keeping its phoneme tags as real tags.
    `transform` (e.g. adding ё) runs on the plain text only, never inside
    a tag."""
    parts = []
    last = 0
    for match in PHONEME_RE.finditer(text):
        parts.append(escape(transform(text[last:match.start()])))
        parts.append(
            f'<phoneme alphabet="ipa" ph={quoteattr(match.group("ph"))}>'
            f'{escape(match.group("word"))}</phoneme>'
        )
        last = match.end()
    parts.append(escape(transform(text[last:])))
    return "".join(parts)
