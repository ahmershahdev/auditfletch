const searchForm = document.querySelector(".record-search");
const suggestions = document.querySelector(".search-suggestions");
const searchField = searchForm.elements.q;
let pendingSearch;
let delay;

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
  for (const link of suggestions.querySelectorAll("a")) link.removeAttribute("href");
  pendingSearch = new AbortController();
  params.set("suggest", "1");
  delay = setTimeout(() => updateSuggestions(params, pendingSearch.signal), 240);
}

searchForm.addEventListener("input", suggestRecords);
searchField.addEventListener("keydown", event => {
  if (event.key === "ArrowDown" && suggestions.querySelector("a[href]")) {
    event.preventDefault();
    suggestions.querySelector("a[href]").focus();
  }
});
