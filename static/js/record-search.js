const searchForm = document.querySelector(".record-search");
const suggestions = document.querySelector(".search-suggestions");
const searchField = searchForm.elements.q;
const toggleSuggestions = searchForm.querySelector(".suggestion-toggle");
const searchProgress = document.getElementById("search-progress");
const typingDelay = 90;
let pendingSearch;
let delay;

function setOpen(open) {
  suggestions.hidden = !open;
  toggleSuggestions.setAttribute("aria-expanded", String(open));
}

setOpen(false);
toggleSuggestions.hidden = false;
searchForm.classList.add("has-dropdown");

searchField.addEventListener("focus", () => setOpen(true));
searchField.addEventListener("click", () => setOpen(true));
toggleSuggestions.addEventListener("click", () => setOpen(suggestions.hidden));
document.addEventListener("pointerdown", event => {
  if (!event.target.closest(".search-anchor")) setOpen(false);
});
searchForm.addEventListener("focusout", event => {
  if (event.relatedTarget && !event.relatedTarget.closest(".search-anchor")) setOpen(false);
});

async function updateSuggestions(params, signal) {
  try {
    const response = await fetch(searchForm.action + "?" + params, { signal });
    if (!response.ok || response.redirected) throw new Error("Search unavailable");
    const html = await response.text();
    if (signal.aborted) return;
    const fragment = new DOMParser().parseFromString(html, "text/html");
    suggestions.replaceChildren(...fragment.body.childNodes);
  } catch {
    if (!signal.aborted) suggestions.textContent = "Suggestions unavailable. Press Enter to search.";
  }
}

function suggestRecords() {
  clearTimeout(delay);
  pendingSearch?.abort();
  const params = new URLSearchParams(new FormData(searchForm));
  params.set("q", searchField.value.trim());
  setOpen(true);
  if (!suggestions.querySelector(".search-progress")) {
    suggestions.replaceChildren(searchProgress.content.cloneNode(true));
  }
  pendingSearch = new AbortController();
  params.set("suggest", "1");
  const { signal } = pendingSearch;
  delay = setTimeout(() => updateSuggestions(params, signal), typingDelay);
}

searchForm.addEventListener("input", suggestRecords);
searchForm.addEventListener("keydown", event => {
  if (event.key === "Escape" && !suggestions.hidden) {
    event.preventDefault();
    searchField.focus();
    setOpen(false);
  }
  if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
  const links = [...suggestions.querySelectorAll("a[href]")];
  const index = links.indexOf(event.target);
  if (event.target !== searchField && index < 0) return;
  event.preventDefault();
  setOpen(true);
  const step = event.key === "ArrowDown" ? 1 : -1;
  const next = index < 0 && step < 0 ? links.length - 1 : index + step;
  (links[next] || searchField).focus();
});
