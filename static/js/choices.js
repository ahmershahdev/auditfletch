// Keep the form's native select as the source for validation and submission.
function alpineSelect(select, index) {
  const label = select.labels[0];
  if (!label && !select.getAttribute("aria-label")) return;
  const field = document.createElement("div");
  field.className = "choice-field";
  const button = document.createElement("button");
  button.type = "button";
  button.id = `choice-button-${index}`;
  button.className = "choice-button";
  button.setAttribute("role", "combobox");
  button.setAttribute("aria-expanded", "false");
  button.setAttribute("aria-haspopup", "listbox");
  const name = select.getAttribute("aria-label") || label.textContent.trim();
  button.setAttribute("aria-label", name);
  for (const attribute of ["aria-describedby", "aria-invalid"]) {
    if (select.hasAttribute(attribute)) button.setAttribute(attribute, select.getAttribute(attribute));
  }
  button.setAttribute("aria-required", String(select.required));
  button.disabled = select.disabled;

  const panel = document.createElement("div");
  panel.id = `choice-list-${index}`;
  panel.className = "choice-panel";
  panel.popover = "manual";
  panel.setAttribute("role", "listbox");
  panel.setAttribute("aria-label", name);
  button.setAttribute("aria-controls", panel.id);
  panel.append(document.querySelector("#ridge-guide").content.cloneNode(true));

  const options = Array.from(select.options, (item, position) => {
    const option = document.createElement("div");
    option.textContent = /^-+$/.test(item.label) ? "No selection" : item.label;
    option.id = `${panel.id}-${position}`;
    option.setAttribute("role", "option");
    option.setAttribute("aria-disabled", String(item.disabled));
    panel.append(option);
    return option;
  });
  select.before(field);
  field.append(select, button, panel);
  select.classList.add("choice-native");
  select.tabIndex = -1;
  select.setAttribute("aria-hidden", "true");
  if (label) label.htmlFor = button.id;
  let cursor;
  let letters = "";
  let typedAt = 0;

  function sync() {
    button.textContent = options[select.selectedIndex].textContent;
    button.setAttribute("aria-invalid", String(select.matches(":user-invalid") || select.getAttribute("aria-invalid") === "true"));
    options.forEach((option, i) => option.setAttribute("aria-selected", String(i === select.selectedIndex)));
  }

  function highlight(next) {
    options[cursor].classList.remove("highlight");
    cursor = next;
    const active = options[cursor];
    active.classList.add("highlight");
    button.setAttribute("aria-activedescendant", active.id);
    active.scrollIntoView({block: "nearest", behavior: "instant"});
  }

  function open() {
    // Finish focus scrolling before anchoring the panel to the trigger.
    button.scrollIntoView({block: "nearest", behavior: "instant"});
    const bounds = button.getBoundingClientRect();
    positionChoice(panel, bounds);
    panel.showPopover();
    button.setAttribute("aria-expanded", "true");
    cursor = select.selectedIndex;
    highlight(cursor);
  }

  function choose() {
    panel.hidePopover();
    button.focus({preventScroll: true});
    if (select.selectedIndex === cursor) return;
    select.selectedIndex = cursor;
    select.dispatchEvent(new Event("input", {bubbles: true}));
    select.dispatchEvent(new Event("change", {bubbles: true}));
  }

  panel.addEventListener("beforetoggle", event => {
    if (event.newState === "closed") {
      button.setAttribute("aria-expanded", "false");
      button.removeAttribute("aria-activedescendant");
      options[cursor].classList.remove("highlight");
      letters = "";
    }
  });
  button.addEventListener("click", () => {
    if (panel.matches(":popover-open")) panel.hidePopover();
    else open();
  });
  panel.addEventListener("mousedown", event => event.preventDefault());
  panel.addEventListener("click", event => {
    const next = options.indexOf(event.target);
    if (next < 0 || select.options[next].disabled) return;
    cursor = next;
    choose();
  });
  button.addEventListener("keydown", event => {
    const key = event.key;
    if (key === "Tab" || key === "Escape") {
      panel.hidePopover();
      return;
    }
    const visible = panel.matches(":popover-open");
    const accept = key === "Enter" || key === " ";
    if (accept && !visible) return;
    const direction = {ArrowDown: 1, ArrowUp: -1, Home: 1, End: -1}[key];
    const typing = key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey;
    if (!accept && !direction && !typing) return;
    event.preventDefault();
    if (!visible) open();
    if (accept) {
      choose();
      return;
    }
    if (typing) {
      const now = performance.now();
      letters = (now - typedAt < 650 ? letters : "") + key.toLowerCase();
      typedAt = now;
      const match = Array.from(select.options).findIndex(item =>
        !item.disabled && item.label.toLowerCase().startsWith(letters));
      if (match >= 0) highlight(match);
      return;
    }
    let next = cursor + direction;
    if (key === "Home") next = 0;
    if (key === "End") next = options.length - 1;
    while (select.options[next]?.disabled) next += direction;
    if (options[next]) highlight(next);
  });
  select.addEventListener("change", sync);
  select.addEventListener("invalid", event => {
    event.preventDefault();
    button.setAttribute("aria-invalid", "true");
    button.focus();
    open();
  });
  select.form.addEventListener("reset", () => queueMicrotask(sync));
  select.addEventListener("focus", () => button.focus());
  button.addEventListener("blur", () => panel.hidePopover());
  sync();
}

function positionChoice(panel, bounds) {
  const gap = 9;
  const below = innerHeight - bounds.bottom - gap;
  const above = bounds.top - gap;
  const up = below < 230 && above > below;
  const width = Math.min(Math.max(236, bounds.width), innerWidth - 24);
  panel.style.width = `${width}px`;
  panel.style.left = `${Math.min(Math.max(12, bounds.left), innerWidth - width - 12)}px`;
  panel.style.maxHeight = `${Math.min(320, (up ? above : below) - 12)}px`;
  panel.style.top = up ? "auto" : `${bounds.bottom + gap}px`;
  panel.style.bottom = up ? `${innerHeight - bounds.top + gap}px` : "auto";
  panel.classList.toggle("above", up);
}

if (HTMLElement.prototype.showPopover) {
  document.querySelectorAll("form select:not([multiple]):not([size]):has(option:checked)").forEach(alpineSelect);
  function updateChoices(event) {
    const panel = document.querySelector(".choice-panel:popover-open");
    if (!panel || (event.target !== window && panel.parentElement.contains(event.target))) return;
    // Focus can keep scrolling after Enter opens the menu. Follow the trigger while it is visible.
    if (event.type === "scroll") {
      const bounds = panel.previousElementSibling.getBoundingClientRect();
      if (bounds.bottom > 0 && bounds.top < innerHeight) {
        positionChoice(panel, bounds);
        return;
      }
    }
    panel.hidePopover();
  }
  window.addEventListener("resize", updateChoices);
  document.addEventListener("scroll", updateChoices, true);
  document.addEventListener("pointerdown", updateChoices);
}
