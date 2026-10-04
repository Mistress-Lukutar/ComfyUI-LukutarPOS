'''
File:   test_poscode.py
Brief:  Tests of the POS-code snippet parser, presets and node.
Author: Mistress-Lukutar
Date:   2026-10-04
Version: v0.1.0
'''

from __future__ import annotations

import json

import pytest
from comfyui_lukutar_pos.core import poscode
from comfyui_lukutar_pos.nodes.pos_code import LabelPOSCodeNode


def test_parse_hex_bytes():
    """Bare and prefixed hex tokens become single bytes."""
    assert poscode.parse_pos_code("1B 69") == b"\x1b\x69"
    assert poscode.parse_pos_code("0x1B 0x69") == b"\x1b\x69"
    # A lone digit is a parameter value: ESC x 2 selects quality 2.
    assert poscode.parse_pos_code("ESC x 2") == b"\x1b\x78\x02"
    assert poscode.parse_pos_code("ESC x 02") == b"\x1b\x78\x02"
    assert poscode.parse_pos_code("0x0A") == b"\x0a"


def test_parse_mnemonics():
    """Control-byte names map to their values, case-insensitive."""
    assert poscode.parse_pos_code("ESC @") == b"\x1b\x40"
    assert poscode.parse_pos_code("ESC i") == b"\x1b\x69"
    assert poscode.parse_pos_code("esc m") == b"\x1b\x6d"
    assert poscode.parse_pos_code("GS V 00") == b"\x1d\x56\x00"
    assert poscode.parse_pos_code("LF CR TAB NUL") == b"\x0a\x0d\x09\x00"
    # A mnemonic beats bare hex: FF is form feed, not 0xFF.
    assert poscode.parse_pos_code("FF") == b"\x0c"
    assert poscode.parse_pos_code("0xFF") == b"\xff"


def test_parse_literal_chars_and_strings():
    """Single characters stay literals even when they are hex letters."""
    assert poscode.parse_pos_code("ESC d 04") == b"\x1b\x64\x04"  # feed
    assert poscode.parse_pos_code("ESC a") == b"\x1b\x61"
    assert poscode.parse_pos_code("ESC p 00 19 FA") == b"\x1b\x70\x00\x19\xfa"
    assert poscode.parse_pos_code('"PAID\\n"') == b"PAID\n"
    assert poscode.parse_pos_code("'A' '3'") == b"A3"
    assert poscode.parse_pos_code('"\\x1b\\x69"') == b"\x1b\x69"


def test_parse_comments_and_multiline():
    """# and ; comment to end of line; several commands concatenate."""
    text = (
        "# cut the label\n"
        "ESC i ; total cut\n"
        "\n"
        "LF # feed past the tear bar\n"
    )
    assert poscode.parse_pos_code(text) == b"\x1b\x69\x0a"
    assert poscode.parse_pos_code("") == b""


def test_parse_errors_name_the_token():
    """Broken tokens raise with position and token in the message."""
    with pytest.raises(ValueError, match="line 1.*unknown-token"):
        poscode.parse_pos_code("ESC unknown-token")
    with pytest.raises(ValueError, match=r"\\q"):
        poscode.parse_pos_code('"bad \\q escape"')
    with pytest.raises(ValueError, match="one byte"):
        poscode.parse_pos_code("'AB'")
    with pytest.raises(ValueError, match="non-ASCII"):
        poscode.parse_pos_code('"€5"')


def test_presets_cover_common_actions():
    """Every preset choice resolves to its documented bytes."""
    assert poscode.POS_CODE_PRESETS[poscode.POS_CODE_NONE] == b""
    assert (
        poscode.POS_CODE_PRESETS[poscode.POS_CODE_TOTAL_CUT]
        == b"\x1b\x69"
    )
    assert (
        poscode.POS_CODE_PRESETS[poscode.POS_CODE_PARTIAL_CUT]
        == b"\x1b\x6d"
    )
    assert (
        poscode.POS_CODE_PRESETS[poscode.POS_CODE_FEED_CUT]
        == b"\x0a\x1b\x69"
    )
    assert poscode.POS_CODE_CUSTOM not in poscode.POS_CODE_PRESETS
    assert poscode.POS_CODE_CHOICES[-1] == poscode.POS_CODE_CUSTOM


def test_build_pos_code_custom_and_unknown():
    """custom parses the field; anything else must be a known preset."""
    assert (
        poscode.build_pos_code(poscode.POS_CODE_CUSTOM, "ESC m")
        == b"\x1b\x6d"
    )
    assert poscode.build_pos_code(poscode.POS_CODE_FEED) == b"\x0a"
    with pytest.raises(ValueError, match="preset"):
        poscode.build_pos_code("fold")


def test_node_outputs_bytes():
    """The node wires presets and custom snippets into ESCPOS bytes."""
    node = LabelPOSCodeNode()
    assert node.build(poscode.POS_CODE_TOTAL_CUT, "") == (b"\x1b\x69",)
    assert node.build(poscode.POS_CODE_CUSTOM, "GS V 00") == (
        b"\x1d\x56\x00",
    )
    spec = node.INPUT_TYPES()
    json.dumps(spec)  # must stay JSON-serializable for /object_info
    presets = spec["required"]["preset"][0]
    assert list(poscode.POS_CODE_CHOICES) == presets
