(() => {
  const selectEl = document.getElementById("policy-select");
  const textEl = document.getElementById("policy-text");
  const checkBtn = document.getElementById("check-btn");
  const checkSpinner = document.getElementById("check-spinner");
  const checkLabel = document.getElementById("check-label");
  const restoreBtn = document.getElementById("restore-btn");
  const statusBanner = document.getElementById("status-banner");
  const errorBanner = document.getElementById("error-banner");
  const emptyState = document.getElementById("empty-state");
  const resultsPanel = document.getElementById("results-panel");
  const affectedHeading = document.getElementById("affected-heading");
  const affectedList = document.getElementById("affected-list");
  const nothingAffected = document.getElementById("nothing-affected");
  const filterEmpty = document.getElementById("filter-empty");
  const manualSection = document.getElementById("manual-section");
  const manualList = document.getElementById("manual-list");
  const countHigh = document.getElementById("count-high");
  const countMedium = document.getElementById("count-medium");
  const countLow = document.getElementById("count-low");
  const chips = Array.from(document.querySelectorAll(".chip"));

  const activeRisks = new Set(["High", "Medium", "Low"]);
  let lastData = null;

  function showBanner(el, msg) {
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  function hideBanner(el) {
    el.textContent = "";
    el.classList.add("hidden");
  }

  function clearResults() {
    lastData = null;
    hideBanner(errorBanner);
    resultsPanel.classList.add("hidden");
    emptyState.classList.remove("hidden");
  }

  function setBusy(busy) {
    checkBtn.disabled = busy;
    restoreBtn.disabled = busy;
    selectEl.disabled = busy;
    checkSpinner.classList.toggle("hidden", !busy);
    checkLabel.textContent = busy ? "Checking..." : "Check impact";
  }

  function findChangedSpan(a, b) {
    const tokensA = a.split(/(\s+)/);
    const tokensB = b.split(/(\s+)/);
    let prefix = 0;
    while (
      prefix < tokensA.length &&
      prefix < tokensB.length &&
      tokensA[prefix] === tokensB[prefix]
    ) {
      prefix += 1;
    }
    let suffixA = tokensA.length - 1;
    let suffixB = tokensB.length - 1;
    while (
      suffixA >= prefix &&
      suffixB >= prefix &&
      tokensA[suffixA] === tokensB[suffixB]
    ) {
      suffixA -= 1;
      suffixB -= 1;
    }
    return {
      before: tokensA.slice(0, prefix).join(""),
      changedA: tokensA.slice(prefix, suffixA + 1).join(""),
      changedB: tokensB.slice(prefix, suffixB + 1).join(""),
      after: tokensA.slice(suffixA + 1).join(""),
    };
  }

  function buildDiffBox(kind, currentText, suggestedText) {
    const box = document.createElement("div");
    box.className = `diff-box ${kind === "now" ? "diff-now" : "diff-suggested"}`;

    const label = document.createElement("span");
    label.className = kind === "now" ? "diff-label-now" : "diff-label-suggested";
    label.textContent = kind === "now" ? "Now:" : "Suggested:";
    box.appendChild(label);

    if (suggestedText !== null && suggestedText !== undefined) {
      const diff = findChangedSpan(currentText, suggestedText);
      const changed = kind === "now" ? diff.changedA : diff.changedB;

      box.appendChild(document.createTextNode(diff.before));
      if (changed) {
        const mark = document.createElement("span");
        mark.className = kind === "now" ? "mark-old" : "mark-new";
        mark.textContent = changed;
        box.appendChild(mark);
      }
      box.appendChild(document.createTextNode(diff.after));
    } else {
      box.appendChild(document.createTextNode(currentText));
    }
    return box;
  }

  function buildResultCard(item, isManual) {
    const card = document.createElement("article");
    card.className = "result-card";

    const top = document.createElement("div");
    top.className = "result-top";

    const fileEl = document.createElement("div");
    fileEl.className = "result-file";
    fileEl.textContent = item.file;

    const badge = document.createElement("span");
    badge.className = `risk-badge risk-${item.risk.toLowerCase()}`;
    badge.textContent = `${item.risk} risk`;

    top.appendChild(fileEl);
    top.appendChild(badge);
    card.appendChild(top);

    const meta = document.createElement("div");
    meta.className = "result-meta";
    meta.textContent = isManual
      ? `Line ${item.line}, ${item.risk_reason} — ${item.reason}`
      : `Line ${item.line}, ${item.risk_reason}`;
    card.appendChild(meta);

    card.appendChild(buildDiffBox("now", item.current, item.suggested));
    if (!isManual && item.suggested !== null) {
      card.appendChild(buildDiffBox("suggested", item.current, item.suggested));
    }
    return card;
  }

  function renderResults() {
    if (!lastData) return;
    emptyState.classList.add("hidden");
    resultsPanel.classList.remove("hidden");

    const allAffected = lastData.affected || [];
    const allManual = lastData.manual || [];

    const counts = { High: 0, Medium: 0, Low: 0 };
    allAffected.forEach((item) => {
      if (counts[item.risk] !== undefined) counts[item.risk] += 1;
    });
    countHigh.textContent = String(counts.High);
    countMedium.textContent = String(counts.Medium);
    countLow.textContent = String(counts.Low);

    const filteredAffected = allAffected.filter((i) => activeRisks.has(i.risk));
    const filteredManual = allManual.filter((i) => activeRisks.has(i.risk));

    const total = allAffected.length;
    affectedHeading.textContent =
      total === 1 ? "1 document affected" : `${total} documents affected`;

    affectedList.replaceChildren();
    manualList.replaceChildren();

    if (allAffected.length === 0 && allManual.length === 0) {
      nothingAffected.classList.remove("hidden");
      filterEmpty.classList.add("hidden");
      manualSection.classList.add("hidden");
      return;
    }

    nothingAffected.classList.add("hidden");

    if (filteredAffected.length === 0 && filteredManual.length === 0) {
      filterEmpty.classList.remove("hidden");
      manualSection.classList.add("hidden");
      return;
    }

    filterEmpty.classList.add("hidden");
    filteredAffected.forEach((item) => {
      affectedList.appendChild(buildResultCard(item, false));
    });

    if (filteredManual.length > 0) {
      manualSection.classList.remove("hidden");
      filteredManual.forEach((item) => {
        manualList.appendChild(buildResultCard(item, true));
      });
    } else {
      manualSection.classList.add("hidden");
    }
  }

  async function loadPolicyText(name) {
    clearResults();
    hideBanner(statusBanner);
    const resp = await fetch(`/api/policies/${encodeURIComponent(name)}`);
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      showBanner(errorBanner, err.detail || "Failed to load policy.");
      return;
    }
    const data = await resp.json();
    textEl.value = data.text;
  }

  async function init() {
    const resp = await fetch("/api/policies");
    if (!resp.ok) {
      showBanner(errorBanner, "Failed to load policy list.");
      return;
    }
    const policies = await resp.json();
    selectEl.replaceChildren();
    policies.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.name;
      opt.textContent = p.title;
      selectEl.appendChild(opt);
    });
    if (policies.length > 0) {
      await loadPolicyText(policies[0].name);
    }
  }

  selectEl.addEventListener("change", () => {
    loadPolicyText(selectEl.value);
  });

  textEl.addEventListener("input", () => {
    if (lastData) {
      clearResults();
    }
    hideBanner(statusBanner);
  });

  chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      const risk = chip.dataset.risk;
      if (activeRisks.has(risk)) {
        activeRisks.delete(risk);
        chip.classList.remove("active");
      } else {
        activeRisks.add(risk);
        chip.classList.add("active");
      }
      renderResults();
    });
  });

  checkBtn.addEventListener("click", async () => {
    hideBanner(errorBanner);
    hideBanner(statusBanner);
    setBusy(true);
    try {
      const resp = await fetch("/api/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: selectEl.value, text: textEl.value }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        lastData = null;
        resultsPanel.classList.add("hidden");
        emptyState.classList.add("hidden");
        showBanner(errorBanner, data.detail || "Check impact failed.");
        return;
      }
      if (data.unchanged) {
        clearResults();
        showBanner(
          statusBanner,
          "No changes detected in the policy text. Edit a value above, then click Check impact."
        );
        return;
      }
      lastData = data;
      renderResults();
    } catch (err) {
      showBanner(errorBanner, `Network error: ${err.message}`);
    } finally {
      setBusy(false);
    }
  });

  restoreBtn.addEventListener("click", async () => {
    hideBanner(errorBanner);
    hideBanner(statusBanner);
    setBusy(true);
    try {
      const resp = await fetch("/api/restore", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: selectEl.value }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        showBanner(errorBanner, data.detail || "Restore failed.");
        return;
      }
      textEl.value = data.text;
      clearResults();
      const restoredCount = (data.restored || []).length;
      showBanner(
        statusBanner,
        restoredCount > 0
          ? `Restored ${restoredCount} edited policy file(s).`
          : "No edited sample policy files needed restoring."
      );
    } catch (err) {
      showBanner(errorBanner, `Network error: ${err.message}`);
    } finally {
      setBusy(false);
    }
  });

  init();
})();
