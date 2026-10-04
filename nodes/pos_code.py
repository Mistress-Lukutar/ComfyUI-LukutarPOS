'''
File:   pos_code.py
Brief:  ComfyUI node that builds a raw ESC/POS code snippet.
Author: Mistress-Lukutar
Date:   2026-10-04
Version: v0.1.0

The node is the source of the optional start/end code inputs of the
Print and Save nodes: pick a ready-made action (feed, cuts) or switch
the combo to ``custom`` and type the commands — hex bytes, ``ESC`` /
``GS`` / ``LF`` mnemonics, quoted text, ``#`` comments; the grammar is
documented in ``core/poscode.py``. The output is an ``ESCPOS`` payload
(raw bytes) wired straight into the print stream.
'''

from __future__ import annotations

from ..core import (
    POS_CODE_CHOICES,
    POS_CODE_NONE,
    build_pos_code,
)


class LabelPOSCodeNode:
    '''Build a raw ESC/POS snippet to run before/after a label.

    Presets cover the common actions; ``custom`` parses the text field
    (several commands allowed, one per line or space-separated).
    '''

    CATEGORY = "Lukutar/POS"

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, dict[str, tuple]]:
        return {
            "required": {
                "preset": (
                    list(POS_CODE_CHOICES),
                    {
                        "default": POS_CODE_NONE,
                        "tooltip": (
                            "Ready-made action, or custom to parse the"
                            " code field"
                        ),
                    },
                ),
                "custom_code": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": (
                            "Custom commands (preset=custom): hex bytes"
                            " (1B 69), ESC/GS/LF mnemonics, single chars,"
                            ' "quoted text", # comments'
                        ),
                    },
                ),
            },
        }

    RETURN_TYPES = ("ESCPOS",)
    RETURN_NAMES = ("code",)
    FUNCTION = "build"
    OUTPUT_TOOLTIPS = (
        "Raw ESC/POS bytes for the start/end code inputs of Print/Save",
    )

    def build(self, preset: str, custom_code: str) -> tuple[bytes]:
        '''Resolve the preset or parse the custom snippet.

        Args:
            preset: One of :data:`core.POS_CODE_CHOICES`.
            custom_code: Snippet text; used when preset is ``custom``.

        Returns:
            One-element tuple with the raw ESC/POS bytes.
        '''
        code = build_pos_code(preset, custom_code)
        return (code,)
