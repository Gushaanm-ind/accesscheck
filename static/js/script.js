/* AccessCheck front-end behaviour: tabs, sandboxed previews, sample loading. */
(function () {
  "use strict";

  var MAX_BYTES = 512 * 1024;

  // ---------------------------------------------------------------- tabs
  var tabs = Array.prototype.slice.call(document.querySelectorAll(".tab"));
  var panels = Array.prototype.slice.call(document.querySelectorAll(".tab-panel"));

  function showTab(name) {
    tabs.forEach(function (tab) {
      var selected = tab.dataset.tab === name;
      tab.classList.toggle("is-active", selected);
      tab.setAttribute("aria-selected", selected ? "true" : "false");
    });
    panels.forEach(function (panel) {
      panel.classList.toggle("is-hidden", panel.dataset.panel !== name);
    });
  }

  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      showTab(tab.dataset.tab);
    });
    tab.addEventListener("keydown", function (event) {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
      var index = tabs.indexOf(tab);
      var next = event.key === "ArrowRight" ? (index + 1) % tabs.length : (index - 1 + tabs.length) % tabs.length;
      tabs[next].focus();
      showTab(tabs[next].dataset.tab);
      event.preventDefault();
    });
  });

  // ------------------------------------------------------------- preview
  var editor = document.getElementById("html-input");
  var preview = document.getElementById("preview");

  function renderPreview() {
    if (!preview) return;
    var html = editor ? editor.value : "";
    if (!html.trim()) {
      preview.classList.add("is-empty");
      preview.srcdoc = "<!doctype html><meta charset='utf-8'><body style=\"font-family:system-ui;color:#7d8ca6;display:grid;place-items:center;height:100%;margin:0;background:#0c1526\"><p style='margin:0'>Paste HTML or load the sample to see a preview.</p></body>";
      return;
    }
    preview.classList.remove("is-empty");
    preview.srcdoc = html;
  }

  if (editor) {
    var timer = null;
    editor.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(renderPreview, 400);
    });
    renderPreview();
  }

  var refresh = document.getElementById("refresh-preview");
  if (refresh) refresh.addEventListener("click", renderPreview);

  // -------------------------------------------------------- sample loader
  var loadSample = document.getElementById("load-sample");
  if (loadSample && editor) {
    loadSample.addEventListener("click", function () {
      loadSample.disabled = true;
      loadSample.textContent = "Loading sample...";
      fetch("/sample/before", { headers: { Accept: "text/html" } })
        .then(function (response) {
          if (!response.ok) throw new Error("Sample not available");
          return response.text();
        })
        .then(function (html) {
          editor.value = html;
          showTab("paste");
          renderPreview();
          editor.focus();
          loadSample.textContent = "Sample loaded";
        })
        .catch(function () {
          loadSample.textContent = "Could not load the sample";
        })
        .finally(function () {
          setTimeout(function () {
            loadSample.disabled = false;
            if (loadSample.textContent === "Sample loaded") loadSample.textContent = "Load sample page";
          }, 1800);
        });
    });
  }

  // ------------------------------------------------------- file validation
  var fileInput = document.getElementById("file-input");
  if (fileInput) {
    fileInput.addEventListener("change", function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) return;
      var name = file.name.toLowerCase();
      var problem = "";
      if (!(name.endsWith(".html") || name.endsWith(".htm"))) {
        problem = "Only .html or .htm files can be scanned.";
      } else if (file.size > MAX_BYTES) {
        problem = "That file is " + Math.round(file.size / 1024) + " KB. The limit is 512 KB.";
      }
      if (problem) {
        fileInput.setCustomValidity(problem);
        alert(problem);
      } else {
        fileInput.setCustomValidity("");
      }
    });
  }

  // --------------------------------------------------------- scan progress
  var scanForm = document.getElementById("scan-form");
  var overlay = document.getElementById("scan-overlay");
  if (scanForm && overlay) {
    var stage = document.getElementById("scan-stage");
    var elapsed = document.getElementById("scan-elapsed");
    var stages = [
      "Fetching the page...",
      "Rendering it in headless Chromium...",
      "Measuring contrast and running WCAG checks...",
      "Scoring and prioritising the findings..."
    ];
    scanForm.addEventListener("submit", function () {
      if (typeof scanForm.checkValidity === "function" && !scanForm.checkValidity()) return;
      overlay.hidden = false;
      var started = Date.now();
      var index = 0;
      stage.textContent = stages[0];
      var rotate = setInterval(function () {
        index = Math.min(index + 1, stages.length - 1);
        stage.textContent = stages[index];
      }, 1400);
      var tick = setInterval(function () {
        elapsed.textContent = ((Date.now() - started) / 1000).toFixed(1) + " s";
      }, 100);
      window.addEventListener("pagehide", function () {
        clearInterval(rotate);
        clearInterval(tick);
      });
    });
  }

  // --------------------------------------------------- findings filter (report)
  var filterChips = Array.prototype.slice.call(document.querySelectorAll(".filter-chip[data-filter]"));
  var issueRows = Array.prototype.slice.call(document.querySelectorAll("details.issue"));
  var sections = Array.prototype.slice.call(document.querySelectorAll("[data-issue-section]"));

  function applyFilter(severity) {
    var visible = 0;
    issueRows.forEach(function (row) {
      var match = severity === "all" || row.dataset.severity === severity;
      row.classList.toggle("is-hidden", !match);
      if (match) visible += 1;
    });
    sections.forEach(function (section) {
      var shown = section.querySelectorAll("details.issue:not(.is-hidden)").length;
      section.classList.toggle("is-hidden", shown === 0);
    });
    filterChips.forEach(function (chip) {
      var active = chip.dataset.filter === severity;
      chip.classList.toggle("is-active", active);
      chip.setAttribute("aria-pressed", active ? "true" : "false");
    });
    var counter = document.getElementById("visible-count");
    if (counter) counter.textContent = visible;
    var empty = document.getElementById("filter-empty");
    if (empty) empty.hidden = visible !== 0;
  }

  filterChips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      applyFilter(chip.dataset.filter);
    });
  });

  var toggle = document.querySelector(".filter-toggle");
  if (toggle && issueRows.length) {
    toggle.addEventListener("click", function () {
      var expand = toggle.getAttribute("aria-pressed") !== "true";
      var targets = issueRows.filter(function (row) { return !row.classList.contains("is-hidden"); });
      targets.forEach(function (row) { row.open = expand; });
      toggle.setAttribute("aria-pressed", expand ? "true" : "false");
      toggle.textContent = expand ? "Collapse all" : "Expand all";
    });
  }

  // ------------------------------------------------------------ copy fixed HTML
  var copyButtons = Array.prototype.slice.call(document.querySelectorAll("[data-copy-fixed]"));
  copyButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      var label = button.textContent.trim();
      button.disabled = true;
      button.textContent = "Copying...";
      fetch(button.dataset.source, { headers: { Accept: "text/html" } })
        .then(function (response) {
          if (!response.ok) throw new Error("Download failed");
          return response.text();
        })
        .then(function (text) {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            return navigator.clipboard.writeText(text);
          }
          var helper = document.createElement("textarea");
          helper.value = text;
          helper.setAttribute("readonly", "readonly");
          helper.className = "copy-helper";
          document.body.appendChild(helper);
          helper.select();
          document.execCommand("copy");
          document.body.removeChild(helper);
          return null;
        })
        .then(function () {
          button.textContent = "Copied to clipboard";
          setTimeout(function () { button.textContent = label; button.disabled = false; }, 2000);
        })
        .catch(function () {
          button.textContent = "Could not copy - use Download";
          setTimeout(function () { button.textContent = label; button.disabled = false; }, 2600);
        });
    });
  });

  // ------------------------------------------- preview of a finished report
  var source = document.getElementById("page-source");
  var resultPreview = document.getElementById("result-preview");
  if (source && resultPreview) {
    try {
      resultPreview.srcdoc = JSON.parse(source.textContent);
    } catch (error) {
      resultPreview.srcdoc = "";
    }
  }
})();
