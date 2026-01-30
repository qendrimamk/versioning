from django.db import models
from django.core.exceptions import ValidationError


class Unit(models.Model):
    """Logical unit (course) that has multiple versions."""

    name = models.CharField(max_length=255)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name

    def get_latest_version(self):
        return self.versions.order_by("-version_number").first()

    def get_published_version(self):
        return self.versions.filter(is_published=True).order_by("-version_number").first()

    def has_draft(self):
        """True only when the latest version (by version_number) is unpublished."""
        latest = self.get_latest_version()
        return latest is not None and not latest.is_published


class UnitVersion(models.Model):
    """One version of a unit's content tree (full snapshot)."""

    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="versions")
    root_node = models.OneToOneField(
        "Node",
        on_delete=models.CASCADE,
        related_name="version_as_root",
        null=True,
        blank=True,
    )
    version_number = models.PositiveIntegerField()
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True, help_text="When this version was last published")

    class Meta:
        ordering = ["-version_number"]
        unique_together = [["unit", "version_number"]]

    def __str__(self):
        return f"{self.unit.name} v{self.version_number} ({'published' if self.is_published else 'draft'})"


class Node(models.Model):
    """Hierarchical node: document → lesson → goal → step."""

    TYPE_DOCUMENT = "document"
    TYPE_LESSON = "lesson"
    TYPE_GOAL = "goal"
    TYPE_STEP = "step"

    TYPE_CHOICES = [
        (TYPE_DOCUMENT, "document"),
        (TYPE_LESSON, "lesson"),
        (TYPE_GOAL, "goal"),
        (TYPE_STEP, "step"),
    ]

    title = models.CharField(max_length=255)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    content = models.TextField(blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )
    order = models.PositiveIntegerField(default=0, help_text="Sibling order for display/drag-and-drop")
    is_new = models.BooleanField(default=False, help_text="Added in current draft, not yet published")
    is_deleted = models.BooleanField(default=False, help_text="Marked deleted in draft; removed on publish")

    class Meta:
        ordering = ["order", "id"]

    def clean(self):
        super().clean()
        if self.type == self.TYPE_DOCUMENT and self.parent_id is not None:
            raise ValidationError({"parent": "Document nodes must have no parent."})
        if self.type == self.TYPE_LESSON:
            if not self.parent_id:
                raise ValidationError({"parent": "Lesson must have a document as parent."})
            if self.parent and self.parent.type != self.TYPE_DOCUMENT:
                raise ValidationError({"parent": "Lesson parent must be a document."})
        if self.type == self.TYPE_GOAL:
            if not self.parent_id:
                raise ValidationError({"parent": "Goal must have a lesson as parent."})
            if self.parent and self.parent.type != self.TYPE_LESSON:
                raise ValidationError({"parent": "Goal parent must be a lesson."})
        if self.type == self.TYPE_STEP:
            if not self.parent_id:
                raise ValidationError({"parent": "Step must have a goal as parent."})
            if self.parent and self.parent.type != self.TYPE_GOAL:
                raise ValidationError({"parent": "Step parent must be a goal."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_type_display()}: {self.title}"

    def get_ordered_children(self, exclude_deleted=False):
        qs = self.children.all().order_by("order", "id")
        if exclude_deleted:
            qs = qs.filter(is_deleted=False)
        return qs
