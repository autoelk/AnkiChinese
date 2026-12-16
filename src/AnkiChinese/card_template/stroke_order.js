(() => {
    const data = window.ankiChineseStrokeData = {};
    const pending = new Map();

    async function characterData(glyph) {
        const group = glyph.codePointAt(0) >> 7;
        if (!data[group]) {
            if (!pending.has(group)) {
                const load = new Promise(resolve => {
                    const script = document.createElement("script");
                    script.charset = "UTF-8";
                    script.src = "_ankichinese-strokes-2.0.1-" + group.toString(16) + ".js";
                    const finish = () => {
                        script.remove();
                        resolve();
                    };
                    script.onload = finish;
                    script.onerror = finish;
                    document.head.appendChild(script);
                });
                pending.set(group, load);
            }
            await pending.get(group);
        }
        return data[group]?.[glyph];
    }

    window.ankiChineseStrokeOrder = async (svg, glyph) => {
        if (Array.from(glyph).length !== 1) {
            return false;
        }
        try {
            const character = await characterData(glyph);
            if (!character || !svg.isConnected) {
                return false;
            }
            const writer = HanziWriter.create(svg, glyph, {
                charDataLoader: () => character,
                width: 300,
                height: 300,
                radicalColor: "#337ab7",
                showCharacter: false,
                showOutline: true,
                delayBetweenStrokes: 100,
                padding: 5,
            });
            await writer.getCharacterData();
            requestAnimationFrame(() => {
                if (svg.isConnected) {
                    writer.loopCharacterAnimation();
                }
            });
            return true;
        } catch {
            return false;
        }
    };
})();
