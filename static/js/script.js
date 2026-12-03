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
      preview.srcdoc = "<!doctype html><meta charset='utf-8'><body style='font-family:system-ui;color:#5a6572;display:grid;place-items:center;height:100%;margin:0;background:#f6f8fb'><p>Nothing to preview yet.</p></body>";
      return;
    }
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
