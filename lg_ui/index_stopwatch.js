const DONUT_CIRCUMFERENCE = 2 * Math.PI * 12;

let stopwatchTimer = null;
let evalStartMs = 0;

export function startToastStopwatch(label = "Evaluating response...") {
  const toast = document.getElementById("evalToast");
  const fill = document.getElementById("donutFill");
  const timeEl = document.getElementById("stopwatchLabel");
  const labelEl = document.getElementById("toastLabel");
  if (!toast || !fill || !timeEl || !labelEl) return;

  fill.style.strokeDasharray = `${DONUT_CIRCUMFERENCE}`;
  fill.style.strokeDashoffset = `${DONUT_CIRCUMFERENCE}`;
  timeEl.textContent = "0.0s";
  labelEl.textContent = label;
  toast.classList.remove("slow-warning");
  toast.style.display = "flex";

  evalStartMs = performance.now();
  clearInterval(stopwatchTimer);
  stopwatchTimer = setInterval(() => {
    const elapsedSec = (performance.now() - evalStartMs) / 1000;
    timeEl.textContent = `${elapsedSec.toFixed(1)}s`;

    const cycleProgress = (elapsedSec % 5.0) / 5.0;
    fill.style.strokeDashoffset = `${DONUT_CIRCUMFERENCE * (1 - cycleProgress)}`;

    if (elapsedSec > 5.0) {
      toast.classList.add("slow-warning");
      labelEl.textContent = "Taking >5s — check model latency";
    }
  }, 100);
}

export function stopToastStopwatch() {
  clearInterval(stopwatchTimer);
  stopwatchTimer = null;
  const toast = document.getElementById("evalToast");
  if (!toast) return;
  toast.style.display = "none";
  toast.classList.remove("slow-warning");
}