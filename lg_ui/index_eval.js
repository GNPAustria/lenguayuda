import {
  closeDialogById,
  openStopConfirmDialog,
  showLanguageWarningDialog,
  showVerdictDialog,
} from "./index_dialogs.js";
import { startToastStopwatch, stopToastStopwatch } from "./index_stopwatch.js";

const API_BASE = "http://127.0.0.1:8000";
const ACTIVE_PROMPT_KEY = "lenguayuda_active_prompt_v2";
const COMPLETED_IDS_KEY = "lenguayuda_completed_ids_v2";
const SEEN_PROMPTS_KEY = "lenguayuda_seen_prompts_v1";
const THREE_MINUTES_MS = 3 * 60 * 1000;
const INCORRECT_THRESHOLD = 5;

const INTRODUCED_BANK_KEY = "lenguayuda_introduced_bank_v1";
const STEP_INDEX_KEY = "lenguayuda_step_index_v1";

function loadIntroducedBank() {
  try {
    const raw = localStorage.getItem(INTRODUCED_BANK_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch (_) {
    return [];
  }
}

function pushIntroducedAnchor(anchorText) {
  if (!anchorText || !anchorText.trim()) return;
  try {
    const bank = loadIntroducedBank();
    if (!bank.includes(anchorText.trim())) {
      bank.push(anchorText.trim());
      localStorage.setItem(INTRODUCED_BANK_KEY, JSON.stringify(bank.slice(-12)));
    }
  } catch (_) {}
}

export async function advanceToNextSentence() {
  if (!canAdvanceNext) return;

  const nextBtn = document.getElementById("nextBtn");
  if (nextBtn) nextBtn.disabled = true;

  saveSeenPrompt(activeItem.prompt);
  if (activeItem.target_german_anchor) {
    pushIntroducedAnchor(activeItem.target_german_anchor);
  }

  const nextStep = (parseInt(localStorage.getItem(STEP_INDEX_KEY) || "0", 10) || 0) + 1;
  localStorage.setItem(STEP_INDEX_KEY, String(nextStep));

  const syllabusId = document.getElementById("syllabusSelect")?.value || "SYL-DE-A1-01";
  const seen = [...loadSeenPrompts()];
  const recentIntroduced = loadIntroducedBank();

  startToastStopwatch("Loading next...");
  try {
    const res = await fetch(`${API_BASE}/api/next-prompt`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        syllabus_id: syllabusId,
        cefr_band: activeLevel,
        step_index: nextStep,
        seen_prompts: seen,
        recent_introduced: recentIntroduced,
      }),
    });

    if (!res.ok) throw new Error("Dynamic prompt generation unavailable");
    const nextItem = await res.json();
    renderActiveCurriculumItem(nextItem);
  } catch (_) {
    const fallback = FALLBACK_ITEMS[nextStep % FALLBACK_ITEMS.length];
    renderActiveCurriculumItem(fallback);
  } finally {
    stopToastStopwatch();
  }

  const responseEl = document.getElementById("userResponse");
  if (responseEl) {
    responseEl.value = "";
    responseEl.focus();
  }

  hasEvaluatedCurrentText = false;
  canAdvanceNext = false;
  persistCurrentSentence();
  syncActionButtons();
}

const CURRICULUM_ITEMS = [
  {
    id: "A1-01-W1",
    kind: "Word + Article",
    prompt: "the book (with definite article)",
    instruction: "Translate this noun with its German definite article (der / die / das).",
    natural: "Tagalog: ang libro · English: the book",
    bridgeEn: "[Article: the (neuter)] + [Noun: book]",
    bridgeTl: "[Marker: ang] + [Noun: libro]",
    cases: [
      { de: "Nominativ", role: "das Buch (dictionary/subject form)", tl: "ang libro", en: "the book" },
    ],
    note: "German nouns are always capitalized and learned together with their gender article (das Buch).",
  },
  {
    id: "A1-01-W2",
    kind: "Word + Article",
    prompt: "the letter (with definite article)",
    instruction: "Translate this noun with its German definite article (der / die / das).",
    natural: "Tagalog: ang sulat / liham · English: the letter",
    bridgeEn: "[Article: the (masculine)] + [Noun: letter]",
    bridgeTl: "[Marker: ang] + [Noun: sulat]",
    cases: [
      { de: "Nominativ", role: "der Brief (dictionary/subject form)", tl: "ang sulat", en: "the letter" },
    ],
    note: "Brief is masculine (der Brief), which changes to 'den Brief' or 'einen Brief' in the Akkusativ case.",
  },
  {
    id: "A1-01-P1",
    kind: "Phrase / Redemittel",
    prompt: "in the evening",
    instruction: "Translate this German time phrase.",
    natural: "Tagalog: sa gabi / kinagabihan · English: in the evening",
    bridgeEn: "[Preposition + Article: in the] + [Noun: evening]",
    bridgeTl: "[Time phrase: sa gabi]",
    cases: [
      { de: "Dativ (time)", role: "am Abend (an + dem Abend)", tl: "sa gabi", en: "in the evening" },
    ],
    note: "Parts of the day (except 'in der Nacht') use 'am' (short for 'an dem'): am Morgen, am Abend.",
  },
  {
    id: "A1-01-P2",
    kind: "Phrase / Redemittel",
    prompt: "at home",
    instruction: "Translate this everyday German location phrase.",
    natural: "Tagalog: sa bahay · English: at home",
    bridgeEn: "[Location chunk: at home]",
    bridgeTl: "[Location: sa bahay]",
    cases: [
      { de: "Dativ (fixed chunk)", role: "zu Hause", tl: "sa bahay", en: "at home" },
    ],
    note: "'zu Hause' means 'at home' (stationary); 'nach Hause' means 'going home' (direction).",
  },
  {
    id: "A1-01-S1",
    kind: "Sentence (V2 + Case)",
    prompt: "I am reading a book today.",
    instruction: "Translate this full sentence into German.",
    natural: "Tagalog: Nagbabasa ako ng libro ngayon. · English: I am reading a book today.",
    bridgeEn: "[1: I] + [2: read] + [3: today] + [4: a book]",
    bridgeTl: "[1: Ako] + [2: nagbabasa] + [3: ngayon] + [4: ng libro]",
    cases: [
      { de: "Nominativ", role: "ich (subject)", tl: "ang-topic (ako)", en: "I" },
      { de: "Akkusativ", role: "ein Buch (direct object)", tl: "ng-object (ng libro)", en: "a book" },
    ],
    note: "Finite verb stays strictly in position 2 (V2), and time (heute) precedes the object (ein Buch).",
  },
  {
    id: "A1-01-S2",
    kind: "Sentence (V2 + Case)",
    prompt: "She writes a letter in the evening.",
    instruction: "Translate this full sentence into German.",
    natural: "Tagalog: Nagsusulat siya ng sulat sa gabi. · English: She writes a letter in the evening.",
    bridgeEn: "[1: She / In the evening] + [2: writes] + [3: ...] + [4: a letter]",
    bridgeTl: "[1: Siya] + [2: nagsusulat] + [3: sa gabi] + [4: ng sulat]",
    cases: [
      { de: "Nominativ", role: "sie (subject)", tl: "ang-topic (siya)", en: "she" },
      { de: "Akkusativ", role: "einen Brief (masculine direct object)", tl: "ng-object (ng sulat)", en: "a letter" },
    ],
    note: "Because 'Brief' is masculine (der Brief), the indefinite Akkusativ article takes '-en': 'einen Brief'.",
  },
  {
    id: "A1-01-S3",
    kind: "Sentence (V2 + Case)",
    prompt: "We buy bread at the market.",
    instruction: "Translate this full sentence into German.",
    natural: "Tagalog: Bumibili kami ng tinapay sa palengke. · English: We buy bread at the market.",
    bridgeEn: "[1: We] + [2: buy] + [3: at the market] + [4: bread]",
    bridgeTl: "[1: Kami] + [2: bumibili] + [3: sa palengke] + [4: ng tinapay]",
    cases: [
      { de: "Nominativ", role: "wir (subject)", tl: "ang-topic (kami)", en: "we" },
      { de: "Akkusativ", role: "Brot (uncountable object)", tl: "ng-object (ng tinapay)", en: "bread" },
    ],
    note: "Uncountable mass nouns like 'Brot' need no indefinite article in German ('Wir kaufen auf dem Markt Brot').",
  },
  {
    id: "A1-01-S4",
    kind: "Sentence (V2 + Adverb)",
    prompt: "You speak German very well.",
    instruction: "Translate this full sentence into German (informal singular 'du').",
    natural: "Tagalog: Napakahusay mong magsalita ng Aleman. · English: You speak German very well.",
    bridgeEn: "[1: You] + [2: speak] + [3: very well] + [4: German]",
    bridgeTl: "[1: Ikaw] + [2: nagsasalita] + [3: napakahusay] + [4: ng Aleman]",
    cases: [
      { de: "Nominativ", role: "du (informal singular subject)", tl: "ang-topic (ikaw)", en: "you" },
      { de: "Akkusativ", role: "Deutsch (language object)", tl: "ng-object (ng Aleman)", en: "German" },
    ],
    note: "The irregular verb 'sprechen' shifts its stem vowel from 'e' to 'i' for 'du': 'du sprichst'.",
  },
];

let cachedLogs = [];
let hasEvaluatedCurrentText = false;
let errorsPanelVisible = false;
let canAdvanceNext = false;
let canStopSession = false;
let recentIncorrectTimestamps = [];
let activeItem = CURRICULUM_ITEMS[0];
let completedIds = new Set();
let activeLevel = "A1";
let a2Unlocked = false;
let consecutiveCorrect = 0;
let consecutiveWrong = 0;

function loadSeenPrompts() {
  try {
    const raw = localStorage.getItem(SEEN_PROMPTS_KEY);
    return raw ? new Set(JSON.parse(raw)) : new Set();
  } catch (_) {
    return new Set();
  }
}

function saveSeenPrompt(promptText) {
  if (!promptText || !promptText.trim()) return;
  try {
    const seen = loadSeenPrompts();
    seen.add(promptText.trim().toLowerCase());
    localStorage.setItem(SEEN_PROMPTS_KEY, JSON.stringify([...seen]));
  } catch (_) {}
}

function clearSeenPrompts() {
  try {
    localStorage.removeItem(SEEN_PROMPTS_KEY);
  } catch (_) {}
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function loadCompletedSet() {
  try {
    const raw = localStorage.getItem(COMPLETED_IDS_KEY);
    if (raw) {
      const arr = JSON.parse(raw);
      if (Array.isArray(arr)) {
        completedIds = new Set(arr);
      }
    }
  } catch (_) {
    completedIds = new Set();
  }
}

function saveCompletedSet() {
  try {
    localStorage.setItem(COMPLETED_IDS_KEY, JSON.stringify([...completedIds]));
  } catch (_) {}
}

export function syncLevelButtons() {
  const a1Btn = document.getElementById("levelA1Btn");
  const a2Btn = document.getElementById("levelA2Btn");

  if (a1Btn) {
    const isA1 = activeLevel === "A1";
    a1Btn.disabled = false;
    a1Btn.classList.toggle("is-active", isA1);
    a1Btn.setAttribute("aria-pressed", String(isA1));
    a1Btn.setAttribute("aria-disabled", String(!a2Unlocked));
    a1Btn.title = a2Unlocked
      ? "Switch to CEFR A1"
      : "Active level (A2 unlocks at A1-99)";
  }

  if (a2Btn) {
    a2Btn.disabled = !a2Unlocked;
    const isA2 = activeLevel === "A2" && a2Unlocked;
    a2Btn.classList.toggle("is-active", isA2);
    a2Btn.setAttribute("aria-pressed", String(isA2));
    a2Btn.title = a2Unlocked
      ? "Switch to CEFR A2"
      : "Unlocks when proficiency reaches A1-99";
  }
}

export function selectCefrLevel(level) {
  if (!a2Unlocked) return;
  if (level !== "A1" && level !== "A2") return;
  if (activeLevel === level) return;
  activeLevel = level;
  syncLevelButtons();
}

function renderActiveCurriculumItem(item) {
  activeItem = item;
  const badge = document.getElementById("promptKindBadge");
  const target = document.getElementById("sentenceTarget");
  const sub = document.getElementById("exerciseSub");
  const panel = document.getElementById("contextHelperPanel");

  if (badge) badge.textContent = item.kind;
  if (target) target.textContent = item.prompt;
  if (sub) sub.textContent = item.instruction;

  if (panel) {
    const caseRows = item.cases
      .map(
        (c) => `
        <tr>
          <td><strong>${escapeHtml(c.de)}</strong></td>
          <td>${escapeHtml(c.role)}</td>
          <td>${escapeHtml(c.tl)}</td>
          <td>${escapeHtml(c.en)}</td>
        </tr>`
      )
      .join("");

    panel.innerHTML = `
      <div class="context-row">
        <span class="context-label">Natural Equivalents:</span>
        ${escapeHtml(item.natural)}
      </div>
      <div class="context-row">
        <span class="context-label">Word-for-Word German-Aligned Order (Jumbled Bridge):</span>
        <div class="bridge-grid">
          <div class="bridge-line"><strong>English-to-German slot order:</strong> ${escapeHtml(item.bridgeEn)}</div>
          <div class="bridge-line"><strong>Tagalog-to-German slot order:</strong> ${escapeHtml(item.bridgeTl)}</div>
        </div>
      </div>
      <div class="context-row">
        <span class="context-label">German Cases &amp; Cross-Language Alignment:</span>
        <table class="case-table">
          <thead>
            <tr>
              <th>German Case</th>
              <th>Role</th>
              <th>Tagalog Alignment</th>
              <th>English Alignment</th>
            </tr>
          </thead>
          <tbody>${caseRows}</tbody>
        </table>
      </div>
      <div class="context-row meta">
        <strong>Grammar &amp; Spelling Note:</strong> ${escapeHtml(item.note)}
      </div>
    `;
  }
}

export function hasNonWhitespace(text) {
  return /\S/.test(String(text ?? ""));
}

export function syncActionButtons() {
  const responseEl = document.getElementById("userResponse");
  const text = responseEl ? responseEl.value : "";
  const evalBtn = document.getElementById("evalBtn");
  const nextBtn = document.getElementById("nextBtn");
  const stopBtn = document.getElementById("stopBtn");

  if (evalBtn) {
    evalBtn.disabled = !hasNonWhitespace(text) || hasEvaluatedCurrentText;
  }
  if (nextBtn) {
    nextBtn.disabled = !canAdvanceNext;
  }
  if (stopBtn) {
    stopBtn.disabled = !canStopSession;
  }
}

export function persistCurrentSentence() {
  try {
    localStorage.setItem(ACTIVE_PROMPT_KEY, JSON.stringify({ item: activeItem }));
  } catch (_) {}
}

export function restoreCurrentSentence() {
  loadCompletedSet();
  let chosen = null;
  try {
    const raw = localStorage.getItem(ACTIVE_PROMPT_KEY);
    if (raw) {
      const saved = JSON.parse(raw);
      if (saved && saved.item && saved.item.prompt) {
        chosen = saved.item;
      } else if (saved && saved.id) {
        chosen = CURRICULUM_ITEMS.find((it) => it.id === saved.id) || null;
      }
    }
  } catch (_) {}

  if (!chosen) {
    chosen = CURRICULUM_ITEMS.find((it) => !completedIds.has(it.id)) || CURRICULUM_ITEMS[0];
  }
  renderActiveCurriculumItem(chosen);
  persistCurrentSentence();
}

function recordVerdictOutcome(isCorrect) {
  if (isCorrect) {
    consecutiveCorrect += 1;
    consecutiveWrong = 0;
    canAdvanceNext = true;
    recentIncorrectTimestamps = [];
    canStopSession = false;
    syncActionButtons();
    return;
  }

  consecutiveWrong += 1;
  consecutiveCorrect = 0;
  canAdvanceNext = false;
  const now = Date.now();
  recentIncorrectTimestamps = recentIncorrectTimestamps.filter((ts) => now - ts <= THREE_MINUTES_MS);
  recentIncorrectTimestamps.push(now);

  if (recentIncorrectTimestamps.length >= INCORRECT_THRESHOLD) {
    canStopSession = true;
  }
  syncActionButtons();
}

export function handleStopButtonClick() {
  if (!canStopSession) return;
  openStopConfirmDialog();
}

export function confirmStopYes() {
  persistCurrentSentence();
  closeDialogById("stopConfirmDialog");
  window.close();
  const card = document.querySelector("section.card");
  if (card) {
    card.innerHTML =
      '<p class="meta">Lesson paused. Reopen or refresh this page to resume on your saved prompt.</p>';
  }
}

export function confirmStopNo() {
  closeDialogById("stopConfirmDialog");
  recentIncorrectTimestamps = [];
  canStopSession = false;
  syncActionButtons();
}

export function handleResponseEdited() {
  hasEvaluatedCurrentText = false;
  syncActionButtons();
}

export function formatProficiencyBand(statusCode) {
  const code = String(statusCode || "A1-00").trim();
  const match = code.match(/^([A-C][12])-(\d{2})$/i);
  if (!match) return code;
  const level = match[1].toUpperCase();
  const score = parseInt(match[2], 10);
  const subBand = score < 50 ? `${level}.1` : `${level}.2`;
  return `${level}-${match[2]} (${subBand})`;
}

function updateProficiencyDisplay(langName, statusCode) {
  const normalizedStatus = String(statusCode || "A1-00").trim();
  const baseLevel = normalizedStatus.split("-")[0] || "A1";
  const targetEl = document.getElementById("targetProfValue");
  const currentEl = document.getElementById("currentProfValue");

  if (targetEl) targetEl.textContent = `${langName || "German"} · ${baseLevel}`;
  if (currentEl) currentEl.textContent = formatProficiencyBand(normalizedStatus);

  if (normalizedStatus.toUpperCase().endsWith("-99")) {
    a2Unlocked = true;
  }
  syncLevelButtons();
}

function renderErrorLogs() {
  const logContainer = document.getElementById("errorLogList");
  if (!cachedLogs || cachedLogs.length === 0) {
    logContainer.innerHTML = '<div class="meta">No error logs recorded yet.</div>';
    return;
  }

  logContainer.innerHTML = cachedLogs
    .map((entry) => {
      const catText = escapeHtml(entry.Error_Category ?? entry.ErrorCat_ID ?? "UNCATEGORIZED");
      const descText = escapeHtml(entry.Error_Description ?? "");
      const idText = escapeHtml(entry.Error_ID ?? "ERR");
      const sylText = escapeHtml(entry.Syllabus_ID ?? "");
      const tsText = escapeHtml(entry.Timestamp_UTC8 ?? "");

      return `
        <div class="log-entry">
          <div class="log-top">
            <span>${catText}</span>
            <span class="meta">${sylText}</span>
          </div>
          <div>${descText}</div>
          <div class="log-meta" style="margin-top: 4px;">${idText} · ${tsText}</div>
        </div>
      `;
    })
    .join("");
}

export function toggleErrorPanel() {
  const viewErrorsBtn = document.getElementById("viewErrorsBtn");
  if (viewErrorsBtn.disabled) return;

  errorsPanelVisible = !errorsPanelVisible;
  const panel = document.getElementById("errorsPanel");
  panel.style.display = errorsPanelVisible ? "block" : "none";
  viewErrorsBtn.textContent = errorsPanelVisible ? "Hide Your Errors" : "View Your Errors";
  if (errorsPanelVisible) {
    renderErrorLogs();
  }
}

export async function loadInitialState() {
  restoreCurrentSentence();
  syncLevelButtons();
  try {
    const res = await fetch(`${API_BASE}/api/state`);
    if (!res.ok) return;
    const data = await res.json();

    const l2Obj = data.language_context?.target_language;
    if (l2Obj) {
      updateProficiencyDisplay(l2Obj.Language || "German", l2Obj.Status || "A1-00");
    }

    cachedLogs = data.recent_error_logs || [];
    if (cachedLogs.length > 0) {
      const viewErrorsBtn = document.getElementById("viewErrorsBtn");
      if (viewErrorsBtn) viewErrorsBtn.disabled = false;
    }
  } catch (err) {
    console.warn("Service state unavailable:", err);
  } finally {
    syncActionButtons();
  }
}

export async function submitEvaluation() {
  const syllabusId = document.getElementById("syllabusSelect").value;
  const sentenceText = document.getElementById("sentenceTarget").textContent.trim();
  const responseEl = document.getElementById("userResponse");
  const text = responseEl.value.trim();
  const slow = document.getElementById("slowPace").checked;
  const dyslexia = document.getElementById("dyslexiaSpacing").checked;
  const evalBtn = document.getElementById("evalBtn");
  const viewErrorsBtn = document.getElementById("viewErrorsBtn");

  if (!hasNonWhitespace(text)) {
    syncActionButtons();
    return;
  }

  evalBtn.disabled = true;
  startToastStopwatch();

  try {
    const res = await fetch(`${API_BASE}/api/evaluate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        syllabus_id: syllabusId,
        prompt_text: `${activeItem.kind} — Translate into German: ${sentenceText}`,
        user_response: text,
        slow_pace: slow,
        dyslexia_mode: dyslexia,
        cefr_band: activeLevel,
        consecutive_correct: consecutiveCorrect,
        consecutive_wrong: consecutiveWrong,
      }),
    });

    const data = await res.json();
    stopToastStopwatch();

    if (res.status === 422) {
      hasEvaluatedCurrentText = true;
      showLanguageWarningDialog(data.detail, "Language Check");
      return;
    }

    if (!res.ok) {
      throw new Error(data.detail || "Evaluation error");
    }

    hasEvaluatedCurrentText = true;
    viewErrorsBtn.disabled = false;

    if (data.target_status) {
      updateProficiencyDisplay("German", data.target_status);
    }

    const newErrors = data.logged_errors || [];
    if (newErrors.length > 0) {
      cachedLogs = [...newErrors, ...cachedLogs];
      if (errorsPanelVisible) {
        renderErrorLogs();
      }
    }

    showVerdictDialog(data, (wasCorrect) => {
      recordVerdictOutcome(Boolean(wasCorrect));
    });
  } catch (err) {
    stopToastStopwatch();
    hasEvaluatedCurrentText = false;
    showLanguageWarningDialog(`Evaluation could not complete: ${err.message}`, "Evaluation Notice");
  } finally {
    syncActionButtons();
  }
}