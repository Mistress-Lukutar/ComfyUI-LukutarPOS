'''
File:   test_escpos.py
Brief:  Byte-level tests of the ESC/POS graphic page protocol.
Author: Mistress-Lukutar
Date:   2026-10-04
Version: v0.2.0
'''

from __future__ import annotations

import numpy as np
import pytest
from comfyui_lukutar_pos.core import escpos


def test_pack_single_dot_msb_first():
    """The first dot of a row lands in the MSB of the first word."""
    bitmap = np.zeros((1, 448), dtype=np.bool_)
    bitmap[0, 0] = True
    raster = escpos.pack_graphic_page(bitmap, escpos.MODEL_TPTCM60)
    assert len(raster) == 2 * escpos.WORDS_PER_LINE_G
    assert raster[0] == 0x80  # dot 0 -> bit 15 of word 0
    assert raster[1] == 0x00


def test_pack_sixteenth_dot_is_lsb():
    """Dot 15 of a row lands in the LSB of the first word."""
    bitmap = np.zeros((1, 16), dtype=np.bool_)
    bitmap[0, 15] = True
    raster = escpos.pack_graphic_page(bitmap, escpos.MODEL_TPTCM60)
    assert raster[0] == 0x00
    assert raster[1] == 0x01  # low byte of word 0


def test_pack_pads_narrow_rows_to_full_width():
    """Rows narrower than the head are padded with white words."""
    bitmap = np.zeros((2, 3), dtype=np.bool_)
    bitmap[:, :] = True
    raster = escpos.pack_graphic_page(bitmap, escpos.MODEL_TPTCM60)
    # 2 rows x 28 words x 2 bytes, all-white beyond each row's first word.
    assert len(raster) == 2 * 28 * 2
    assert raster[0] == 0xE0  # 3 black dots in the MSBs of row 0
    assert raster[56] == 0xE0  # same for row 1
    expected = bytearray(len(raster))
    expected[0] = expected[56] = 0xE0
    assert raster == bytes(expected)


def test_pack_112mm_model_uses_52_words():
    """The H model packs 52 words (832 dots) per dotline."""
    bitmap = np.zeros((1, 832), dtype=np.bool_)
    raster = escpos.pack_graphic_page(bitmap, escpos.MODEL_TPTCM112)
    assert len(raster) == 2 * escpos.WORDS_PER_LINE_H


def test_pack_rejects_oversize():
    """Geometry violations raise instead of producing a broken stream."""
    with pytest.raises(ValueError, match="print head"):
        escpos.pack_graphic_page(
            np.zeros((1, 449), dtype=np.bool_), escpos.MODEL_TPTCM60
        )
    with pytest.raises(ValueError, match="graphic page"):
        escpos.pack_graphic_page(
            np.zeros((586, 448), dtype=np.bool_), escpos.MODEL_TPTCM60
        )


def test_max_label_height_allows_four_pages():
    """The label cap is four graphic pages per model."""
    assert escpos.max_label_height(escpos.MODEL_TPTCM60) == 585 * 4
    assert escpos.max_label_height(escpos.MODEL_TPTCM112) == 315 * 4
    with pytest.raises(ValueError, match="graphic pages"):
        escpos.build_label_stream(
            np.zeros((585 * 4 + 1, 448), dtype=np.bool_)
        )


def _split_chunks(stream: bytes) -> list[tuple[int, int]]:
    '''Collect (word_count, line_count) of every ESC FD/ESC FA pair.'''
    chunks: list[tuple[int, int]] = []
    pos = 0
    while True:
        fd = stream.find(b"\x1b\xfd", pos)
        if fd < 0:
            return chunks
        words = stream[fd + 2] | (stream[fd + 3] << 8)
        raster_end = fd + 4 + words * 2
        assert stream[raster_end : raster_end + 2] == b"\x1b\xfa"
        # FA args: n, xH, xL, yH, yL — lines = yH*256 + yL.
        lines = (
            stream[raster_end + 5] << 8 | stream[raster_end + 6]
        )
        chunks.append((words, lines))
        pos = raster_end + 7


def test_stream_layout_matches_working_script():
    """Single-page payload reproduces the proven test.py byte layout."""
    height = 320
    bitmap = np.zeros((height, 448), dtype=np.bool_)
    stream = escpos.build_label_stream(bitmap, copies=1)
    num_words = height * 28

    assert stream[:2] == b"\x1b\x40"  # ESC @
    assert stream[2:5] == b"\x1b\x78\x02"  # ESC x 2 (high quality)
    assert stream[5:7] == b"\x1b\xfd"  # ESC FD
    assert stream[7] == num_words & 0xFF
    assert stream[8] == num_words >> 8
    raster_len = num_words * 2
    assert stream[9 + raster_len : 11 + raster_len] == b"\x1b\xfa"
    tail = stream[11 + raster_len :]
    # n=0 (ram bank), xH=0, xL=0, yH=1, yL=0x40 (320 lines), then LF.
    assert tail == b"\x00\x00\x00\x01\x40\x0a"
    assert _split_chunks(stream) == [(num_words, height)]


def test_tall_label_prints_as_consecutive_pages():
    """A 60x80 label (640 lines > 585-page) splits into two transfers."""
    bitmap = np.zeros((640, 448), dtype=np.bool_)
    stream = escpos.build_label_stream(bitmap)
    # 585 lines * 28 words = 16380 words fit; the last 55 lines follow.
    assert _split_chunks(stream) == [
        (585 * 28, 585),
        (55 * 28, 55),
    ]
    # One LF at the very end only — the chunks feed continuously.
    assert stream.endswith(b"\x0a")
    assert stream.count(b"\x1b\xfa") == 2

    # The 112 mm model pages are shorter: 800 lines split into
    # 315 + 315 + 170.
    wide = np.zeros((800, 832), dtype=np.bool_)
    stream = escpos.build_label_stream(wide)
    assert _split_chunks(stream) == [
        (315 * 52, 315),
        (315 * 52, 315),
        (170 * 52, 170),
    ]


def test_tall_label_chunk_seam_content():
    """Ink at the page boundary lands in the correct transfer."""
    seam = np.zeros((640, 448), dtype=np.bool_)
    seam[584, 0] = True  # last dotline of chunk 1
    seam[585, 447] = True  # first dotline of chunk 2
    stream = escpos.build_label_stream(seam)
    fd1 = stream.find(b"\x1b\xfd")
    fd2 = stream.find(b"\x1b\xfd", fd1 + 1)
    raster1, raster2 = fd1 + 4, fd2 + 4  # skip FD + word count
    # Chunk-local row 584 is chunk 1's last: dot 0 -> MSB of its word.
    assert stream[raster1 + 584 * 56] == 0x80
    # Chunk 2 restarts at its own row 0: dot 447 -> LSB of word 27.
    assert stream[raster2 + (447 // 16) * 2 + 1] == 0x01


def test_stream_start_and_end_code_placement():
    """Start code runs after ESC @ and before the raster; end code last."""
    bitmap = np.zeros((16, 448), dtype=np.bool_)
    stream = escpos.build_label_stream(
        bitmap,
        start_code=b"\x1b\x64\x04",  # ESC d 4 — feed before printing
        end_code=b"\x1b\x69",  # ESC i — total cut
    )
    assert stream[:2] == b"\x1b\x40"
    assert stream[2:5] == b"\x1b\x64\x04"  # after init, before ESC x
    assert stream[5:8] == b"\x1b\x78\x02"
    assert stream.endswith(b"\x0a\x1b\x69")  # LF then the end code


def test_stream_quality_variants():
    """ESC x n follows the selected mode."""
    bitmap = np.zeros((16, 448), dtype=np.bool_)
    base = escpos.build_label_stream(bitmap, quality=escpos.QUALITY_DRAFT)
    assert base[2:5] == b"\x1b\x78\x00"


def test_copies_repeat_the_print_block():
    """One init; each copy repeats ESC x + raster + LF."""
    bitmap = np.zeros((16, 448), dtype=np.bool_)
    one = escpos.build_label_stream(bitmap, copies=1)
    three = escpos.build_label_stream(bitmap, copies=3)
    assert three.count(b"\x1b\x40") == 1
    assert three.count(b"\x1b\xfa") == 3
    assert three.count(b"\x0a") == 3
    # Copies 2..3 repeat the block that follows the single init.
    assert three[2:] == one[2:] * 3


def test_model_inference_from_width():
    """Width <= 448 selects the G model, up to 832 the H model."""
    assert escpos.model_for_width(448) == escpos.MODEL_TPTCM60
    assert escpos.model_for_width(832) == escpos.MODEL_TPTCM112
    with pytest.raises(ValueError, match="832"):
        escpos.model_for_width(900)


def test_stream_validation():
    """Unknown enum values, bad copies and bad codes are rejected."""
    bitmap = np.zeros((16, 448), dtype=np.bool_)
    with pytest.raises(ValueError, match="quality"):
        escpos.build_label_stream(bitmap, quality="ultra")
    with pytest.raises(ValueError, match="copies"):
        escpos.build_label_stream(bitmap, copies=0)
    with pytest.raises(ValueError, match="model"):
        escpos.build_label_stream(bitmap, model="TPTCM999")
    with pytest.raises(ValueError, match="start_code"):
        escpos.build_label_stream(bitmap, start_code="1B 69")
    with pytest.raises(ValueError, match="end_code"):
        escpos.build_label_stream(bitmap, end_code=123)
