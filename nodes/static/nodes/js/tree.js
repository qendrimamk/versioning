(function () {
  "use strict";

  var treeDataEl = document.getElementById("tree-data");
  var tree = treeDataEl ? JSON.parse(treeDataEl.textContent) : null;
  var container = document.getElementById("tree-container");
  var detailPlaceholder = document.getElementById("detail-placeholder");
  var detailForm = document.getElementById("detail-form");
  var nodeForm = document.getElementById("node-form");
  var formError = document.getElementById("form-error");
  var saveStatus = document.getElementById("save-status");
  var btnDeleteNode = document.getElementById("btn-delete-node");
  var apiNodeUrl = window.NODES && window.NODES.apiNodeUrl;
  var apiNodeAddUrl = window.NODES && window.NODES.apiNodeAddUrl;
  var apiNodeSoftDeleteUrl = window.NODES && window.NODES.apiNodeSoftDeleteUrl;
  var apiReorderUrl = window.NODES && window.NODES.apiReorderUrl;
  var unitId = window.NODES && window.NODES.unitId;
  var csrfToken = window.NODES && window.NODES.csrfToken;
  var isDraft = window.NODES && window.NODES.isDraft;
  var reorderedIds = (window.NODES && window.NODES.reorderedIds) || [];
  var saveTimeout = null;
  var SAVE_DELAY_MS = 1000;
  var SAVED_MESSAGE_DURATION_MS = 3000;

  function getCookie(name) {
    var match = document.cookie.match(new RegExp("(?:^|; )" + name.replace(/([.$?*|{}()[\]\\/+^])/g, "\\$1") + "=([^;]*)"));
    return match ? decodeURIComponent(match[1]) : "";
  }

  function getNextChildType(parentType) {
    if (parentType === "document") return "lesson";
    if (parentType === "lesson") return "goal";
    if (parentType === "goal") return "step";
    return "step";
  }

  function canAddChild(nodeType) {
    return nodeType === "document" || nodeType === "lesson" || nodeType === "goal";
  }

  function renderNode(node, depth) {
    depth = depth || 0;
    var hasChildren = node.children && node.children.length > 0;
    var typeClass = (node.type || "").toLowerCase();
    var li = document.createElement("li");
    li.className = "tree-item";
    if (node.is_new) li.classList.add("tree-item--new");
    if (node.is_deleted) li.classList.add("tree-item--deleted");
    if (node.changed) li.classList.add("tree-item--changed");
    if (node.reordered || reorderedIds.indexOf(node.id) >= 0) li.classList.add("tree-item--reordered");
    li.dataset.nodeId = String(node.id);
    li.dataset.nodeType = node.type || "";
    li.draggable = isDraft;
    if (isDraft) li.dataset.order = String(node.order != null ? node.order : 0);

    if (hasChildren) {
      var childList = document.createElement("ul");
      childList.className = "tree-node-children tree-sortable";
      childList.dataset.parentId = String(node.id);
      node.children.forEach(function (child) {
        childList.appendChild(renderNode(child, depth + 1));
      });

      var row = document.createElement("div");
      row.className = "tree-item-row";
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "tree-item-toggle";
      btn.setAttribute("aria-expanded", "true");
      btn.innerHTML =
        '<span class="toggle-icon">▼</span>' +
        '<span class="node-type-badge ' + typeClass + '">' + (node.type || "") + "</span>" +
        (node.display_title || node.title || "");
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        if (e.target.classList.contains("toggle-icon")) {
          var expanded = btn.getAttribute("aria-expanded") === "true";
          btn.setAttribute("aria-expanded", !expanded);
          childList.style.display = expanded ? "none" : "";
        } else {
          selectNode(node.id);
        }
      });
      row.appendChild(btn);
      if (isDraft && canAddChild(node.type)) {
        var addBtn = document.createElement("button");
        addBtn.type = "button";
        addBtn.className = "tree-item-add btn-icon";
        addBtn.title = "Add child";
        addBtn.textContent = "+";
        addBtn.addEventListener("click", function (e) {
          e.stopPropagation();
          addChild(node.id, getNextChildType(node.type));
        });
        row.appendChild(addBtn);
      }
      li.appendChild(row);
      li.appendChild(childList);
    } else {
      var leafRow = document.createElement("div");
      leafRow.className = "tree-item-row";
      var leaf = document.createElement("button");
      leaf.type = "button";
      leaf.className = "tree-item-leaf";
      leaf.innerHTML =
        '<span class="node-type-badge ' + typeClass + '">' + (node.type || "") + "</span>" +
        (node.display_title || node.title || "");
      leaf.addEventListener("click", function () {
        selectNode(node.id);
      });
      leafRow.appendChild(leaf);
      if (isDraft && canAddChild(node.type)) {
        var addBtn = document.createElement("button");
        addBtn.type = "button";
        addBtn.className = "tree-item-add btn-icon";
        addBtn.title = "Add child";
        addBtn.textContent = "+";
        addBtn.addEventListener("click", function (e) {
          e.stopPropagation();
          addChild(node.id, getNextChildType(node.type));
        });
        leafRow.appendChild(addBtn);
      }
      li.appendChild(leafRow);
    }

    return li;
  }

  function addChild(parentId, type) {
    var token = csrfToken || getCookie("csrftoken");
    fetch(apiNodeAddUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": token },
      body: JSON.stringify({ parent_id: parentId, type: type }),
    })
      .then(function (r) {
        if (!r.ok) return r.json().then(function (d) { throw new Error(d.error || "Add failed"); });
        return r.json();
      })
      .then(function () {
        window.location.reload();
      })
      .catch(function (err) {
        if (formError) {
          formError.textContent = err.message || "Failed to add node.";
          formError.classList.remove("hidden");
        }
      });
  }

  function setSaveStatus(text, state) {
    if (!saveStatus) return;
    saveStatus.textContent = text;
    saveStatus.className = "save-status";
    if (state) saveStatus.classList.add("save-status--" + state);
    saveStatus.classList.remove("hidden");
  }

  function clearSaveStatus() {
    if (saveStatus) {
      saveStatus.textContent = "";
      saveStatus.className = "save-status";
      saveStatus.classList.add("hidden");
    }
  }

  function selectNode(id) {
    if (saveTimeout) {
      clearTimeout(saveTimeout);
      saveTimeout = null;
    }
    clearSaveStatus();

    var items = container ? container.querySelectorAll(".tree-item") : [];
    items.forEach(function (el) {
      el.classList.remove("active");
    });
    var item = container ? container.querySelector('[data-node-id="' + id + '"]') : null;
    if (item) item.classList.add("active");

    detailPlaceholder.classList.add("hidden");
    detailForm.classList.remove("hidden");
    formError.classList.add("hidden");

    if (btnDeleteNode) {
      btnDeleteNode.classList.add("hidden");
      btnDeleteNode.onclick = null;
    }

    fetch(apiNodeUrl + id + "/")
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        document.getElementById("node-id").value = data.id;
        document.getElementById("node-title").value = data.title || "";
        document.getElementById("node-type").value = data.type || "document";
        document.getElementById("node-content").value = data.content || "";
        if (btnDeleteNode && isDraft && data.type !== "document" && !data.is_deleted) {
          btnDeleteNode.classList.remove("hidden");
          btnDeleteNode.onclick = function () {
            if (!confirm("Mark this node as deleted (draft)? It will be removed when you publish.")) return;
            var token = csrfToken || getCookie("csrftoken");
            fetch(apiNodeSoftDeleteUrl.replace(/\/0\//, "/" + data.id + "/"), {
              method: "POST",
              headers: { "X-CSRFToken": token },
            })
              .then(function (r) {
                if (!r.ok) throw new Error("Delete failed");
                window.location.reload();
              })
              .catch(function () {
                formError.textContent = "Failed to delete.";
                formError.classList.remove("hidden");
              });
          };
        }
      })
      .catch(function () {
        formError.textContent = "Failed to load node.";
        formError.classList.remove("hidden");
      });
  }

  function performSave() {
    var id = document.getElementById("node-id").value;
    if (!id) return;
    var payload = {
      title: document.getElementById("node-title").value,
      type: document.getElementById("node-type").value,
      content: document.getElementById("node-content").value,
    };
    var token = csrfToken || getCookie("csrftoken");
    formError.classList.add("hidden");
    setSaveStatus("Saving…", "saving");

    fetch(apiNodeUrl + id + "/", {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": token,
      },
      body: JSON.stringify(payload),
    })
      .then(function (r) {
        if (!r.ok) return r.json().then(function (d) {
          throw new Error(d.error || "Save failed");
        });
        return r.json();
      })
      .then(function () {
        setSaveStatus("Saved", "saved");
        setTimeout(clearSaveStatus, SAVED_MESSAGE_DURATION_MS);
      })
      .catch(function (err) {
        setSaveStatus(err.message || "Failed to save", "error");
        formError.textContent = err.message || "Failed to save.";
        formError.classList.remove("hidden");
      });
  }

  function scheduleSave() {
    if (saveTimeout) clearTimeout(saveTimeout);
    setSaveStatus("Unsaved changes", "unsaved");
    saveTimeout = setTimeout(function () {
      saveTimeout = null;
      performSave();
    }, SAVE_DELAY_MS);
  }

  function setupDragDrop() {
    if (!container || !isDraft || !apiReorderUrl || !unitId) return;
    var token = csrfToken || getCookie("csrftoken");
    container.addEventListener("dragstart", function (e) {
      var li = e.target.closest(".tree-item");
      if (!li) return;
      e.dataTransfer.setData("text/plain", li.dataset.nodeId);
      e.dataTransfer.effectAllowed = "move";
      li.classList.add("tree-drag");
    });
    container.addEventListener("dragend", function (e) {
      var li = e.target.closest(".tree-item");
      if (li) li.classList.remove("tree-drag");
    });
    container.addEventListener("dragover", function (e) {
      e.preventDefault();
      var li = e.target.closest(".tree-item");
      if (!li) return;
      var list = li.parentNode;
      if (!list || !list.classList.contains("tree-node-children")) return;
      e.dataTransfer.dropEffect = "move";
      var rect = li.getBoundingClientRect();
      var mid = rect.top + rect.height / 2;
      li.classList.toggle("tree-drop-before", e.clientY < mid);
      li.classList.toggle("tree-drop-after", e.clientY >= mid);
    });
    container.addEventListener("dragleave", function (e) {
      var li = e.target.closest(".tree-item");
      if (li) {
        li.classList.remove("tree-drop-before", "tree-drop-after");
      }
    });
    container.addEventListener("drop", function (e) {
      e.preventDefault();
      var targetLi = e.target.closest(".tree-item");
      if (!targetLi) return;
      targetLi.classList.remove("tree-drop-before", "tree-drop-after");
      var list = targetLi.parentNode;
      if (!list || !list.classList.contains("tree-node-children")) return;
      var draggedId = e.dataTransfer.getData("text/plain");
      if (!draggedId) return;
      var parentId = list.dataset.parentId;
      if (!parentId) return;
      var siblings = [].slice.call(list.querySelectorAll(".tree-item"));
      var draggedEl = siblings.find(function (el) { return el.dataset.nodeId === draggedId; });
      if (!draggedEl) return;
      var fromIndex = siblings.indexOf(draggedEl);
      var dropIndex = siblings.indexOf(targetLi);
      if (dropIndex === -1) return;
      var rect = targetLi.getBoundingClientRect();
      if (e.clientY >= rect.top + rect.height / 2) dropIndex += 1;
      if (fromIndex === dropIndex || fromIndex === dropIndex - 1) return;
      siblings.splice(fromIndex, 1);
      var toIndex = dropIndex > fromIndex ? dropIndex - 1 : dropIndex;
      siblings.splice(toIndex, 0, draggedEl);
      var orderPayload = siblings.map(function (el, i) {
        return { id: parseInt(el.dataset.nodeId, 10), order: i };
      });
      try {
        var existing = [];
        var raw = sessionStorage.getItem("nodesReordered");
        if (raw) existing = JSON.parse(raw);
        orderPayload.forEach(function (x) {
          if (existing.indexOf(x.id) < 0) existing.push(x.id);
        });
        sessionStorage.setItem("nodesReordered", JSON.stringify(existing));
      } catch (e) {}
      fetch(apiReorderUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": token },
        body: JSON.stringify(orderPayload),
      })
        .then(function (r) {
          if (!r.ok) throw new Error("Reorder failed");
          window.location.reload();
        })
        .catch(function () {
          if (formError) {
            formError.textContent = "Reorder failed.";
            formError.classList.remove("hidden");
          }
        });
    });
  }

  if (tree && container) {
    var root = document.createElement("ul");
    root.className = "tree-node";
    root.appendChild(renderNode(tree));
    container.appendChild(root);
    setupDragDrop();
  }

  if (nodeForm && isDraft) {
    ["input", "change"].forEach(function (ev) {
      nodeForm.addEventListener(ev, function () {
        if (!document.getElementById("node-id").value) return;
        scheduleSave();
      });
    });
  }
})();
