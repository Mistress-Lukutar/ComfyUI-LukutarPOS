/*
 * File:   pos_code.js
 * Brief:  Frontend behaviour of the Label POS Code node.
 * Author: Mistress-Lukutar
 * Date:   2026-10-04
 * Version: v0.1.0
 *
 * The custom code field only makes sense for the "custom" preset;
 * with a ready-made preset the backend ignores it, so the extension
 * greys it out to make that visible.
 */

import { app } from "../../../scripts/app.js";

const CUSTOM_PRESET = "custom";
const PRESET_WIDGET = "preset";
const CODE_WIDGETS = ["custom_code"];

app.registerExtension({
    name: "LukutarPOS.LabelPOSCode",

    beforeRegisterNodeDef(nodeType) {
        if (nodeType.name !== "LabelPOSCode") return;

        const onNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const result = onNodeCreated?.apply(this, arguments);

            const presetWidget = this.widgets?.find(
                (w) => w.name === PRESET_WIDGET
            );
            const codeWidgets = (this.widgets ?? []).filter((w) =>
                CODE_WIDGETS.includes(w.name)
            );
            if (!presetWidget || codeWidgets.length === 0) return result;

            const syncDisabled = () => {
                const custom = presetWidget.value === CUSTOM_PRESET;
                for (const widget of codeWidgets) widget.disabled = !custom;
                this.graph?.setDirtyCanvas(true, true);
            };

            const callback = presetWidget.callback;
            presetWidget.callback = function () {
                const r = callback?.apply(this, arguments);
                syncDisabled();
                return r;
            };

            // Saved workflows restore widget values after onNodeCreated.
            const onConfigure = this.onConfigure;
            this.onConfigure = function () {
                const r = onConfigure?.apply(this, arguments);
                syncDisabled();
                return r;
            };

            syncDisabled();
            return result;
        };
    },
});
