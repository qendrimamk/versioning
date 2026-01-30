(function () {
  "use strict";

  var tabUnits = document.getElementById("tab-units");
  var tabEditor = document.getElementById("tab-editor");
  var panelUnits = document.getElementById("panel-units");
  var panelEditor = document.getElementById("panel-editor");

  function showPanel(panel) {
    if (!panelUnits || !panelEditor) return;
    panelUnits.classList.remove("tab-panel--active");
    panelEditor.classList.remove("tab-panel--active");
    if (tabUnits) tabUnits.classList.remove("tab--active");
    if (tabEditor) tabEditor.classList.remove("tab--active");
    if (panel) {
      panel.classList.add("tab-panel--active");
      if (panel === panelUnits && tabUnits) {
        tabUnits.classList.add("tab--active");
        tabUnits.setAttribute("aria-selected", "true");
        if (tabEditor) tabEditor.setAttribute("aria-selected", "false");
      } else if (panel === panelEditor && tabEditor) {
        tabEditor.classList.add("tab--active");
        tabEditor.setAttribute("aria-selected", "true");
        if (tabUnits) tabUnits.setAttribute("aria-selected", "false");
      }
    }
  }

  function syncFromHash() {
    if (window.location.hash === "#editor") {
      showPanel(panelEditor);
    } else {
      showPanel(panelUnits);
    }
  }

  if (tabUnits) {
    tabUnits.addEventListener("click", function (e) {
      e.preventDefault();
      window.location.hash = "units";
      showPanel(panelUnits);
    });
  }
  if (tabEditor) {
    tabEditor.addEventListener("click", function (e) {
      e.preventDefault();
      window.location.hash = "editor";
      showPanel(panelEditor);
    });
  }

  window.addEventListener("hashchange", syncFromHash);
  syncFromHash();
})();
