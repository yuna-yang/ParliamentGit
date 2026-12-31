"""Glyphs for which a PDF names no letter (fix item PDF-6).

pdfminer writes "(cid:N)" for a glyph of a font that has no ToUnicode map and no usable character map of its own (or
whose map lacks that glyph). `recover` gives the few such glyphs their character where the file itself shows which one
it is, and leaves every other one as it is; legislation.pdftext stores those as not text, never as letters:

* a glyph of an embedded TrueType program that has no outline prints nothing: it is a space (a layout program draws the
  space glyph of a font that maps no character);
* a Wingdings or Symbol bullet, box, tick or arrow. Its outline is compared with that of the glyph the font's own
  character map gives for a code (the digests below), and the code is read from the published tables: Unicode Technical
  Committee L2/12-368 (ISO/IEC JTC1/SC2/WG2 N4384), "Status of encoding of Wingdings and Webdings Symbols", 2012, for
  Wingdings; Unicode Consortium, "Adobe Symbol Encoding to Unicode", table version 1.0 of 12 July 2011
  (https://www.unicode.org/Public/MAPPINGS/VENDORS/ADOBE/symbol.txt), for the Symbol bullet at 0xB7. A font whose own
  map or ToUnicode gives such a code as a private-use character (U+F0xx) is read by the same tables.

The character stored is the plain one of the same kind, which readers' fonts hold: a bullet for the round, square and
diamond bullets, the ballot boxes for the boxes, a plain arrow for the arrows (an arrow can stand inside a sentence,
where a bullet would change what it says), the tick and the cross as such. No glyph table is guessed for a text font
(Calibri, Cambria, Source Sans Pro): their glyphs stay without letters.

Two kinds of letters a file does name are not letters either (fix item PDF-10), and nothing is guessed for them:

* a private-use character that none of the tables above knows: only the maker of the font can say what it stands for
  (56K1641001, a form whose fonts give U+F065 for every "e");
* every letter of a font whose table contradicts its own glyphs: it names a space for glyphs that draw something
  (56K1626001 pp. 96-102: the "e" is a space and the space an "n"). See `false_table`.

Only digests of outlines are held here, computed from the Wingdings and Symbol fonts of Windows; no font data.
"""
from __future__ import annotations

import hashlib
import re
import struct
import unicodedata

CID = re.compile(r"\(cid:\d+\)")  # pdfminer's text for a glyph the font maps to no character
_SUBSET = re.compile(r"^[A-Z]{6}\+")  # the tag of an embedded subset, random per file
_PRIVATE = (0xF020, 0xF0FF)  # where a symbol font's own codes are put in Unicode's private use area
_UNKNOWN = "(cid:%d)"  # for a letter that cannot be known: what pdfminer itself writes for a glyph without a character
_DEPTH = 5  # of composite glyphs built from composite glyphs

# Wingdings code -> the character stored. The published character of each code is named after it.
WINGDINGS = {
    0x6C: "\u2022",  # medium black circle
    0x6E: "\u2022",  # black medium square
    0x6F: "\u2610",  # medium white square
    0x70: "\u2610",  # bold white square
    0x71: "\u2610",  # lower right shadowed white square
    0x72: "\u2610",  # upper right shadowed white square
    0x75: "\u2022",  # black diamond
    0x76: "\u2022",  # black diamond minus white x
    0x97: "\u2022",  # north west pointing bud
    0x9A: "\u2022",  # heavy north east pointing bud
    0x9E: "\u2022",  # bullet operator
    0x9F: "\u2022",  # bullet
    0xA7: "\u2022",  # black small square
    0xA8: "\u2610",  # light white square
    0xD7: "\u2190",  # three-D top-lighted leftwards arrowhead
    0xD8: "\u2192",  # three-D top-lighted rightwards arrowhead
    0xDF: "\u2190",  # wide-headed leftwards barb arrow
    0xE0: "\u2192",  # wide-headed rightwards barb arrow
    0xE8: "\u2192",  # wide-headed rightwards heavy barb arrow
    0xEF: "\u2190",  # leftwards white arrow
    0xF0: "\u2192",  # rightwards white arrow
    0xFB: "\u2717",  # ballot bold script x
    0xFC: "\u2713",  # check mark
    0xFD: "\u2612",  # ballot box with bold script x
    0xFE: "\u2611",  # ballot box with bold check
}
# Symbol code -> the character stored (Adobe Symbol encoding)
SYMBOL = {
    0x2D: "\u2212",  # minus sign (the dash of a list)
    0xB7: "\u2022",  # bullet
}
_TABLES = {"wingdings": WINGDINGS, "symbol": SYMBOL}

# outline digest (see TrueType.outline_digest) -> (font family, code), of the glyphs of wingding.ttf and symbol.ttf
# (both version 5.01) that the tables above name.
OUTLINES: dict[str, tuple[str, int]] = {
    "5f65e68ab4d6742b1267c805a54a00cd3b3b986ea085e237abd91a26140df8c8": ("wingdings", 0x6C),
    "cd8031c9484babc1e63660f61309488959b2f7318e07d904a987c8d63d4b0807": ("wingdings", 0x6E),
    "d39008761978b2d5d4f8dbdcd0ad086764fc71f62e38eba165b73b57b04a1afe": ("wingdings", 0x6F),
    "c9c79d24236d497c562e738790ccbed7a449792db846a0e367add9951461df0a": ("wingdings", 0x70),
    "c4af385b6a8705d90f56bf4b1b7d7228119c74816b5a2007dd6b1c93f3a43fb4": ("wingdings", 0x71),
    "19c616e7f0dc5e738e849decbabe65c4c912d4c98d9ac62387502a63c6688038": ("wingdings", 0x72),
    "b5ef104e616fa14010fb3e6544edd9055b6cd4cb3020d7ddfcd04d5f51a7d513": ("wingdings", 0x75),
    "3beaf11bb6cf7bb5df0ba8c3b1f76a8222afbd48f0a14f69d438a86d2ae17b34": ("wingdings", 0x76),
    "e326f44dbda1d1c95208848969a86b74c83225dd036285807289b436c5fcd9d0": ("wingdings", 0x97),
    "767fb97655cc046c287fcc66702afda64f2d0e5fdce5a1dc7091811154130a3c": ("wingdings", 0x9A),
    "34bc048347134a4fa6e9dad8d99e44bb43f63e4508d81d68357a3976fbe438ab": ("wingdings", 0x9E),
    "a4316e7c845147555e5cadbacd6c7f0950321b8996e8536804d4ca5282a90e5d": ("wingdings", 0x9F),
    "ce58281311c94715d84ab89b8df74db14ad59cc21d6bc25cb1add8c1ba1fdd53": ("wingdings", 0xA7),
    "820e837134c9dc78e26bfe2b9fe1c7c882b22ced7229ca113b1161b4872249b6": ("wingdings", 0xA8),
    "84b9e7e734921b90cfc94d1a82fbd9e54bdcd751b1fcd798a93aea028f4db60a": ("wingdings", 0xD7),
    "c9aa8c26251870cf98707de47b8cbcf94214a8baf03c4902e62cca9e47163a5b": ("wingdings", 0xD8),
    "36e1f36786d0fb0761e2f7328f7abd41cba3f55ed8331d3d5ab289262eed837b": ("wingdings", 0xDF),
    "2819ddec837f33fab26dfafa29941432804bc8bdef52b84a50e28ab522f070ee": ("wingdings", 0xE0),
    "46eab4619b53d4959c5dd7f23edb7cb3ad8357cbb97b8c6b0b4e90d17313c40f": ("wingdings", 0xE8),
    "b6a665cc8b16af08413786032d907232455a118dd6ab1bf391ba8ff431b50f54": ("wingdings", 0xEF),
    "b78169bfb8be8d7a30ead1db80117742f01b28e36584c1fb9d9e1d864f3cddc7": ("wingdings", 0xF0),
    "0f78df80f220474b2871f4d3fcb78c91bd57fd3fd18260315b2a70d15b173e8f": ("wingdings", 0xFB),
    "af937c6c56419f661da267ab21af85320a8841ed68a003b8614a660d3599ee0a": ("wingdings", 0xFC),
    "e6738a74a4fc215f37bfc66ae6aab46ff6bdecb5c0633e63ee26398996855688": ("wingdings", 0xFD),
    "f98529f1c99ac0cefdf770b9b01b8052e89810d40619f5786d4965744e76f329": ("wingdings", 0xFE),
    "9d1da14255a5746b8b5d10fc482dc3086a1874e9b1f508d7989e74ea9d1a9c16": ("symbol", 0xB7),
    "b51bbbf930d4b8b1b908b4b347d83531080660e0b4258183f1cd13886eeab810": ("symbol", 0x2D),
}


def font_name(name: str) -> str:
    """The name of a font as a reader can use it: without the tag of the subset."""
    return _SUBSET.sub("", name)


def family(name: str) -> str:
    """"wingdings", "symbol" or "" for any other font (Wingdings 2 and 3 and Webdings have other tables)."""
    plain = font_name(name).lower().replace(" ", "").split(",")[0]
    return {"wingdings": "wingdings", "wingdings-regular": "wingdings", "symbol": "symbol", "symbolmt": "symbol"}.get(plain, "")


class TrueType:
    """The outlines of an embedded TrueType program. Raises ValueError when its tables cannot be read."""

    def __init__(self, data: bytes):
        try:
            count = struct.unpack(">H", data[4:6])[0]
            tables = {}
            for i in range(count):
                tag, _, offset, length = struct.unpack(">4sLLL", data[12 + 16 * i:28 + 16 * i])
                tables[tag] = data[offset:offset + length]
            glyphs = struct.unpack(">H", tables[b"maxp"][4:6])[0]
            long = struct.unpack(">h", tables[b"head"][50:52])[0]
            if long:
                offsets = struct.unpack(">%dL" % (glyphs + 1), tables[b"loca"][:4 * (glyphs + 1)])
            else:
                offsets = [2 * v for v in struct.unpack(">%dH" % (glyphs + 1), tables[b"loca"][:2 * (glyphs + 1)])]
            self.offsets, self.glyf = offsets, tables[b"glyf"]
        except (struct.error, KeyError) as exc:
            raise ValueError(f"not a TrueType program with outlines: {type(exc).__name__}: {exc}") from exc

    def glyph(self, gid: int) -> bytes | None:
        """The outline data of a glyph: empty for one that paints nothing, None for a glyph the program does not hold."""
        if not 0 <= gid < len(self.offsets) - 1:
            return None
        start, end = self.offsets[gid], self.offsets[gid + 1]
        if not start <= end <= len(self.glyf):
            return None
        return self.glyf[start:end]

    def draws(self, gid: int) -> bool | None:
        """Whether a glyph leaves ink: its outline encloses an area (some fonts give a thin space an outline of no
        area). None for a glyph the program does not hold."""
        data = self.glyph(gid)
        if data is None:
            return None
        if len(data) < 10:
            return False
        contours, x0, y0, x1, y1 = struct.unpack(">5h", data[:10])
        return contours != 0 and x1 > x0 and y1 > y0

    def outline_digest(self, gid: int, depth: int = 0) -> str | None:
        """SHA-256 of a glyph's outline. A composite glyph names its parts by their number, which a subset may change:
        each part stands in the digest by its own digest. None when the glyph cannot be read."""
        data = self.glyph(gid)
        if not data or depth > _DEPTH:
            return None
        if len(data) < 10 or struct.unpack(">h", data[:2])[0] >= 0:
            return hashlib.sha256(data).hexdigest()
        parts, at = [data[:10]], 10
        while True:
            if at + 4 > len(data):
                return None
            flags, part = struct.unpack(">HH", data[at:at + 4])
            size = (4 if flags & 0x0001 else 2) + (2 if flags & 0x0008 else 4 if flags & 0x0040 else 8 if flags & 0x0080 else 0)
            digest = self.outline_digest(part, depth + 1)
            if digest is None or at + 4 + size > len(data):
                return None
            parts += [data[at:at + 2], data[at + 4:at + 4 + size], digest.encode()]
            at += 4 + size
            if not flags & 0x0020:  # no further part
                return hashlib.sha256(b"".join(parts) + data[at:]).hexdigest()


def _program(font, spec: dict) -> tuple[TrueType, object] | None:
    """(the TrueType program of a CID font, its CID to glyph map or None for the identity) when the font embeds one
    whose glyphs can be found by CID; else None."""
    from pdfminer.pdftypes import PDFStream, dict_value, list_value, resolve1

    if not hasattr(font, "cidcoding"):  # a simple font: its codes go to glyphs through its own encoding
        return None
    if "DescendantFonts" in spec:
        spec = dict_value(list_value(spec["DescendantFonts"])[0])
    descriptor = dict_value(spec.get("FontDescriptor", {}))
    if "FontFile2" not in descriptor:
        return None
    mapping, file = resolve1(spec.get("CIDToGIDMap")), resolve1(descriptor["FontFile2"])
    if not isinstance(file, PDFStream):  # it names an object the file does not hold
        return None
    try:
        program = TrueType(file.get_data())
    except ValueError:
        return None  # its glyphs stay without letters, and the passage is stored as not text
    return program, mapping.get_data() if isinstance(mapping, PDFStream) else None


def _glyph_number(mapping, cid: int) -> int:
    return cid if mapping is None else int.from_bytes(mapping[2 * cid:2 * cid + 2], "big")


def false_table(font, outlines) -> bool:
    """Whether a font's table of characters names a space for more glyphs that draw something than for glyphs that draw
    nothing: such a table was made for other glyphs, and none of its letters can be trusted. Glyph 0, the sign for "no such
    glyph", is no evidence, nor is a control character, which some tables give for a ligature. Only a CID font with an
    embedded TrueType program can be judged."""
    named = getattr(getattr(font, "unicode_map", None), "cid2unichr", None)
    if outlines is None or not named:
        return False
    program, mapping = outlines
    glyphs = {_glyph_number(mapping, cid) for cid, text in named.items() if len(text) == 1 and unicodedata.category(text) == "Zs"}
    spaces = [program.draws(glyph) for glyph in glyphs - {0}]
    return spaces.count(True) > spaces.count(False)


def character(text: str, fontname: str, font, spec: dict | None, cid: int) -> str:
    """The text to store for a glyph pdfminer gave `text` for: a character of the tables above, a space for a glyph
    without a letter that paints nothing, "(cid:N)" for a letter that cannot be known, else `text` as it is. A symbol font known by its name is read by its code
    where the file gives that as a private-use character; any other glyph without a letter is known by its outline,
    whatever its font is called. font, spec: pdfminer's font object and the dictionary it was built from; each font
    program is read once."""
    private = any(unicodedata.category(ch) == "Co" for ch in text)
    symbol = len(text) == 1 and _PRIVATE[0] <= ord(text) <= _PRIVATE[1]
    known = _TABLES.get(family(fontname), {}).get(ord(text) - 0xF000) if symbol else None
    if known:
        return known
    if not hasattr(font, "outlines"):
        font.outlines = _program(font, spec) if spec is not None else None
        font.false_table = false_table(font, font.outlines)
    unknown = private or font.false_table
    if not unknown and CID.fullmatch(text) is None:
        return text
    if font.outlines is None:  # a symbol font's code of the space is known without its glyph
        return text if not unknown else " " if symbol and ord(text) == _PRIVATE[0] else _UNKNOWN % cid
    program, mapping = font.outlines
    gid = _glyph_number(mapping, cid)
    if program.glyph(gid) == b"" or unknown and program.draws(gid) is False:
        return " "
    known = OUTLINES.get(program.outline_digest(gid) or "")
    return _TABLES[known[0]][known[1]] if known else _UNKNOWN % cid if unknown else text
