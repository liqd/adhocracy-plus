from pathlib import Path

from django.contrib.staticfiles import finders
from django.core.files import File
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from wagtail.images import get_image_model
from wagtail.models import Page

from apps.learning_nuggets.localization import default_content_locale
from apps.learning_nuggets.models import LearningCategory
from apps.learning_nuggets.models import LearningCenterPage
from apps.learning_nuggets.models import LearningNuggetPage
from apps.learning_nuggets.models import PermissionLevel

DEMO_SLUG_PREFIX = "demo-"
ICON_DIR = "learning_nuggets/icons"

PERMISSION_LEVELS = [
    {"name": "Teilnehmer:in", "order": 10},
    {"name": "Initiator:in", "order": 20},
    {"name": "Moderator:in", "order": 30},
]

CATEGORIES = [
    {
        "slug": "demo-erste-schritte",
        "name": "Erste Schritte",
        "description": "Grundlagen für neue Nutzer:innen.",
        "permission_level": "Teilnehmer:in",
        "order": 10,
    },
    {
        "slug": "demo-profil",
        "name": "Profil & Konto",
        "description": "Profil, Passwort und Anmeldung.",
        "permission_level": "Teilnehmer:in",
        "order": 20,
    },
    {
        "slug": "demo-beteiligung",
        "name": "Beteiligung",
        "description": "Ideen, Kommentare und Abstimmungen.",
        "permission_level": "Teilnehmer:in",
        "order": 30,
    },
    {
        "slug": "demo-projekte",
        "name": "Projekte anlegen",
        "description": "Projekte erstellen und verwalten.",
        "permission_level": "Initiator:in",
        "order": 40,
    },
    {
        "slug": "demo-moderation",
        "name": "Moderation",
        "description": "Inhalte prüfen und moderieren.",
        "permission_level": "Moderator:in",
        "order": 50,
    },
]

NUGGETS = [
    {
        "slug": "demo-profil-einrichten",
        "title": "Profil einrichten",
        "category": "demo-erste-schritte",
        "order": 10,
        "read_length": 4,
        "icon": "user-gear.png",
        "blocks": [
            {
                "title": "Profil anlegen",
                "description": (
                    "<p>Öffne dein Profil über das Menü oben rechts und "
                    "ergänze Name, Bild und Benachrichtigungen.</p>"
                ),
            },
            {
                "title": "Profil bearbeiten",
                "description": (
                    "<p>Du kannst dein Profil jederzeit bearbeiten. "
                    "Änderungen werden sofort übernommen.</p>"
                ),
            },
        ],
    },
    {
        "slug": "demo-konto-verwalten",
        "title": "Konto verwalten",
        "category": "demo-profil",
        "order": 20,
        "read_length": 3,
        "icon": "gear.png",
        "blocks": [
            {
                "title": "Passwort zurücksetzen",
                "description": (
                    "<p>Wenn du dein Passwort vergessen hast, fordere über "
                    "die Anmeldeseite eine E-Mail zum Zurücksetzen an.</p>"
                ),
            },
            {
                "title": "E-Mail-Adresse ändern",
                "description": (
                    "<p>Die E-Mail-Adresse lässt sich in den "
                    "Kontoeinstellungen ändern.</p>"
                ),
            },
        ],
    },
    {
        "slug": "demo-registrierung",
        "title": "Registrierung und Anmeldung",
        "category": "demo-erste-schritte",
        "order": 30,
        "read_length": 2,
        "icon": "right-to-bracket.png",
        "blocks": [
            {
                "title": "Willkommen bei adhocracy+",
                "description": (
                    "<p>Registriere dich mit deiner E-Mail-Adresse und "
                    "bestätige anschließend den Link in der E-Mail.</p>"
                ),
            },
        ],
    },
    {
        "slug": "demo-ideen-einreichen",
        "title": "Ideen einreichen",
        "category": "demo-beteiligung",
        "order": 40,
        "read_length": 3,
        "icon": "lightbulb.png",
        "blocks": [
            {
                "title": "Eine Idee erstellen",
                "description": (
                    "<p>Beschreibe deine Idee möglichst konkret und reiche "
                    "sie anschließend zur Abstimmung ein.</p>"
                ),
            },
        ],
    },
    {
        "slug": "demo-projekt-anlegen",
        "title": "Projekt anlegen",
        "category": "demo-projekte",
        "order": 50,
        "read_length": 5,
        "icon": "cubes.png",
        "blocks": [
            {
                "title": "Neues Projekt starten",
                "description": (
                    "<p>Lege ein Projekt an, wähle die passenden Module und "
                    "veröffentliche es anschließend.</p>"
                ),
            },
            {
                "title": "Projekt veröffentlichen",
                "description": (
                    "<p>Erst nach der Veröffentlichung ist das Projekt für "
                    "Teilnehmer:innen sichtbar.</p>"
                ),
            },
        ],
    },
    {
        "slug": "demo-kommentare-moderieren",
        "title": "Kommentare moderieren",
        "category": "demo-moderation",
        "order": 60,
        "read_length": 4,
        "icon": "comment.png",
        "blocks": [
            {
                "title": "Kommentar ausblenden",
                "description": (
                    "<p>Ausgeblendete Kommentare bleiben für die Moderation "
                    "sichtbar, werden aber nicht mehr öffentlich angezeigt.</p>"
                ),
            },
            {
                "title": "Meldung bearbeiten",
                "description": (
                    "<p>Prüfe gemeldete Beiträge und entscheide, ob sie "
                    "freigegeben oder entfernt werden.</p>"
                ),
            },
        ],
    },
    {
        "slug": "demo-datenschutz",
        "title": "Datenschutz & Sicherheit",
        "category": "demo-profil",
        "order": 70,
        "read_length": 2,
        "icon": "shield-halved.png",
        "blocks": [
            {
                "title": "Daten & Privatsphäre",
                "description": (
                    "<p>Hier findest du Hinweise zum Umgang mit deinen "
                    "Daten und zur Sicherheit deines Kontos.</p>"
                ),
            },
        ],
    },
    {
        "slug": "demo-entwurf-passwort",
        "title": "Entwurf: Passwort-Reset",
        "category": "demo-profil",
        "order": 80,
        "read_length": 2,
        "icon": "lock.png",
        "draft": True,
        "blocks": [
            {
                "title": "Passwort-Reset (Entwurf)",
                "description": (
                    "<p>Dieser Nugget ist absichtlich nicht veröffentlicht "
                    "und darf in der Suche nicht auftauchen.</p>"
                ),
            },
        ],
    },
]


class Command(BaseCommand):
    help = (
        "Create demo categories and learning nuggets for trying out the "
        "sidebar search. Existing demo data is updated in place; use --reset "
        "to delete it first."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing demo pages and categories before seeding.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Only print what would be created; do not write anything.",
        )

    def handle(self, *args, **options):
        reset = options["reset"]
        dry_run = options["dry_run"]

        if reset:
            deleted_pages, deleted_categories = self._delete_demo_data(dry_run)
            if dry_run:
                self.stdout.write(
                    f"Would delete {deleted_pages} demo pages and "
                    f"{deleted_categories} demo categories."
                )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"Deleted {deleted_pages} demo pages and "
                        f"{deleted_categories} demo categories."
                    )
                )

        center = self._get_or_create_center(dry_run)
        if dry_run:
            self.stdout.write(
                f"Would seed {len(NUGGETS)} demo nuggets in "
                f"{len(CATEGORIES)} categories under {center.title!r}."
            )
            return

        categories = self._create_categories()
        created, updated, drafts = self._create_nuggets(center, categories)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded learning nuggets under {center.title!r}: "
                f"{created} created, {updated} updated, {drafts} draft(s)."
            )
        )
        self.stdout.write(
            "Try the sidebar search with: Profil, Passwort, regist, Projekt, "
            "Moderation, Datenschutz."
        )

    def _get_or_create_center(self, dry_run):
        locale = default_content_locale()
        center = LearningCenterPage.objects.filter(locale=locale).first()
        if center:
            if not center.live:
                if dry_run:
                    self.stdout.write(
                        "Would publish the existing Learning Center page."
                    )
                else:
                    center.save_revision().publish()
            return center

        root = Page.get_first_root_node()
        home = root.get_children().first() if root else None
        if home is None:
            raise CommandError(
                "No homepage found. Create a homepage in Wagtail first, then "
                "run this command again."
            )

        if dry_run:
            return LearningCenterPage(title="Learning Center", locale=locale)

        center = LearningCenterPage(
            title="Learning Center", slug="learning-center", locale=locale
        )
        home.add_child(instance=center)
        center.save_revision().publish()
        self.stdout.write(
            self.style.SUCCESS(f"Created Learning Center page at {center.url}.")
        )
        return center

    def _create_categories(self):
        locale = default_content_locale()
        permission_levels = {}
        for data in PERMISSION_LEVELS:
            level, _ = PermissionLevel.objects.get_or_create(
                locale=locale,
                name=data["name"],
                defaults={"order": data["order"]},
            )
            permission_levels[level.name] = level

        categories = {}
        for data in CATEGORIES:
            category, _ = LearningCategory.objects.update_or_create(
                locale=locale,
                slug=data["slug"],
                defaults={
                    "name": data["name"],
                    "description": data["description"],
                    "permission_level": permission_levels[data["permission_level"]],
                    "order": data["order"],
                },
            )
            categories[category.slug] = category
        return categories

    def _get_or_create_icon(self, filename):
        """Import a bundled PNG into Wagtail images and return it."""
        if not filename:
            return None

        image_model = get_image_model()
        # The prefix marks seed-owned images so they are not confused with
        # editor uploads that happen to use the same file name.
        title = f"[demo] Learning nugget icon: {Path(filename).stem.replace('-', ' ')}"
        image = image_model.objects.filter(title=title).first()
        if image is not None:
            return image

        path = finders.find(f"{ICON_DIR}/{filename}")
        if path is None:
            return None

        with open(path, "rb") as source:
            image = image_model(title=title)
            image.file.save(filename, File(source), save=True)
        return image

    def _create_nuggets(self, center, categories):
        created = updated = drafts = 0
        icons = {}
        locale = default_content_locale()

        for data in NUGGETS:
            category = categories[data["category"]]
            content = [("learning_nugget", block) for block in data.get("blocks", [])]
            page = (
                LearningNuggetPage.objects.child_of(center)
                .filter(slug=data["slug"], locale=locale)
                .first()
            )
            is_draft = data.get("draft", False)

            icon_name = data.get("icon")
            if icon_name not in icons:
                icons[icon_name] = self._get_or_create_icon(icon_name)
            icon = icons[icon_name]

            if page is None:
                page = LearningNuggetPage(
                    title=data["title"],
                    slug=data["slug"],
                    category=category,
                    content=content,
                    icon=icon,
                    read_length=data.get("read_length"),
                    order=data["order"],
                    live=not is_draft,
                    locale=locale,
                )
                center.add_child(instance=page)
                created += 1
            else:
                page.title = data["title"]
                page.category = category
                page.content = content
                page.icon = icon
                page.read_length = data.get("read_length")
                page.order = data["order"]
                page.save()
                updated += 1

            if is_draft:
                if page.live:
                    page.unpublish()
                else:
                    page.save()
                drafts += 1
            else:
                page.save_revision().publish()

        return created, updated, drafts

    def _delete_demo_data(self, dry_run):
        locale = default_content_locale()
        page_keys = list(
            LearningNuggetPage.objects.filter(
                locale=locale, slug__startswith=DEMO_SLUG_PREFIX
            ).values_list("translation_key", flat=True)
        )
        category_keys = list(
            LearningCategory.objects.filter(
                locale=locale, slug__startswith=DEMO_SLUG_PREFIX
            ).values_list("translation_key", flat=True)
        )
        # Remove translations of the German demo records as well so a reset
        # does not leave orphaned copies behind.
        pages = LearningNuggetPage.objects.filter(translation_key__in=page_keys)
        categories = LearningCategory.objects.filter(translation_key__in=category_keys)

        page_count = pages.count()
        category_count = categories.count()
        if dry_run:
            return page_count, category_count

        for page in pages:
            page.delete()
        categories.delete()
        return page_count, category_count
