from django.contrib import admin
from .models import Node, Unit, UnitVersion


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(UnitVersion)
class UnitVersionAdmin(admin.ModelAdmin):
    list_display = ("unit", "version_number", "is_published", "root_node", "created_at")
    list_filter = ("is_published",)
    raw_id_fields = ("root_node",)


@admin.register(Node)
class NodeAdmin(admin.ModelAdmin):
    list_display = ("title", "type", "parent", "order", "is_new", "is_deleted")
    list_filter = ("type", "is_new", "is_deleted")
    search_fields = ("title", "content")
