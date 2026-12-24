const themeButton = document.querySelector("[data-theme-toggle]");
if (themeButton) {
  const root = document.documentElement;
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  let dark = root.dataset.theme === "dark";

  function renderTheme() {
    root.dataset.theme = dark ? "dark" : "light";
    themeButton.setAttribute("aria-checked", String(dark));
    themeButton.title = dark ? "Switch to light mode" : "Switch to dark mode";
  }

  renderTheme();

  // A sideways flick can finish beyond the small switch. Leave vertical swipes to scrolling.
  let touchStart;
  themeButton.addEventListener("touchstart", event => {
    touchStart = event.touches.length === 1 ? event.touches[0] : null;
  }, { passive: true });
  themeButton.addEventListener("touchend", event => {
    if (!touchStart) return;
    const dx = event.changedTouches[0].clientX - touchStart.clientX;
    const dy = event.changedTouches[0].clientY - touchStart.clientY;
    touchStart = null;
    const tap = Math.hypot(dx, dy) < 8;
    const flick = Math.abs(dx) >= 18 && Math.abs(dx) > Math.abs(dy);
    if (event.cancelable && (tap || flick)) {
      event.preventDefault();
      themeButton.click();
    }
  }, { passive: false });

  themeButton.addEventListener("click", () => {
    dark = !dark;
    try { localStorage.setItem("auditfletch-theme", dark ? "dark" : "light"); } catch {}
    if (reducedMotion.matches || !document.startViewTransition) {
      renderTheme();
      return;
    }

    // Anchor the reveal to the departing sun or moon, including keyboard activation.
    const orb = themeButton.querySelector(".sky-disc").getBoundingClientRect();
    const x = orb.left + orb.width / 2;
    const y = orb.top + orb.height / 2;
    const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    root.style.setProperty("--eclipse-origin", `${x}px ${y}px`);
    root.style.setProperty("--eclipse-radius", `${Math.ceil(radius)}px`);
    document.startViewTransition(renderTheme);
  });
}
const menu = document.querySelector(".menu-button");
const sidebar = document.querySelector(".sidebar");
if (menu && sidebar) {
  function closeMenu() {
    sidebar.classList.remove("open");
    menu.setAttribute("aria-expanded", "false");
  }
  menu.addEventListener("click", () => {
    const open = sidebar.classList.toggle("open");
    menu.setAttribute("aria-expanded", String(open));
    if (open) sidebar.querySelector("a").focus();
  });
  document.addEventListener("click", event => {
    if (!sidebar.contains(event.target) && !menu.contains(event.target)) closeMenu();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && sidebar.classList.contains("open")) {
      closeMenu();
      menu.focus();
    }
  });
}

const publicMenu = document.querySelector(".public-menu-button");
const publicNav = document.querySelector(".public-nav");
if (publicMenu && publicNav) {
  const dropdowns = [...publicNav.querySelectorAll(".nav-dropdown")];
  const mobileViewport = window.matchMedia("(max-width: 940px)");
  function closePublicNavigation() {
    publicNav.classList.remove("open");
    publicMenu.setAttribute("aria-expanded", "false");
    publicNav.inert = mobileViewport.matches;
    dropdowns.forEach(dropdown => { dropdown.open = false; });
  }
  closePublicNavigation();
  publicMenu.addEventListener("click", () => {
    if (publicNav.classList.contains("open")) {
      closePublicNavigation();
    } else {
      publicNav.inert = false;
      publicNav.classList.add("open");
      publicMenu.setAttribute("aria-expanded", "true");
      publicNav.querySelector("summary").focus();
    }
  });
  dropdowns.forEach(dropdown => {
    dropdown.querySelector("summary").addEventListener("click", () => {
      if (!dropdown.open) dropdowns.filter(other => other !== dropdown).forEach(other => { other.open = false; });
    });
    dropdown.addEventListener("focusout", event => {
      if (event.relatedTarget && !dropdown.contains(event.relatedTarget)
          && (!mobileViewport.matches || !publicNav.contains(event.relatedTarget))) {
        dropdown.open = false;
      }
    });
  });
  document.addEventListener("click", event => {
    if (!publicNav.contains(event.target) && !publicMenu.contains(event.target)) {
      const restoreFocus = publicNav.classList.contains("open") && publicNav.contains(document.activeElement);
      closePublicNavigation();
      if (restoreFocus) publicMenu.focus();
    }
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      const active = dropdowns.find(dropdown => dropdown.open);
      if (active) { active.open = false; active.querySelector("summary").focus(); }
      else if (publicNav.classList.contains("open")) {
        closePublicNavigation();
        publicMenu.focus();
      }
    }
  });
  mobileViewport.addEventListener("change", closePublicNavigation);
}

document.querySelectorAll('input[type="password"]').forEach(input => {
  const shell = document.createElement("div");
  shell.className = "password-shell";
  input.before(shell);
  shell.append(input);
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "password-toggle";
  toggle.setAttribute("aria-label", "Show password");
  toggle.setAttribute("aria-pressed", "false");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.8");
  svg.setAttribute("aria-hidden", "true");
  const eye = document.createElementNS(svg.namespaceURI, "path");
  eye.setAttribute("d", "M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z");
  const pupil = document.createElementNS(svg.namespaceURI, "circle");
  pupil.setAttribute("cx", "12"); pupil.setAttribute("cy", "12"); pupil.setAttribute("r", "2.5");
  const slash = document.createElementNS(svg.namespaceURI, "path");
  slash.setAttribute("d", "M3 3 21 21"); slash.setAttribute("visibility", "hidden");
  svg.append(eye, pupil, slash);
  toggle.append(svg);
  shell.append(toggle);
  toggle.addEventListener("click", () => {
    const visible = input.type === "password";
    input.type = visible ? "text" : "password";
    toggle.setAttribute("aria-label", visible ? "Hide password" : "Show password");
    toggle.setAttribute("aria-pressed", String(visible));
    slash.setAttribute("visibility", visible ? "visible" : "hidden");
  });
  if (["password1", "new_password1"].includes(input.name)) {
    const indicator = document.createElement("div");
    indicator.className = "strength-indicator";
    indicator.dataset.strength = "0";
    const meter = document.createElement("div");
    meter.className = "strength-track";
    meter.setAttribute("role", "meter");
    meter.setAttribute("aria-label", "Password strength estimate");
    meter.setAttribute("aria-valuemin", "0");
    meter.setAttribute("aria-valuemax", "4");
    const fill = document.createElement("span");
    fill.className = "strength-fill";
    fill.setAttribute("aria-hidden", "true");
    meter.append(fill);
    const meta = document.createElement("div");
    meta.className = "strength-meta";
    const label = document.createElement("small");
    label.textContent = "Password strength estimate";
    const state = document.createElement("small");
    state.className = "strength-state";
    state.setAttribute("aria-live", "polite");
    meta.append(label, state);
    indicator.append(meter, meta);
    shell.after(indicator);
    function updateStrength() {
      const value = input.value;
      const score = Number(value.length >= 12) + Number(value.length >= 16)
        + Number(/[a-z]/.test(value) && /[A-Z]/.test(value)) + Number(/[0-9]/.test(value) && /[^\w\s]/.test(value));
      const level = !value ? 0 : value.length < 12 ? 1 : score;
      const status = !value ? "Enter a password" : value.length < 12 ? "Too short" : ["", "Weak", "Fair", "Good", "Strong"][level];
      indicator.dataset.strength = String(level);
      meter.setAttribute("aria-valuenow", String(level));
      meter.setAttribute("aria-valuetext", status);
      if (state.textContent !== status) state.textContent = status;
    }
    input.addEventListener("input", updateStrength);
    input.addEventListener("change", updateStrength);
    updateStrength();
  }
});

document.querySelectorAll('[data-captcha-mode="v3"]').forEach(box => {
  const form = box.closest("form");
  const tokenField = box.querySelector('[name="g-recaptcha-response"]');
  const error = box.querySelector(".captcha-error");
  if (!form || !tokenField) return;
  let currentCheck;
  let submitting = false;
  form.addEventListener("submit", event => {
    if (submitting) return;
    event.preventDefault();
    if (currentCheck) return;
    tokenField.value = "";
    const check = {};
    currentCheck = check;
    const deadline = setTimeout(fail, 12000);
    error.textContent = "";
    const button = form.querySelector('[type="submit"]');
    if (button) button.disabled = true;
    function fail() {
      clearTimeout(deadline);
      if (currentCheck !== check) return;
      currentCheck = null;
      if (button) button.disabled = false;
      error.textContent = "The security check could not load. Please try again.";
    }
    if (!window.grecaptcha || !window.grecaptcha.ready) { fail(); return; }
    window.grecaptcha.ready(() => {
      if (currentCheck !== check) return;
      window.grecaptcha.execute(box.dataset.captchaKey, {action: box.dataset.captchaAction}).then(token => {
        // Defer until the original submit event has finished, even with a cached response.
        setTimeout(() => {
          if (currentCheck !== check) return;
          clearTimeout(deadline);
          tokenField.value = token;
          submitting = true;
          if (button) button.disabled = false;
          currentCheck = null;
          form.requestSubmit();
          submitting = false;
        }, 0);
      }).catch(fail);
    });
  });
});

window.auditfletchCaptchaReady = function () {
  document.querySelectorAll("[data-captcha-widget]").forEach(slot => {
    const message = slot.nextElementSibling;
    let renderedSize;
    let widgetId;

    function fitCheckbox() {
      const size = slot.clientWidth < 304 ? "compact" : "normal";
      if (size === renderedSize) return;
      if (renderedSize) window.grecaptcha.reset(widgetId);
      renderedSize = size;
      const target = document.createElement("div");
      slot.replaceChildren(target);
      function setMessage(text) {
        if (slot.firstElementChild === target) message.textContent = text;
      }
      setMessage("");
      widgetId = window.grecaptcha.render(target, {
        sitekey: slot.dataset.sitekey,
        size,
        theme: "light",
        "error-callback": () => {
          setMessage("The security check could not load. Reload this page to try again.");
        },
        "expired-callback": () => {
          setMessage("The check expired. Please tick the box again.");
        },
        callback: () => setMessage(""),
      });
    }

    fitCheckbox();
    new ResizeObserver(fitCheckbox).observe(slot);
  });
};

const tour = document.querySelector(".review-tour");
if (tour) {
  const stages = tour.querySelector(".review-stages");
  const tabs = [...stages.querySelectorAll("a")];
  const records = tabs.map(tab => tour.querySelector(tab.hash));
  const controls = tour.querySelector(".review-controls");
  const [previous, next] = controls.querySelectorAll("button");
  const motion = matchMedia("(prefers-reduced-motion: no-preference) and (hover: hover)");
  let current = 0;

  function resetTilt() {
    tour.style.removeProperty("--turn");
    tour.style.removeProperty("--lean");
  }

  function selectStep(index, focus = false) {
    const position = (index + tabs.length) % tabs.length;
    tour.classList.toggle("backward", index < current);
    current = position;
    tabs.forEach((tab, i) => {
      const active = i === position;
      tab.tabIndex = active ? 0 : -1;
      tab.setAttribute("aria-selected", String(active));
      records[i].hidden = !active;
    });
    controls.querySelector("[role=status]").textContent = `Step ${current + 1} of ${tabs.length}`;
    if (focus) tabs[current].focus();
  }

  stages.setAttribute("role", "tablist");
  tabs.forEach((tab, i) => {
    tab.id = `stage-${records[i].id}`;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", records[i].id);
    records[i].setAttribute("role", "tabpanel");
    records[i].setAttribute("aria-labelledby", tab.id);
    tab.addEventListener("click", event => {
      event.preventDefault();
      selectStep(i);
    });
    tab.addEventListener("keydown", event => {
      const destinations = {ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: tabs.length - 1};
      if (event.key === " ") {
        event.preventDefault();
        selectStep(i);
      } else if (Object.hasOwn(destinations, event.key)) {
        event.preventDefault();
        selectStep(destinations[event.key], true);
      }
    });
  });
  previous.addEventListener("click", () => selectStep(current - 1));
  next.addEventListener("click", () => selectStep(current + 1));
  const desk = tour.querySelector(".review-desk");
  desk.addEventListener("pointermove", event => {
    if (!motion.matches || event.pointerType === "touch") return;
    const bounds = desk.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width;
    const y = (event.clientY - bounds.top) / bounds.height;
    tour.style.setProperty("--turn", `${(x - 0.5) * 20}deg`);
    tour.style.setProperty("--lean", `${(0.5 - y) * 14}deg`);
  });
  desk.addEventListener("pointerleave", resetTilt);
  motion.addEventListener("change", resetTilt);
  controls.hidden = false;
  selectStep(Math.max(0, tabs.findIndex(tab => tab.hash === location.hash)));
}

const returnTop = document.querySelector(".return-top");
if (returnTop) {
  const root = document.documentElement;
  let ascentStart = 0;
  let resetTimer;

  function stopClimb() {
    ascentStart = 0;
    returnTop.classList.remove("climbing");
    returnTop.style.removeProperty("--ascent");
    clearTimeout(resetTimer);
  }

  function updateReturnTop() {
    const y = Math.max(0, window.scrollY);
    const distance = Math.max(1, root.scrollHeight - innerHeight);
    returnTop.style.setProperty("--progress", Math.min(1, y / distance));
    if (ascentStart) {
      const climbed = 1 - y / ascentStart;
      returnTop.style.setProperty("--ascent", Math.max(0, climbed));
      if (y < 1) stopClimb();
    }
    returnTop.hidden = !ascentStart && y < Math.min(innerHeight * 0.65, 480);
  }

  returnTop.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (window.scrollY > 0 && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
      ascentStart = window.scrollY;
      returnTop.classList.add("climbing");
      // Restore the tracker if a wheel or touch gesture interrupts native scrolling.
      clearTimeout(resetTimer);
      resetTimer = setTimeout(() => {
        stopClimb();
        updateReturnTop();
      }, 2400);
    }
    document.body.focus({preventScroll: true});
  });
  window.addEventListener("scroll", updateReturnTop, {passive: true});
  window.addEventListener("resize", updateReturnTop);
  window.addEventListener("pageshow", updateReturnTop);
  updateReturnTop();
}

const sample = document.querySelector(".sample");
if (sample) {
  const filters = sample.querySelectorAll("[data-check]");
  const records = sample.querySelectorAll("[data-kind]");
  sample.querySelector(".sample-filters").hidden = false;
  filters.forEach(filter => {
    filter.addEventListener("click", () => {
      const kind = filter.dataset.check;
      filters.forEach(button => button.setAttribute("aria-pressed", String(button === filter)));
      records.forEach(row => { row.hidden = kind !== "all" && row.dataset.kind !== kind; });
    });
  });
}

const connection = document.getElementById("connection");
let reconnectTimer;
function showConnection() {
  clearTimeout(reconnectTimer);
  connection.hidden = false;
  if (!navigator.onLine) {
    connection.textContent = "Offline. Keep this tab open to preserve your entries.";
    return;
  }
  connection.textContent = "Back online. Review your entries before submitting.";
  reconnectTimer = setTimeout(() => { connection.hidden = true; }, 6000);
}
if (connection) {
  window.addEventListener("offline", showConnection);
  window.addEventListener("online", showConnection);
  if (!navigator.onLine) showConnection();
  document.addEventListener("submit", event => {
    const form = event.target;
    if (event.defaultPrevented || form.method !== "post") return;
    if (!navigator.onLine || form.getAttribute("aria-busy") === "true") {
      event.preventDefault();
      if (!navigator.onLine) showConnection();
      return;
    }
    form.setAttribute("aria-busy", "true");
    setTimeout(() => form.removeAttribute("aria-busy"), 30000);
  });
  window.addEventListener("pageshow", () => {
    document.querySelectorAll("form[aria-busy]").forEach(form => form.removeAttribute("aria-busy"));
  });
}
