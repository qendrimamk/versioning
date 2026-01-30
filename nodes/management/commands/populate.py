from django.core.management.base import BaseCommand
from nodes.models import Node, Unit, UnitVersion


class Command(BaseCommand):
    help = "Populate Node model with sample document → lesson → goal → step hierarchy."

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing nodes before populating.",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            Unit.objects.all().delete()  # cascades to UnitVersion
            Node.objects.all().delete()
            self.stdout.write(self.style.WARNING("Cleared all nodes and units."))

        doc = Node.objects.create(
            title="Introduction to Python",
            type=Node.TYPE_DOCUMENT,
            content="This document covers Python basics and control flow.",
        )
        u1 = Unit.objects.create(name=doc.title)
        UnitVersion.objects.create(unit=u1, root_node=doc, version_number=1, is_published=True)
        lesson1 = Node.objects.create(
            title="Variables and Types",
            type=Node.TYPE_LESSON,
            content="Learn about variables, strings, numbers, and type().",
            parent=doc,
        )
        goal1 = Node.objects.create(
            title="Using Variables",
            type=Node.TYPE_GOAL,
            content="Create and assign variables.",
            parent=lesson1,
        )
        for title, content in [
            ("Assign a variable", "Step instructions for assigning a variable."),
            ("Print the value", "Step instructions for printing a variable."),
            ("Change the value", "Step instructions for changing a variable."),
        ]:
            Node.objects.create(
                title=title,
                type=Node.TYPE_STEP,
                content=content,
                parent=goal1,
            )
        goal2 = Node.objects.create(
            title="Understand types",
            type=Node.TYPE_GOAL,
            content="Use type() and convert between types.",
            parent=lesson1,
        )
        for title, content in [
            ("Check the type", "Step instructions for using type()."),
            ("Convert between types", "Step instructions for converting types."),
        ]:
            Node.objects.create(
                title=title,
                type=Node.TYPE_STEP,
                content=content,
                parent=goal2,
            )

        lesson2 = Node.objects.create(
            title="Control Flow",
            type=Node.TYPE_LESSON,
            content="if/else, loops, and conditionals.",
            parent=doc,
        )
        goal3 = Node.objects.create(
            title="Write conditionals",
            type=Node.TYPE_GOAL,
            content="Write if/elif/else blocks.",
            parent=lesson2,
        )
        for title, content in [
            ("If and else", "Step instructions for if/else."),
            ("Elif chains", "Step instructions for elif."),
            ("Nested conditionals", "Step instructions for nesting."),
        ]:
            Node.objects.create(
                title=title,
                type=Node.TYPE_STEP,
                content=content,
                parent=goal3,
            )

        doc2 = Node.objects.create(
            title="Web Development Basics",
            type=Node.TYPE_DOCUMENT,
            content="HTML, CSS, and a touch of JavaScript.",
        )
        u2 = Unit.objects.create(name=doc2.title)
        UnitVersion.objects.create(unit=u2, root_node=doc2, version_number=1, is_published=True)
        Node.objects.create(
            title="HTML Structure",
            type=Node.TYPE_LESSON,
            content="Tags, attributes, and document structure.",
            parent=doc2,
        )

        self.stdout.write(self.style.SUCCESS("Populated nodes successfully."))
