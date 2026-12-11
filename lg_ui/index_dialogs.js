let contextHelperVisible = false;

export function showDialogById(id) {
  const dialog = document.getElementById(id);
  if (!dialog) return;
  if (typeof dialog.showModal === "function") {
    dialog.showModal();
  } else {
    dialog.setAttribute("open", "");
  }
}

export function closeDialogById(id) {
  const dialog = document.getElementById(id);
  if (!dialog) return;
  if (typeof dialog.close === "function") {
    dialog.close();
  } else {
    dialog.removeAttribute("open");
  }
}

export function toggleContextHelper() {
  contextHelperVisible = !contextHelperVisible;
  const panel = document.getElementById("contextHelperPanel");
  if (panel) {
    panel.style.display = contextHelperVisible ? "block" : "none";
  }
}

export function toggleWrongExplainer() {
  const box = document.getElementById("wrongExplainerBox");
  const link = document.getElementById("showWrongLink");
  if (!box || !link) return;
  const isOpen = box.style.display === "block";
  box.style.display = isOpen ? "none" : "block";
  link.textContent = isOpen ? "Show me what's wrong" : "Hide explanation";
}

export function showVerdictDialog(data, onVerdictShown = null) {
  if (data.is_correct) {
    document.getElementById("correctFeedback").textContent =
      data.feedback || "Correct—your German sentence works well here.";
    showDialogById("correctDialog");
    if (typeof onVerdictShown === "function") onVerdictShown(true);
    return;
  }

  document.getElementById("incorrectFeedback").textContent =
    data.feedback || "Not quite yet—check the German structure.";

  const explainerBox = document.getElementById("wrongExplainerBox");
  const showWrongLink = document.getElementById("showWrongLink");
  const explainerText = document.getElementById("wrongExplainerText");
  const curveNoteText = document.getElementById("curveNoteText");

  explainerBox.style.display = "none";
  showWrongLink.textContent = "Show me what's wrong";
  explainerText.textContent =
    data.explainer || "Check verb position (V2) and case markers (Nominativ vs. Akkusativ) compared to Tagalog/English.";
  curveNoteText.textContent = data.curve_note ? `Learning pattern note: ${data.curve_note}` : "";

  showDialogById("incorrectDialog");
  if (typeof onVerdictShown === "function") onVerdictShown(false);
}

export function showLanguageWarningDialog(message, title = "Language Check") {
  const titleEl = document.querySelector("#nonGermanDialog .dialog-title");
  if (titleEl) titleEl.textContent = title;
  document.getElementById("nonGermanMessage").textContent =
    message || "You are learning German, not a different language.";
  showDialogById("nonGermanDialog");
}

export function openStopConfirmDialog() {
  showDialogById("stopConfirmDialog");
}

// Parked hook for <level>-99 mock quiz pass -> exam booking dialog
export function openExamScheduleDialog(languageName, levelCode) {
  const levelInput = document.getElementById("examLanguageLevel");
  if (levelInput) {
    levelInput.value = `${languageName} · ${levelCode}`;
  }
  showDialogById("examScheduleDialog");
}