import json
from urllib.parse import urlencode
from django.db.models import Max
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.contrib import messages

from .models import Node, Unit, UnitVersion


def _flattened_steps(root, exclude_deleted=True):
    """Return list of step nodes in order (document → lesson → goal → step)."""
    steps = []
    for lesson in root.get_ordered_children(exclude_deleted=exclude_deleted):
        if lesson.type != Node.TYPE_LESSON:
            continue
        for goal in lesson.get_ordered_children(exclude_deleted=exclude_deleted):
            if goal.type != Node.TYPE_GOAL:
                continue
            for step in goal.get_ordered_children(exclude_deleted=exclude_deleted):
                if step.type != Node.TYPE_STEP:
                    continue
                steps.append(step)
    return steps


def _node_to_tree(node, for_editor=False):
    """Build nested dict for one node and its children. If for_editor, include is_new, is_deleted.
    Lesson/goal/step children get display_title = "Lesson N: title" so the UI shows numbering dynamically."""
    children = node.get_ordered_children(exclude_deleted=False if for_editor else True)
    child_list = []
    for i, c in enumerate(children):
        child_out = _node_to_tree(c, for_editor=for_editor)
        if c.type in (Node.TYPE_LESSON, Node.TYPE_GOAL, Node.TYPE_STEP):
            child_out["display_title"] = "{} {}: {}".format(
                c.get_type_display().capitalize(), i + 1, c.title
            )
        child_list.append(child_out)
    out = {
        "id": node.id,
        "title": node.title,
        "type": node.type,
        "content": node.content,
        "children": child_list,
    }
    if for_editor:
        out["is_new"] = node.is_new
        out["is_deleted"] = node.is_deleted
        out["order"] = node.order
    return out


def _mark_changed_and_reordered(draft_dict, published_node):
    """Compare draft tree (dict) with published tree (Node). Set changed=True when title/type/content
    differ; set reordered=True when sibling order (by title, type) differs. Recurse by index."""
    if published_node is None:
        return
    draft_children = draft_dict.get("children", [])
    pub_children = list(published_node.get_ordered_children(exclude_deleted=False))
    if draft_dict.get("title") != published_node.title or draft_dict.get("type") != published_node.type or draft_dict.get("content") != published_node.content:
        draft_dict["changed"] = True
    if len(draft_children) != len(pub_children):
        for d in draft_children:
            d["reordered"] = True
    else:
        draft_sigs = [(d.get("title"), d.get("type")) for d in draft_children]
        pub_sigs = [(p.title, p.type) for p in pub_children]
        if draft_sigs != pub_sigs:
            for d in draft_children:
                d["reordered"] = True
    for i, d_child in enumerate(draft_children):
        p_child = pub_children[i] if i < len(pub_children) else None
        _mark_changed_and_reordered(d_child, p_child)


def _duplicate_node(old_node, parent_map):
    """Duplicate one node and its descendants; parent_map maps old_id -> new_parent."""
    new_parent = parent_map.get(old_node.parent_id)
    new_node = Node.objects.create(
        title=old_node.title,
        type=old_node.type,
        content=old_node.content,
        parent=new_parent,
        order=old_node.order,
        is_new=False,
        is_deleted=False,
    )
    parent_map[old_node.id] = new_node
    for child in old_node.get_ordered_children(exclude_deleted=False):
        _duplicate_node(child, parent_map)
    return new_node


def home(request):
    """Main page with two tabs: Units (student) and Course Editor."""
    units = Unit.objects.all()
    return render(request, "nodes/home.html", {"units": units})


def document_list(request):
    """List all units for Course Editor."""
    units = Unit.objects.all()
    return render(request, "nodes/document_list.html", {"units": units})


def document_tree(request, unit_id):
    """Show tree for unit; optional ?version=<version_number> to view that version. Default: published version."""
    unit = get_object_or_404(Unit, pk=unit_id)
    version_number = request.GET.get("version")
    if version_number:
        try:
            version = unit.versions.get(version_number=int(version_number))
        except (UnitVersion.DoesNotExist, ValueError):
            version = unit.get_published_version() or unit.get_latest_version()
    else:
        if unit.has_draft():
            version = unit.get_latest_version()
        else:
            version = unit.get_published_version() or unit.get_latest_version()
        if version and request.GET.get("version") is None:
            return redirect(request.path + "?" + urlencode({"version": version.version_number}))
    if not version or not version.root_node_id:
        return render(request, "nodes/unit_empty.html", {"unit": unit})
    root = version.root_node
    tree = _node_to_tree(root, for_editor=True)
    all_versions = unit.versions.order_by("-version_number")
    latest = unit.get_latest_version()
    draft_version = latest if (latest and not latest.is_published) else None
    is_draft = (latest and version.pk == latest.pk and not version.is_published)
    published_version = unit.get_published_version()
    has_draft = unit.has_draft()
    if is_draft and published_version and published_version.root_node_id and published_version.root_node_id != root.id:
        _mark_changed_and_reordered(tree, published_version.root_node)
    return render(
        request,
        "nodes/document_tree.html",
        {
            "unit": unit,
            "version": version,
            "document": root,
            "tree": tree,
            "is_draft": is_draft,
            "all_versions": all_versions,
            "published_version": published_version,
            "draft_version": draft_version,
            "has_draft": has_draft,
        },
    )


@require_http_methods(["POST"])
def start_new_version(request, unit_id):
    """Create a new draft by duplicating a version tree. POST source_version_id (optional) to copy from that version; else latest. Only one draft allowed."""
    unit = get_object_or_404(Unit, pk=unit_id)
    if unit.has_draft():
        messages.warning(request, "Publish or delete the current draft first. Only one draft is allowed.")
        return redirect("document_tree", unit_id=unit_id)
    source_version_id = request.POST.get("source_version_id")
    source_version_number = request.POST.get("source_version_number")
    if source_version_id:
        source = get_object_or_404(UnitVersion, pk=source_version_id, unit=unit)
    elif source_version_number:
        try:
            source = unit.versions.get(version_number=int(source_version_number))
        except (UnitVersion.DoesNotExist, ValueError):
            source = unit.get_latest_version()
    else:
        source = unit.get_latest_version()
    if not source or not source.root_node_id:
        messages.error(request, "No version to copy.")
        return redirect("document_tree", unit_id=unit_id)
    root_old = source.root_node
    parent_map = {None: None}
    new_root = _duplicate_node(root_old, parent_map)
    agg = unit.versions.aggregate(max_v=Max("version_number"))
    next_num = (agg.get("max_v") or 0) + 1
    UnitVersion.objects.create(
        unit=unit,
        root_node=new_root,
        version_number=next_num,
        is_published=False,
    )
    messages.success(request, "New draft created.")
    return redirect("document_tree", unit_id=unit_id)


def _publish_cleanup(root):
    """Delete nodes with is_deleted=True (and all descendants); set is_new=False on rest."""
    to_delete = []
    to_clear = []

    def walk(node):
        if node.is_deleted:
            to_delete.append(node.id)
        else:
            to_clear.append(node.id)
        for c in node.get_ordered_children(exclude_deleted=False):
            walk(c)

    walk(root)
    Node.objects.filter(id__in=to_delete).delete()
    if to_clear:
        Node.objects.filter(id__in=to_clear).update(is_new=False)


@require_http_methods(["POST"])
def publish_version(request, unit_id):
    """Mark a version as published (POST version_id or version_number); remove deleted nodes, clear is_new."""
    unit = get_object_or_404(Unit, pk=unit_id)
    version_id = request.POST.get("version_id")
    version_number = request.POST.get("version_number")
    if version_id:
        version = get_object_or_404(UnitVersion, pk=version_id, unit=unit)
    elif version_number:
        try:
            version = unit.versions.get(version_number=int(version_number))
        except (UnitVersion.DoesNotExist, ValueError):
            return redirect("document_tree", unit_id=unit_id)
    else:
        version = unit.get_latest_version()
    if not version or not version.root_node_id:
        return redirect("document_tree", unit_id=unit_id)
    unit.versions.exclude(pk=version.pk).update(is_published=False)
    version.is_published = True
    version.published_at = timezone.now()
    version.save(update_fields=["is_published", "published_at"])
    _publish_cleanup(version.root_node)
    messages.success(request, "Version %s is now published." % version.version_number)
    url = reverse("document_tree", kwargs={"unit_id": unit_id})
    return redirect("%s?version=%s" % (url, version.version_number))


@require_http_methods(["POST"])
def delete_version(request, unit_id, version_id):
    """Delete a version and its tree (CASCADE)."""
    unit = get_object_or_404(Unit, pk=unit_id)
    version = get_object_or_404(UnitVersion, pk=version_id, unit=unit)
    version.delete()
    return redirect("document_tree", unit_id=unit_id)


def unit_learn(request, unit_id):
    """Start learning a unit: redirect to first step (published version)."""
    unit = get_object_or_404(Unit, pk=unit_id)
    version = unit.get_published_version()
    if not version or not version.root_node_id:
        return render(request, "nodes/unit_empty.html", {"unit": unit})
    root = version.root_node
    steps = _flattened_steps(root, exclude_deleted=True)
    if not steps:
        return render(request, "nodes/unit_empty.html", {"unit": unit})
    return redirect("unit_step", unit_id=unit_id, step_index=0)


def _step_context(root, step):
    """Return lesson, goal, and 1-based lesson_number, goal_number, step_number for a step."""
    goal = step.parent
    lesson = goal.parent if goal else None
    lesson_number = goal_number = step_number = 1
    if lesson:
        lessons = [
            n for n in root.get_ordered_children(exclude_deleted=True)
            if n.type == Node.TYPE_LESSON
        ]
        for i, l in enumerate(lessons):
            if l.pk == lesson.pk:
                lesson_number = i + 1
                break
    if goal and lesson:
        goals = [
            n for n in lesson.get_ordered_children(exclude_deleted=True)
            if n.type == Node.TYPE_GOAL
        ]
        for i, g in enumerate(goals):
            if g.pk == goal.pk:
                goal_number = i + 1
                break
        steps_in_goal = [
            n for n in goal.get_ordered_children(exclude_deleted=True)
            if n.type == Node.TYPE_STEP
        ]
        for i, s in enumerate(steps_in_goal):
            if s.pk == step.pk:
                step_number = i + 1
                break
    return {
        "lesson": lesson,
        "goal": goal,
        "lesson_number": lesson_number,
        "goal_number": goal_number,
        "step_number": step_number,
    }


def unit_step(request, unit_id, step_index):
    """Show one step for student (published version)."""
    unit = get_object_or_404(Unit, pk=unit_id)
    version = unit.get_published_version()
    if not version or not version.root_node_id:
        return redirect("unit_learn", unit_id=unit_id)
    root = version.root_node
    steps = _flattened_steps(root, exclude_deleted=True)
    if step_index < 0 or step_index >= len(steps):
        return redirect("unit_learn", unit_id=unit_id)
    step = steps[step_index]
    prev_index = step_index - 1 if step_index > 0 else None
    next_index = step_index + 1 if step_index < len(steps) - 1 else None
    step_ctx = _step_context(root, step)
    return render(
        request,
        "nodes/unit_step.html",
        {
            "unit": unit,
            "document": root,
            "step": step,
            "step_index": step_index,
            "total_steps": len(steps),
            "prev_index": prev_index,
            "next_index": next_index,
            **step_ctx,
        },
    )


def api_node_detail(request, node_id):
    """GET: return node as JSON. PATCH/PUT: update node from JSON body."""
    node = get_object_or_404(Node, pk=node_id)
    if request.method == "GET":
        data = {
            "id": node.id,
            "title": node.title,
            "type": node.type,
            "content": node.content,
            "order": node.order,
            "is_new": node.is_new,
            "is_deleted": node.is_deleted,
        }
        return JsonResponse(data)
    if request.method in ("PATCH", "PUT"):
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)
        if "title" in data:
            node.title = data["title"]
        if "type" in data and data["type"] in dict(Node.TYPE_CHOICES):
            node.type = data["type"]
        if "content" in data:
            node.content = data["content"]
        if "order" in data and isinstance(data["order"], (int, float)):
            node.order = int(data["order"])
        if "is_deleted" in data:
            node.is_deleted = bool(data["is_deleted"])
        try:
            node.save()
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)
        return JsonResponse({
            "id": node.id,
            "title": node.title,
            "type": node.type,
            "content": node.content,
            "order": node.order,
            "is_new": node.is_new,
            "is_deleted": node.is_deleted,
        })
    return JsonResponse({"error": "Method not allowed"}, status=405)


@require_http_methods(["POST"])
def api_node_add(request):
    """Create a new child node (for editor); sets is_new=True."""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    parent_id = data.get("parent_id")
    if parent_id is None:
        return JsonResponse({"error": "parent_id required"}, status=400)
    parent = get_object_or_404(Node, pk=parent_id)
    node_type = data.get("type") or parent.type
    title = data.get("title", "New " + (node_type or "node"))
    content = data.get("content", "")
    order = data.get("order")
    if order is None:
        agg = parent.get_ordered_children(exclude_deleted=False).aggregate(m=Max("order"))
        order = (agg.get("m") or 0) + 1
    if parent.type == Node.TYPE_DOCUMENT and node_type != Node.TYPE_LESSON:
        node_type = Node.TYPE_LESSON
    if parent.type == Node.TYPE_LESSON and node_type not in (Node.TYPE_LESSON, Node.TYPE_GOAL):
        node_type = Node.TYPE_GOAL
    if parent.type == Node.TYPE_GOAL and node_type not in (Node.TYPE_GOAL, Node.TYPE_STEP):
        node_type = Node.TYPE_STEP
    if parent.type == Node.TYPE_STEP:
        return JsonResponse({"error": "Cannot add child to step"}, status=400)
    node = Node.objects.create(
        parent=parent,
        type=node_type,
        title=title,
        content=content,
        order=int(order),
        is_new=True,
        is_deleted=False,
    )
    return JsonResponse({
        "id": node.id,
        "title": node.title,
        "type": node.type,
        "content": node.content,
        "order": node.order,
        "is_new": node.is_new,
        "is_deleted": node.is_deleted,
    }, status=201)


@require_http_methods(["POST"])
def api_node_soft_delete(request, node_id):
    """Mark node as deleted (draft); reversed on publish by removing from tree."""
    node = get_object_or_404(Node, pk=node_id)
    node.is_deleted = True
    node.save(update_fields=["is_deleted"])
    return JsonResponse({"id": node.id, "is_deleted": True})


def _version_node_ids(root):
    """Return set of all node IDs in the tree under root (including root)."""
    ids = {root.id}
    for c in root.get_ordered_children(exclude_deleted=False):
        ids |= _version_node_ids(c)
    return ids


@require_http_methods(["POST"])
def api_node_reorder(request, unit_id):
    """Reorder siblings: body = [ { id, order }, ... ]. Only nodes in the draft (latest) version."""
    unit = get_object_or_404(Unit, pk=unit_id)
    version = unit.get_latest_version()
    if not version or not version.root_node_id:
        return JsonResponse({"error": "No version"}, status=400)
    allowed_ids = _version_node_ids(version.root_node)
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    if isinstance(data, list):
        for item in data:
            nid = item.get("id")
            order = item.get("order")
            if nid is not None and order is not None and int(nid) in allowed_ids:
                Node.objects.filter(pk=int(nid)).update(order=int(order))
    elif isinstance(data, dict):
        for nid, order in data.items():
            try:
                pid = int(nid)
                if pid in allowed_ids:
                    Node.objects.filter(pk=pid).update(order=int(order))
            except (ValueError, TypeError):
                pass
    return JsonResponse({"ok": True})
