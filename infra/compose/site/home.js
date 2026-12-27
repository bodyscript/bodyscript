// The scan line: drag it, or use the arrow keys. Without this file the page still works; the line just rests.
const scan = document.getElementById("scan");
const handle = document.getElementById("handle");
let at = 64;

function move(percent) {
  at = Math.min(100, Math.max(0, percent));
  scan.classList.add("moved");
  scan.style.setProperty("--p", `${at}%`);
  handle.setAttribute("aria-valuenow", String(Math.round(at)));
}

function follow(event) {
  const box = scan.querySelector(".stage").getBoundingClientRect();
  move(((event.clientY - box.top) / box.height) * 100);
}

handle.addEventListener("pointerdown", (event) => {
  event.preventDefault();
  handle.focus({ preventScroll: true });
  handle.setPointerCapture(event.pointerId);
  handle.addEventListener("pointermove", follow);
});
for (const end of ["pointerup", "pointercancel"]) {
  handle.addEventListener(end, () => handle.removeEventListener("pointermove", follow));
}
handle.addEventListener("keydown", (event) => {
  const step = { ArrowDown: 5, ArrowUp: -5, PageDown: 20, PageUp: -20, Home: -100, End: 100 }[event.key];
  if (!step) return;
  event.preventDefault();
  move(at + step);
});
