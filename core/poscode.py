'''
File:   poscode.py
Brief:  User-typed ESC/POS snippets: tokenizer, presets, builder.
Author: Mistress-Lukutar
Date:   2026-10-04
Version: v0.1.0

Turns a short human-writable command line into the raw bytes the
transport sends. The grammar is line and token based:

- whitespace-separated tokens, several commands per line are fine;
- ``#`` or ``;`` (as its own token start) comments out the rest of a
  line;
- a bare digit ``0``-``9`` is a parameter value (``ESC x 2`` sends
  n=2, i.e. byte ``02``); two hex digits or a ``0x`` prefix are one
  byte: ``1B 69``, ``0x1B``, ``ESC x 02``;
- control-byte mnemonics: ``ESC``, ``GS``, ``DLE``, ``LF``, ``CR``,
  ``TAB``, ``FF``, ``BEL``, ``CAN``, ``NUL`` (a mnemonic always beats
  bare hex — ``FF`` is form feed, the byte is ``0xFF``);
- any other single character is its literal ASCII byte, so ``ESC i``,
  ``ESC m`` and ``ESC d`` type exactly like the manual writes them
  (a letter parameter value must be spelled ``0x0A`` — a bare ``a``
  is the character);
- quoted strings carry literal payloads (with ``\\xNN``, ``\\n``,
  ``\\r``, ``\\t``, ``\\\\`` escapes): ``"PAID\\n"``.

The presets cover the common before/after-print actions (feed, cuts);
``custom`` switches to the parsed text field.
'''

from __future__ import annotations

import re

#: Do nothing — the empty payload.
POS_CODE_NONE = "none"
#: ``ESC @`` — initialize the printer.
POS_CODE_INIT = "initialize (ESC @)"
#: One line feed.
POS_CODE_FEED = "feed 1 line (LF)"
#: Three line feeds, e.g. to clear a printed label past the tear bar.
POS_CODE_FEED_3 = "feed 3 lines"
#: ``ESC i`` — full cut (needs a cutter).
POS_CODE_TOTAL_CUT = "total cut (ESC i)"
#: ``ESC m`` — partial cut (needs a cutter).
POS_CODE_PARTIAL_CUT = "partial cut (ESC m)"
#: Feed once, then full cut — the classic label finish.
POS_CODE_FEED_CUT = "feed + total cut"
#: Ready-made payloads; preset name -> raw bytes.
POS_CODE_PRESETS: dict[str, bytes] = {
    POS_CODE_NONE: b"",
    POS_CODE_INIT: b"\x1b\x40",
    POS_CODE_FEED: b"\x0a",
    POS_CODE_FEED_3: b"\x0a\x0a\x0a",
    POS_CODE_TOTAL_CUT: b"\x1b\x69",
    POS_CODE_PARTIAL_CUT: b"\x1b\x6d",
    POS_CODE_FEED_CUT: b"\x0a\x1b\x69",
}
#: The combo entry that switches to the parsed ``custom_code`` widget.
POS_CODE_CUSTOM = "custom"
#: Selectable preset names (``custom`` last, like the canvas sizes).
POS_CODE_CHOICES: tuple[str, ...] = (*POS_CODE_PRESETS, POS_CODE_CUSTOM)

#: Mnemonic -> byte value of the supported control characters.
_NAMED_BYTES: dict[str, int] = {
    "NUL": 0x00,
    "BEL": 0x07,
    "TAB": 0x09,
    "LF": 0x0A,
    "FF": 0x0C,
    "CR": 0x0D,
    "DLE": 0x10,
    "CAN": 0x18,
    "ESC": 0x1B,
    "GS": 0x1D,
}

#: One quoted string, one quoted char, or one whitespace-free token.
_TOKEN_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])?\'|\S+')
#: One hex byte: two digits or a 1-2 digit ``0x`` prefix.
_HEX_BYTE_RE = re.compile(r"0x[0-9a-fA-F]{1,2}|[0-9a-fA-F]{2}")
#: Escape sequences accepted inside quotes.
_ESCAPE_MAP: dict[str, bytes] = {
    "\\": b"\\",
    "n": b"\n",
    "r": b"\r",
    "t": b"\t",
    "0": b"\x00",
}


def _decode_quoted(text: str) -> bytes:
    '''Decode the inside of a quoted token into bytes.

    Args:
        text: The quoted content without the quotes.

    Returns:
        The decoded bytes.

    Raises:
        ValueError: On an unknown escape or a non-latin-1 character
            (non-ASCII payloads must be spelled ``\\xNN`` per byte).
    '''
    out = bytearray()
    i = 0
    while i < len(text):
        char = text[i]
        if char == "\\":
            i += 1
            if i >= len(text):
                raise ValueError("dangling escape at end of quoted text")
            esc = text[i]
            if esc == "x":
                hex_digits = text[i + 1 : i + 3]
                if len(hex_digits) < 2 or not re.fullmatch(
                    r"[0-9a-fA-F]{2}", hex_digits
                ):
                    raise ValueError(
                        f"\\x needs two hex digits, got {text[i:i+3]!r}"
                    )
                out.append(int(hex_digits, 16))
                i += 3
                continue
            if esc not in _ESCAPE_MAP:
                raise ValueError(f"unknown escape \\{esc}")
            out += _ESCAPE_MAP[esc]
            i += 1
            continue
        if ord(char) > 0xFF:
            raise ValueError(
                f"non-ASCII character {char!r} in quoted text — write it"
                " as \\xNN code-page bytes"
            )
        out.append(ord(char))
        i += 1
    return bytes(out)


def _parse_token(token: str) -> bytes:
    '''Decode one whitespace-free token into its byte(s).

    Args:
        token: A raw token from :data:`_TOKEN_RE`.

    Returns:
        The decoded byte(s).

    Raises:
        ValueError: When the token matches no grammar rule.
    '''
    if token.startswith('"'):
        return _decode_quoted(token[1:-1])
    if token.startswith("'"):
        decoded = _decode_quoted(token[1:-1])
        if len(decoded) != 1:
            raise ValueError(
                f"single quotes hold exactly one byte: {token!r}"
            )
        return decoded
    # Names win over bare hex: "FF" is the form-feed mnemonic, not
    # 0xFF (that one needs the 0x prefix).
    if token.upper() in _NAMED_BYTES:
        return bytes([_NAMED_BYTES[token.upper()]])
    # A lone digit is a parameter value ("ESC x 2" -> n=2); a lone
    # letter is a literal command character ("ESC d" -> 'd', 0x64) —
    # hex-digit letters as values need the 0x prefix or two digits.
    if _HEX_BYTE_RE.fullmatch(token):
        return bytes([int(token, 16)])
    if len(token) == 1 and token.isdigit():
        return bytes([int(token, 16)])
    if len(token) == 1:
        return bytes([ord(token)])
    raise ValueError(
        f"cannot parse POS code token {token!r} — use 1-2 hex digits,"
        " a mnemonic (ESC, GS, LF, ...), a single character or a quoted"
        " string"
    )


def parse_pos_code(text: str) -> bytes:
    '''Parse a user-typed snippet into raw ESC/POS bytes.

    Args:
        text: One or more lines of tokens; ``#`` / ``;`` start a
            comment that runs to the end of the line.

    Returns:
        The concatenated bytes of all tokens.

    Raises:
        ValueError: On the first token that fails to parse (the message
            names the offending token).
    '''
    out = bytearray()
    for line_no, line in enumerate(text.splitlines(), start=1):
        for match in _TOKEN_RE.finditer(line):
            token = match.group(0)
            if token[0] in "#;":
                break  # comment — ignore the rest of the line
            try:
                out += _parse_token(token)
            except ValueError as exc:
                raise ValueError(f"line {line_no}: {exc}") from exc
    return bytes(out)


def build_pos_code(preset: str, custom_code: str = "") -> bytes:
    '''Resolve a preset name (or ``custom``) into raw ESC/POS bytes.

    Args:
        preset: One of :data:`POS_CODE_CHOICES`.
        custom_code: The parsed snippet; used only when ``preset`` is
            :data:`POS_CODE_CUSTOM`.

    Returns:
        The payload bytes.

    Raises:
        ValueError: On an unknown preset or a bad custom snippet.
    '''
    if preset == POS_CODE_CUSTOM:
        return parse_pos_code(custom_code)
    try:
        return POS_CODE_PRESETS[preset]
    except KeyError:
        raise ValueError(f"unknown POS code preset: {preset!r}") from None
