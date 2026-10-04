'''
File:   __init__.py
Brief:  Node registry of the POS label pack.
Author: Mistress-Lukutar
Date:   2026-10-04
Version: v0.2.0
'''

from __future__ import annotations

from .label_elements import (
    LabelBarcodeNode,
    LabelCanvasNode,
    LabelImageNode,
    LabelImageRotateNode,
    LabelQRNode,
    LabelRectNode,
    LabelTextNode,
)
from .label_output import (
    LabelPreviewNode,
    PrintLabelNode,
    SaveLabelStreamNode,
)
from .pos_code import LabelPOSCodeNode

NODE_CLASS_MAPPINGS: dict[str, type] = {
    "LabelCanvas": LabelCanvasNode,
    "LabelImage": LabelImageNode,
    "LabelImageRotate": LabelImageRotateNode,
    "LabelText": LabelTextNode,
    "LabelBarcode": LabelBarcodeNode,
    "LabelQR": LabelQRNode,
    "LabelRect": LabelRectNode,
    "LabelPOSCode": LabelPOSCodeNode,
    "LabelPreview": LabelPreviewNode,
    "PrintLabel": PrintLabelNode,
    "SaveLabelStream": SaveLabelStreamNode,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "LabelCanvas": "Label Canvas",
    "LabelImage": "Label Image",
    "LabelImageRotate": "Label Image Rotate",
    "LabelText": "Label Text",
    "LabelBarcode": "Label Barcode",
    "LabelQR": "Label QR Code",
    "LabelRect": "Label Line / Frame",
    "LabelPOSCode": "Label POS Code",
    "LabelPreview": "Label Preview",
    "PrintLabel": "Print Label / Windows RAW",
    "SaveLabelStream": "Save Label Stream / ESC-POS",
}

__all__ = [
    "NODE_CLASS_MAPPINGS",
    "NODE_DISPLAY_NAME_MAPPINGS",
]
