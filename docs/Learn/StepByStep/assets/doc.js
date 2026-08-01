/* Ant Kingdom docs — copy buttons, checklist memory, and TH/EN language filter.
   Runs from file:// so storage access is wrapped in try/catch. */

(function () {
  "use strict";

  // ---------- tiny storage helpers ----------
  function get(key, fallback) {
    try { var v = localStorage.getItem(key); return v === null ? fallback : v; }
    catch (e) { return fallback; }
  }
  function set(key, value) {
    try { localStorage.setItem(key, value); } catch (e) { /* ignore */ }
  }

  // ---------- language filter ----------
  // Default is "both": Thai and English side by side, no switching needed.
  // The buttons are an optional focus mode (e.g. when sharing with an English reader).
  var LANG_KEY = "antkingdom:lang";
  var MODES = [
    { id: "both", label: "TH + EN" },
    { id: "th", label: "TH" },
    { id: "en", label: "EN" }
  ];

  function applyLang(mode) {
    document.body.classList.remove("lang-both", "lang-th", "lang-en");
    document.body.classList.add("lang-" + mode);
    document.querySelectorAll(".langbar button").forEach(function (b) {
      b.classList.toggle("active", b.dataset.mode === mode);
    });
  }

  var current = get(LANG_KEY, "both");
  document.body.classList.add("lang-" + current);

  var wrap = document.querySelector(".wrap");
  if (wrap) {
    var bar = document.createElement("div");
    bar.className = "langbar";
    MODES.forEach(function (m) {
      var b = document.createElement("button");
      b.type = "button";
      b.dataset.mode = m.id;
      b.textContent = m.label;
      b.addEventListener("click", function () {
        current = m.id;
        set(LANG_KEY, current);
        applyLang(current);
      });
      bar.appendChild(b);
    });
    wrap.insertBefore(bar, wrap.firstChild);
    applyLang(current);
  }

  // ---------- copy-to-clipboard on every .cmd > pre ----------
  document.querySelectorAll(".cmd").forEach(function (block) {
    var pre = block.querySelector("pre");
    if (!pre || pre.classList.contains("out")) return;

    var btn = document.createElement("button");
    btn.className = "copy";
    btn.type = "button";
    btn.textContent = "copy";
    btn.addEventListener("click", function () {
      var text = pre.innerText;
      var done = function () {
        btn.textContent = "copied";
        btn.classList.add("done");
        setTimeout(function () {
          btn.textContent = "copy";
          btn.classList.remove("done");
        }, 1400);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, fallback);
      } else {
        fallback();
      }
      function fallback() {
        var ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); done(); } catch (e) { /* ignore */ }
        document.body.removeChild(ta);
      }
    });
    block.appendChild(btn);
  });

  // ---------- checklist progress, keyed by page + item id ----------
  var KEY = "antkingdom:" + location.pathname.split("/").pop();
  var state;
  try { state = JSON.parse(get(KEY, "{}")); } catch (e) { state = {}; }

  document.querySelectorAll(".checklist li").forEach(function (li, i) {
    var box = li.querySelector('input[type="checkbox"]');
    if (!box) return;
    var id = li.dataset.id || String(i);
    if (state[id]) { box.checked = true; li.classList.add("done"); }
    box.addEventListener("change", function () {
      li.classList.toggle("done", box.checked);
      state[id] = box.checked;
      set(KEY, JSON.stringify(state));
    });
  });
})();
