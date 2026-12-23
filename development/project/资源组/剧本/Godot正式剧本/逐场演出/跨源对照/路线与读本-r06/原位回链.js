(() => {
  const scope = JSON.parse(document.getElementById("reader-anchor-config").textContent);
  const status = document.getElementById("reader-anchor-status");
  const link = role => document.querySelector('a[data-nav="' + role + '"]');

  function currentAnchor() {
    try {
      return decodeURIComponent(location.hash.slice(1));
    } catch {
      return "";
    }
  }

  function at(contract, anchor) {
    let resolved = "";
    if (anchor && document.getElementById(anchor)) {
      const candidates = [anchor];
      if (scope.current.scene.startsWith("OT:") && /^pc-\d+$/.test(anchor)) {
        candidates.push(anchor.replace("pc-", "h462-"));
      }
      if (scope.current.scene.startsWith("OTA:") && /^tob-\d+$/.test(anchor)) {
        candidates.push(anchor.replace("tob-", "tob-file-"));
      }
      resolved = candidates.find(id => contract.anchors.includes(id)) || "";
    }
    return {anchor: resolved || contract.fallback, exact: Boolean(resolved)};
  }

  function put(address, contract, selection) {
    address.href = contract.target + (selection.anchor ? "#" + encodeURIComponent(selection.anchor) : "");
  }

  function update() {
    const anchor = currentAnchor();
    if (scope.mode === "history") {
      const fromCurrent = new URLSearchParams(location.search).get("from");
      const missingInHistory = fromCurrent && scope.current.anchors.includes(fromCurrent);
      const target = missingInHistory ? {anchor: fromCurrent, exact: false} : at(scope.current, anchor);
      put(link("current"), scope.current, target);
      status.textContent = missingInHistory
        ? "历史页没有原位 " + fromCurrent + " 的对应片段。可回当前原位。"
        : anchor && !target.exact
        ? "历史原位 " + anchor + " 无法对位。可从当前 " + (target.anchor || "场页") + " 继续。"
        : "";
      const upper = link("all");
      upper.href = "/readbook?scene=" + encodeURIComponent(scope.current.scene)
        + (target.anchor ? "&at=" + encodeURIComponent(target.anchor) : "")
        + "#" + encodeURIComponent(scope.current.scene);
      return;
    }
    const upper = link("all");
    const original = scope.current.anchors.includes(anchor) && document.getElementById(anchor);
    upper.href = "/readbook?scene=" + encodeURIComponent(scope.current.scene)
      + (original ? "&at=" + encodeURIComponent(anchor) : "")
      + "#" + encodeURIComponent(scope.current.scene);
    if (scope.history) {
      const destination = at(scope.history, anchor);
      if (original && !destination.exact) {
        const historical = new URL(scope.history.target, location.origin);
        historical.searchParams.set("from", anchor);
        link("scene-history").href = historical.href;
      } else {
        put(link("scene-history"), scope.history, destination);
      }
    }
  }

  update();
  window.addEventListener("hashchange", update);
})();
