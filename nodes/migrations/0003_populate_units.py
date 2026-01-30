# Data migration: create Unit and UnitVersion for each existing document node

from django.db import migrations


def create_units_from_documents(apps, schema_editor):
    Node = apps.get_model("nodes", "Node")
    Unit = apps.get_model("nodes", "Unit")
    UnitVersion = apps.get_model("nodes", "UnitVersion")
    for node in Node.objects.filter(type="document"):
        if UnitVersion.objects.filter(root_node=node).exists():
            continue
        unit = Unit.objects.create(name=node.title)
        UnitVersion.objects.create(
            unit=unit,
            root_node=node,
            version_number=1,
            is_published=True,
        )


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("nodes", "0002_add_unit_versioning"),
    ]

    operations = [
        migrations.RunPython(create_units_from_documents, reverse_noop),
    ]
