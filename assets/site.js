(function () {
  const root = document.documentElement;
  const buttons = Array.from(document.querySelectorAll(".lang-button"));

  function setLang(lang) {
    const zh = lang === "zh";
    root.lang = zh ? "zh-CN" : "en";
    document.querySelectorAll("[data-zh]").forEach((el) => {
      if (!Object.prototype.hasOwnProperty.call(el.dataset, "enHtml")) {
        el.dataset.enHtml = el.innerHTML;
        el.dataset.zhHtml = el.getAttribute("data-zh");
      }
      el.innerHTML = zh ? el.dataset.zhHtml : el.dataset.enHtml;
    });
    buttons.forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.lang === lang)));
    try { localStorage.setItem("envtoldb_lang", lang); } catch (_) {}
  }

  window.setLang = setLang;
  buttons.forEach((button) => button.addEventListener("click", () => setLang(button.dataset.lang)));

  const form = document.querySelector("[data-site-search]");
  if (form) {
    const input = form.querySelector("input");
    const results = form.querySelector(".search-results");
    let entries = [];
    fetch(form.dataset.index)
      .then((response) => response.ok ? response.json() : [])
      .then((data) => { entries = data; })
      .catch(() => {});

    function render() {
      const query = input.value.trim().toLowerCase();
      results.replaceChildren();
      if (query.length < 2) return;
      const matches = entries.filter((entry) => `${entry.title} ${entry.title_zh} ${entry.keywords}`.toLowerCase().includes(query)).slice(0, 8);
      for (const entry of matches) {
        const li = document.createElement("li");
        const link = document.createElement("a");
        link.href = entry.href;
        link.textContent = entry.title;
        li.appendChild(link);
        results.appendChild(li);
      }
      if (!matches.length) {
        const li = document.createElement("li");
        li.textContent = root.lang === "zh" ? "没有匹配的页面。" : "No matching pages.";
        li.style.color = "var(--muted)";
        li.style.fontSize = "12px";
        li.style.paddingTop = "8px";
        results.appendChild(li);
      }
    }

    input.addEventListener("input", render);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const query = input.value.trim().toLowerCase();
      if (query.length < 2) return;
      const match = entries.find((entry) => `${entry.title} ${entry.title_zh} ${entry.keywords}`.toLowerCase().includes(query));
      if (match) window.location.href = match.href;
      else render();
    });
  }

  let lang = "en";
  try { lang = localStorage.getItem("envtoldb_lang") || "en"; } catch (_) {}
  setLang(lang);
})();
