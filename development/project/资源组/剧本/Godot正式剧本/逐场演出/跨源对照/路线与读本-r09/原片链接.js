(() => {
    const config = document.getElementById("original-anchor-config");
    if (!config) return;
    const references = JSON.parse(config.textContent);
    function attach(doc, item, chinese) {
        const [anchor, line, href] = item;
        const block = doc.getElementById(chinese ? line : anchor);
        if (!block || block.querySelector('[data-nav="original-clip"]')) return;
        const context = (chinese ? block.querySelector(".inline-id") : block.querySelector("td")) || block;
        const link = doc.createElement("a");
        link.dataset.nav = "original-clip";
        link.href = href;
        link.target = "_top";
        link.textContent = "看该句原片";
        context.append(" · ", link);
    }
    for (const item of references) attach(document, item, false);
    function revealOriginalAnchor() {
        const anchor = location.hash.slice(1);
        if (!/^h462-\d+$/.test(anchor)) return;
        const row = document.getElementById(anchor);
        const disclosure = row?.closest("details");
        if (disclosure && !disclosure.open) {
            disclosure.open = true;
            row.scrollIntoView();
        }
    }
    window.addEventListener("hashchange", revealOriginalAnchor);
    revealOriginalAnchor();
    const reader = document.getElementById("scene-zh-reader");
    if (reader) {
        const attachChinese = () => {
            const relativeDocument = reader.contentDocument;
            if (relativeDocument) for (const item of references) attach(relativeDocument, item, true);
        };
        reader.addEventListener("load", attachChinese);
        attachChinese();
    }
})();

