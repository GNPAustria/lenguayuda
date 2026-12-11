import {
  closeDialogById,
  showDialogById,
  toggleContextHelper,
  toggleWrongExplainer,
} from "./index_dialogs.js";
import {
  advanceToNextSentence,
  confirmStopNo,
  confirmStopYes,
  handleResponseEdited,
  handleStopButtonClick,
  loadInitialState,
  selectCefrLevel,
  submitEvaluation,
  syncActionButtons,
  syncLevelButtons,
  toggleErrorPanel,
} from "./index_eval.js";

function insertGermanChar(ch) {
  const textarea = document.getElementById("userResponse");
  const start = textarea.selectionStart ?? textarea.value.length;
  const end = textarea.selectionEnd ?? textarea.value.length;
  textarea.value = textarea.value.slice(0, start) + ch + textarea.value.slice(end);
  textarea.focus();
  textarea.setSelectionRange(start + ch.length, start + ch.length);
  handleResponseEdited();
}

function applySpacingMode() {
  const dyslexia = document.getElementById("dyslexiaSpacing").checked;
  const targets = [
    document.getElementById("sentenceTarget"),
    document.getElementById("contextHelperPanel"),
    document.getElementById("userResponse"),
    document.getElementById("wrongExplainerBox"),
    document.getElementById("errorLogList"),
  ];
  targets.forEach((el) => {
    if (!el) return;
    el.classList.toggle("dyslexia-active", dyslexia);
  });
}

window.addEventListener("DOMContentLoaded", () => {
  document.getElementById("contextHelperBtn").addEventListener("click", toggleContextHelper);
  document.getElementById("evalBtn").addEventListener("click", submitEvaluation);
  document.getElementById("nextBtn").addEventListener("click", advanceToNextSentence);
  document.getElementById("stopBtn").addEventListener("click", handleStopButtonClick);
  document.getElementById("stopYesBtn").addEventListener("click", confirmStopYes);
  document.getElementById("stopNoBtn").addEventListener("click", confirmStopNo);
  document.getElementById("viewErrorsBtn").addEventListener("click", toggleErrorPanel);
  document.getElementById("showWrongLink").addEventListener("click", toggleWrongExplainer);
  document.getElementById("proficiencyBtn").addEventListener("click", () => showDialogById("proficiencyDialog"));
  document.getElementById("closeProfBtn").addEventListener("click", () => closeDialogById("proficiencyDialog"));
  document.getElementById("closeNonGermanBtn").addEventListener("click", () => closeDialogById("nonGermanDialog"));
  document.getElementById("closeCorrectBtn").addEventListener("click", () => closeDialogById("correctDialog"));
  document.getElementById("closeIncorrectBtn").addEventListener("click", () => closeDialogById("incorrectDialog"));
  document.getElementById("levelA1Btn")?.addEventListener("click", () => selectCefrLevel("A1"));
  document.getElementById("levelA2Btn")?.addEventListener("click", () => selectCefrLevel("A2"));
  syncLevelButtons();

  document.querySelectorAll(".char-btn").forEach((btn) => {
    btn.addEventListener("click", () => insertGermanChar(btn.getAttribute("data-char")));
  });

  const langBtn = document.getElementById("langSwitcherBtn");
  const langDropdown = document.getElementById("langDropdown");

  if (langBtn && langDropdown) {
    langBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const isOpen = langDropdown.classList.toggle("is-open");
      langBtn.setAttribute("aria-expanded", String(isOpen));
    });

    document.addEventListener("click", (e) => {
      if (!langDropdown.contains(e.target) && !langBtn.contains(e.target)) {
        langDropdown.classList.remove("is-open");
        langBtn.setAttribute("aria-expanded", "false");
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        langDropdown.classList.remove("is-open");
        langBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  const userResponseEl = document.getElementById("userResponse");
  userResponseEl.addEventListener("input", handleResponseEdited);
  userResponseEl.addEventListener("keydown", (e) => {
    if (e.key === "Backspace" || e.key === "Delete") {
      handleResponseEdited();
    }
  });

  document.getElementById("dyslexiaSpacing").addEventListener("change", applySpacingMode);

  syncActionButtons();
  loadInitialState();
});