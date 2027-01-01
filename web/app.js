(() => {
  const selectEl = document.getElementById("policy-select");
  const textEl = document.getElementById("policy-text");
  const checkBtn = document.getElementById("check-btn");
  const checkSpinner = document.getElementById("check-spinner");
  const checkLabel = document.getElementById("check-label");
  const restoreBtn = document.getElementById("restore-btn");
  const restoreConfirm = document.getElementById("restore-confirm");
  const confirmRestoreBtn = document.getElementById("confirm-restore-btn");
  const cancelRestoreBtn = document.getElementById("cancel-restore-btn");
  const statusBanner = document.getElementById("status-banner");
  const errorBanner = document.getElementById("error-banner");
  const actionBanner = document.getElementById("action-banner");
  const emptyState = document.getElementById("empty-state");
  const resultsPanel = document.getElementById("results-panel");
  const affectedHeading = document.getElementById("affected-heading");
  const affectedList = document.getElementById("affected-list");
  const nothingAffected = document.getElementById("nothing-affected");
  const allHandled = document.getElementById("all-handled");
  const filterEmpty = document.getElementById("filter-empty");
  const manualSection = document.getElementById("manual-section");
  const manualList = document.getElementById("manual-list");
  const countHigh = document.getElementById("count-high");
  const countMedium = document.getElementById("count-medium");
  const countLow = document.getElementById("count-low");
  const chips = Array.from(document.querySelectorAll(".chip"));

  const activeRisks = new Set(["High", "Medium", "Low"]);
  let lastData = null;
  let hadAnyFindings = false;

  function showBanner(el, msg, variant) {
    el.textContent = msg;
    el.classList.remove("hidden", "banner-success", "banner-warning", "banner-error");
    if (variant) el.classList.add(variant);
  }

  function hideBanner(el) {
    el.textContent = "";
    el.classList.add("hidden");
  }

  function clearResults() {
    lastData = null;
    hadAnyFindings = false;
    hideBanner(errorBanner);
    hideBanner(actionBanner);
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

  async function handleCardAction(action, item, buttons) {
    buttons.forEach((b) => {
      b.disabled = true;
    });
    hideBanner(errorBanner);
    hideBanner(actionBanner);

    const endpoint = action === "apply" ? "/api/apply" : "/api/reject";
    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ finding_id: item.id }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        showBanner(errorBanner, data.detail || "Action failed.", "banner-error");
        buttons.forEach((b) => {
          b.disabled = false;
        });
        return;
      }

      if (lastData) {
        lastData.affected = (lastData.affected || []).filter((x) => x.id !== item.id);
        lastData.manual = (lastData.manual || []).filter((x) => x.id !== item.id);
      }
      renderResults();

      if (data.index_warning) {
        showBanner(actionBanner, data.index_warning, "banner-warning");
      } else if (action === "apply") {
        showBanner(
          actionBanner,
          `Applied update to ${item.file} (line ${item.line}).`,
          "banner-success"
        );
      } else {
        showBanner(
          actionBanner,
          `Rejected finding for ${item.file} (line ${item.line}). No file changed.`,
          "banner-success"
        );
      }
    } catch (err) {
      showBanner(errorBanner, `Network error: ${err.message}`, "banner-error");
      buttons.forEach((b) => {
        b.disabled = false;
      });
    }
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

    const actionsRow = document.createElement("div");
    actionsRow.className = "card-actions";
    const cardButtons = [];

    if (!isManual && item.suggested !== null) {
      const applyBtn = document.createElement("button");
      applyBtn.type = "button";
      applyBtn.className = "btn btn-primary btn-sm";
      applyBtn.textContent = "Approve & Apply";
      cardButtons.push(applyBtn);
      applyBtn.addEventListener("click", () => handleCardAction("apply", item, cardButtons));
      actionsRow.appendChild(applyBtn);
    }

    const rejectBtn = document.createElement("button");
    rejectBtn.type = "button";
    rejectBtn.className = "btn btn-secondary btn-sm";
    rejectBtn.textContent = "Reject";
    cardButtons.push(rejectBtn);
    rejectBtn.addEventListener("click", () => handleCardAction("reject", item, cardButtons));
    actionsRow.appendChild(rejectBtn);

    card.appendChild(actionsRow);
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
      nothingAffected.classList.toggle("hidden", hadAnyFindings);
      allHandled.classList.toggle("hidden", !hadAnyFindings);
      filterEmpty.classList.add("hidden");
      manualSection.classList.add("hidden");
      return;
    }

    nothingAffected.classList.add("hidden");
    allHandled.classList.add("hidden");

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
    restoreConfirm.classList.add("hidden");
    try {
      const resp = await fetch(`/api/policies/${encodeURIComponent(name)}`, {
        cache: "no-store",
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        showBanner(errorBanner, err.detail || "Failed to load policy.", "banner-error");
        return;
      }
      const data = await resp.json();
      textEl.defaultValue = data.text;
      textEl.value = data.text;
    } catch (err) {
      showBanner(errorBanner, `Failed to load policy: ${err.message}`, "banner-error");
    }
  }

  async function init() {
    try {
      const resp = await fetch("/api/policies", { cache: "no-store" });
      if (!resp.ok) {
        showBanner(errorBanner, "Failed to load policy list.", "banner-error");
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
    } catch (err) {
      showBanner(errorBanner, `Failed to load policy list: ${err.message}`, "banner-error");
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
    hideBanner(actionBanner);
    restoreConfirm.classList.add("hidden");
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
        showBanner(errorBanner, data.detail || "Check impact failed.", "banner-error");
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
      hadAnyFindings =
        (data.affected || []).length > 0 || (data.manual || []).length > 0;
      renderResults();
    } catch (err) {
      showBanner(errorBanner, `Network error: ${err.message}`, "banner-error");
    } finally {
      setBusy(false);
    }
  });

  restoreBtn.addEventListener("click", () => {
    hideBanner(errorBanner);
    hideBanner(statusBanner);
    restoreConfirm.classList.toggle("hidden");
  });

  cancelRestoreBtn.addEventListener("click", () => {
    restoreConfirm.classList.add("hidden");
  });

  confirmRestoreBtn.addEventListener("click", async () => {
    restoreConfirm.classList.add("hidden");
    hideBanner(errorBanner);
    hideBanner(statusBanner);
    hideBanner(actionBanner);
    setBusy(true);
    try {
      const resp = await fetch("/api/restore", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: selectEl.value }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        showBanner(errorBanner, data.detail || "Restore failed.", "banner-error");
        return;
      }
      textEl.defaultValue = data.text;
      textEl.value = data.text;
      clearResults();
      const restoredCount = (data.restored || []).length;
      showBanner(
        statusBanner,
        restoredCount > 0
          ? `Restored ${restoredCount} edited document(s).`
          : "No edited sample documents needed restoring."
      );
    } catch (err) {
      showBanner(errorBanner, `Network error: ${err.message}`, "banner-error");
    } finally {
      setBusy(false);
    }
  });

  init();
})();
