from __future__ import annotations

import csv
import hashlib
import os
import random
import shutil
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.request import Request, urlopen

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from face_delivery.models import (
    ClientEventAccess,
    ClientFaceProfile,
    ClientFaceSearch,
    DownloadHistory,
    EventGalleryAccess,
    EventPhoto,
    FaceEmbedding,
    SearchMatch,
)
from face_delivery.services.client_portal import (
    get_or_create_client_event_access,
    get_or_create_event_gallery_access,
)
from face_delivery.services.processing import process_event_photo
from payments.models import (
    ClientPayment,
    EventPaymentSummary,
    ExpenseItem,
    ExpensePayment,
    StaffAssignment,
    StaffPayment,
    TransactionLedger,
)
from studio.cms import ensure_default_menus
from studio.models import (
    CMSRevision,
    Booking,
    ContactDetail,
    DashboardNotification,
    GalleryAsset,
    GalleryItem,
    Inquiry,
    MediaFile,
    NavigationItem,
    NavigationMenu,
    NotificationReadState,
    NotificationTypeSetting,
    Package,
    Role,
    Service,
    SiteContentBlock,
    SocialLink,
    Testimonial,
    User,
    VideoItem,
    WebsitePage,
    WebsiteSection,
    WebsiteSetting,
)


DEMO_DOMAIN = "everafter-demo.test"
ADMIN_PASSWORD = "AdminDemo!2026"
STAFF_PASSWORD = "StaffDemo!2026"
CLIENT_PASSWORD = "ClientDemo!2026"
CLIENT_COUNT = 210
PHOTO_POOL_SIZE = 360
VIDEO_POOL_SIZE = 84
PHOTO_COUNT_MIN = 20
PHOTO_COUNT_SPREAD = 4
VIDEO_COUNT_MIN = 2
VIDEO_COUNT_SPREAD = 2
BATCH_SIZE = 500
DEMO_PHONE_PREFIX = "+977-98"
DEFAULT_SEED = 20260415

ROLE_DEFINITIONS = {
    "Super Admin": [
        "dashboard:read",
        "dashboard:write",
        "bookings:read",
        "bookings:write",
        "inquiries:read",
        "inquiries:write",
        "gallery:read",
        "gallery:write",
        "videos:read",
        "videos:write",
        "services:read",
        "services:write",
        "packages:read",
        "packages:write",
        "testimonials:read",
        "testimonials:write",
        "content:read",
        "content:write",
        "media:read",
        "media:write",
        "staff:read",
        "staff:write",
        "roles:read",
        "roles:write",
        "payments:read",
        "payments:write",
        "face_delivery:read",
        "face_delivery:write",
        "settings:read",
        "settings:write",
        "website_builder:read",
        "website_builder:write",
    ],
    "Admin": [
        "dashboard:read",
        "bookings:read",
        "bookings:write",
        "inquiries:read",
        "inquiries:write",
        "gallery:read",
        "gallery:write",
        "videos:read",
        "videos:write",
        "services:read",
        "services:write",
        "packages:read",
        "packages:write",
        "testimonials:read",
        "testimonials:write",
        "content:read",
        "content:write",
        "media:read",
        "media:write",
        "payments:read",
        "payments:write",
        "face_delivery:read",
        "face_delivery:write",
        "staff:read",
        "staff:write",
        "roles:read",
        "settings:read",
        "settings:write",
        "website_builder:read",
    ],
    "Manager": [
        "dashboard:read",
        "bookings:read",
        "bookings:write",
        "inquiries:read",
        "payments:read",
        "payments:write",
        "face_delivery:read",
        "face_delivery:write",
    ],
    "Accountant": [
        "dashboard:read",
        "bookings:read",
        "payments:read",
        "payments:write",
    ],
    "Editor": [
        "dashboard:read",
        "gallery:read",
        "gallery:write",
        "videos:read",
        "videos:write",
        "media:read",
        "media:write",
    ],
    "Staff": [
        "dashboard:read",
        "bookings:read",
        "bookings:write",
        "inquiries:read",
        "inquiries:write",
        "gallery:read",
        "gallery:write",
        "videos:read",
        "videos:write",
        "face_delivery:read",
        "face_delivery:write",
    ],
    "Viewer": [
        "dashboard:read",
        "bookings:read",
        "inquiries:read",
        "gallery:read",
        "videos:read",
        "services:read",
        "packages:read",
        "testimonials:read",
        "content:read",
        "media:read",
        "payments:read",
        "face_delivery:read",
        "settings:read",
    ],
}

PACKAGE_DEFINITIONS = {
    "Basic": {
        "price_text": "NPR 120,000",
        "amount": Decimal("120000.00"),
        "discount": Decimal("4000.00"),
        "features": [
            "Half-day coverage for intimate wedding moments",
            "120 color-graded photos",
            "Private online gallery delivery",
            "Two social teaser films",
        ],
    },
    "Premium": {
        "price_text": "NPR 195,000",
        "amount": Decimal("195000.00"),
        "discount": Decimal("8000.00"),
        "features": [
            "Full day wedding photography and cinematic coverage",
            "350 fully edited photos",
            "Highlight film plus teaser reels",
            "Dedicated editor and polished delivery timeline",
        ],
    },
    "Royal": {
        "price_text": "NPR 320,000",
        "amount": Decimal("320000.00"),
        "discount": Decimal("15000.00"),
        "features": [
            "Multi-event royal wedding storytelling",
            "650 premium retouched photos",
            "Feature film, reels, and priority post-production",
            "Lead photographer, videographer, editor, and coordination",
        ],
    },
}

SERVICE_DEFINITIONS = [
    ("Wedding Photography", "Editorial wedding storytelling with guided portraits, rich candids, and polished ceremony coverage."),
    ("Cinematic Wedding Films", "Short-form and feature films with premium pacing, sound design, and emotional movement."),
    ("Engagement Sessions", "Soft, cinematic pre-wedding portraits crafted for invitations, websites, and save-the-date reveals."),
    ("Reception Coverage", "Elegant after-party storytelling with entrance moments, speeches, performances, and family portraits."),
    ("Luxury Album Design", "Heirloom-ready album sequencing with premium layouts, retouching, and print prep support."),
    ("Color-Graded Reels", "Modern teaser films and vertical edits styled for Instagram, WhatsApp, and hero sections."),
]

TESTIMONIAL_SNIPPETS = [
    "The photos looked cinematic, expensive, and deeply emotional from the very first preview.",
    "Everything from the gallery delivery to the payment trail felt polished and incredibly professional.",
    "Our portraits felt like editorial wedding frames while the candid moments still felt natural and warm.",
    "The team turned every ritual, family moment, and sunset portrait into a premium visual story.",
    "The films loaded beautifully, the private gallery felt smooth, and the overall experience was calm and luxurious.",
]

CONTENT_BLOCKS = [
    (
        "home",
        "Premium wedding demo environment",
        "A resettable, production-style demo build with dense bookings, galleries, films, payments, and client portal access.",
    ),
    (
        "about",
        "Luxury visual storytelling for QA",
        "Every couple, event, credential, and payment in this dataset is fictional and generated for testing only.",
    ),
    (
        "services",
        "Designed for admin and frontend testing",
        "The seeded content is intentionally rich so dashboards, sliders, tables, cards, and galleries all feel real immediately.",
    ),
]

SOCIAL_LINKS = [
    ("Instagram", "https://instagram.com/everafterdemo", "fa-brands fa-instagram"),
    ("YouTube", "https://youtube.com/@everafterdemo", "fa-brands fa-youtube"),
    ("Facebook", "https://facebook.com/everafterdemo", "fa-brands fa-facebook-f"),
    ("Pinterest", "https://pinterest.com/everafterdemo", "fa-brands fa-pinterest-p"),
]

VENUES = [
    "The Rose Court, Kathmandu",
    "Lakeview Manor, Pokhara",
    "Velvet Pavilion, Lalitpur",
    "Moonlight Courtyard, Bhaktapur",
    "Saffron Palace, Kathmandu",
    "The Orchid Ballroom, Hetauda",
    "Riverstone Estate, Pokhara",
    "Heritage Terrace, Bhaktapur",
    "Ivory Hall, Lalitpur",
    "Sunset Grove, Banepa",
]

CLIENT_FIRST_NAMES = [
    "Aanya",
    "Aarav",
    "Aisha",
    "Amara",
    "Amelia",
    "Anaya",
    "Aria",
    "Aryan",
    "Charlotte",
    "Clara",
    "Daniel",
    "Diya",
    "Eden",
    "Elena",
    "Eliana",
    "Ella",
    "Ethan",
    "Eva",
    "Harper",
    "Hazel",
    "Iris",
    "Isla",
    "Jasmine",
    "Julian",
    "Kai",
    "Kiara",
    "Layla",
    "Leah",
    "Liam",
    "Lucia",
    "Mason",
    "Maya",
    "Mia",
    "Mila",
    "Naomi",
    "Nina",
    "Noah",
    "Olivia",
    "Priya",
    "Rhea",
    "Saanvi",
    "Sofia",
    "Tara",
    "Vivian",
    "Willow",
    "Zara",
]

PARTNER_FIRST_NAMES = [
    "Aiden",
    "Alicia",
    "Ariana",
    "Arjun",
    "Ava",
    "Benjamin",
    "Brielle",
    "Cole",
    "Damian",
    "Elise",
    "Elliot",
    "Emma",
    "Evan",
    "Grace",
    "Henry",
    "Ian",
    "Jack",
    "Jordan",
    "Juliet",
    "Lila",
    "Luca",
    "Madeline",
    "Mason",
    "Mira",
    "Nathan",
    "Nora",
    "Owen",
    "Parker",
    "Riley",
    "Samuel",
    "Sara",
    "Theo",
    "Vivian",
    "Willow",
]

LAST_NAMES = [
    "Adhikari",
    "Bennett",
    "Bista",
    "Carter",
    "Chaudhary",
    "Clarke",
    "Collins",
    "Dahal",
    "Gurung",
    "Joshi",
    "Khadka",
    "Lama",
    "Maharjan",
    "Pandey",
    "Pradhan",
    "Rai",
    "Shah",
    "Shrestha",
    "Singh",
    "Thapa",
]

TEAM_BLUEPRINTS = [
    ("demoadmin", "Elena Roswell", "Admin", "admin", "studio admin"),
    ("demoops", "Noah Mercer", "Admin", "admin", "operations"),
    ("photolead01", "Ariana Vale", "Staff", "staff", "photographer"),
    ("photolead02", "Rohan Mills", "Staff", "staff", "photographer"),
    ("photosecond01", "Mila Cross", "Staff", "staff", "photographer"),
    ("photosecond02", "Jonah Pierce", "Staff", "staff", "photographer"),
    ("videolead01", "Evan Brooks", "Staff", "staff", "videographer"),
    ("videolead02", "Leah Woods", "Staff", "staff", "videographer"),
    ("videosecond01", "Julian Hart", "Staff", "staff", "videographer"),
    ("videosecond02", "Ava Collins", "Staff", "staff", "videographer"),
    ("editlead01", "Sofia Lane", "Editor", "staff", "editor"),
    ("editlead02", "Iris Cole", "Editor", "staff", "editor"),
    ("colorist01", "Theo Bennett", "Editor", "staff", "editor"),
    ("planner01", "Nina Foster", "Manager", "staff", "coordinator"),
    ("accounts01", "Mason Reed", "Accountant", "staff", "accountant"),
]

PHOTO_SOURCES = [
    {
        "url": "https://cdn.pixabay.com/photo/2026/01/18/17/55/17-55-14-137_1280.jpg",
        "keywords": ["luxury wedding couple", "royal indian wedding", "cinematic wedding photography"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2023/08/08/09/21/couple-8176870_640.jpg",
        "keywords": ["wedding couple sunset cinematic", "high end wedding shoot", "professional dslr"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2014/02/07/11/36/happy-valentines-day-260899_640.jpg",
        "keywords": ["editorial wedding photography", "soft lighting", "bokeh wedding"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2021/11/12/01/40/wedding-6787691_1280.jpg",
        "keywords": ["luxury wedding shoot", "wedding couple", "cinematic sunset portrait"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2016/11/18/22/21/bride-1837148_640.jpg",
        "keywords": ["bridal details", "wedding bouquet", "professional wedding styling"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2014/09/23/21/01/newlyweds-458119_640.jpg",
        "keywords": ["newlyweds", "premium wedding portrait", "royal couple"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2021/01/27/15/54/wedding-5955351_640.jpg",
        "keywords": ["wedding ceremony", "bride groom", "cinematic couple"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2019/06/25/04/01/wedding-4297343_640.jpg",
        "keywords": ["destination wedding", "editorial wedding photography", "soft light"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2023/07/31/17/06/couple-8161451_640.jpg",
        "keywords": ["wedding couple", "bokeh lights", "premium portrait"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2022/03/09/09/16/wedding-7057465_640.jpg",
        "keywords": ["royal indian wedding", "henna", "wedding ritual"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2018/09/02/20/16/wedding-3649755_640.jpg",
        "keywords": ["bride groom portrait premium", "royal indian wedding", "bridal jewelry"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2020/04/21/17/39/wedding-5073997_640.jpg",
        "keywords": ["indian wedding", "color graded portrait", "luxury wedding"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2016/11/29/09/57/wedding-1868868_1280.jpg",
        "keywords": ["reception", "premium celebration", "luxury banquet"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2021/07/05/09/35/bride-6388640_640.jpg",
        "keywords": ["editorial wedding photography", "professional dslr", "soft portrait"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2016/04/26/08/00/wedding-1353829_640.jpg",
        "keywords": ["celebration exit", "wedding party", "cinematic crowd"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2023/05/30/10/18/wedding-8028163_640.jpg",
        "keywords": ["high end wedding shoot", "luxury wedding couple", "professional dslr"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2016/11/18/18/32/wedding-1836315_640.jpg",
        "keywords": ["wedding ceremony", "soft lighting", "bokeh depth of field"],
    },
    {
        "url": "https://cdn.pixabay.com/photo/2020/09/19/09/40/sunset-5584004_640.jpg",
        "keywords": ["wedding couple sunset cinematic", "editorial portrait", "warm tones"],
    },
]

ROLE_ACCENTS = {
    "admin": ("#be6a85", "#f9d7e2"),
    "operations": ("#9b6ec8", "#ead9f7"),
    "photographer": ("#cb7d61", "#f7dfd3"),
    "videographer": ("#5e8fbf", "#dceaf8"),
    "editor": ("#63a37c", "#dff4e8"),
    "coordinator": ("#7b8da5", "#dfe8f4"),
    "accountant": ("#8b8b8b", "#efefef"),
    "client": ("#d78da3", "#f9e0e8"),
    "superuser": ("#6a5acd", "#e2dcff"),
}

PHOTO_CAPTIONS = [
    "Soft editorial portrait with delicate color grading and premium finish.",
    "Luxury wedding frame with gentle bokeh, balanced skin tones, and cinematic warmth.",
    "Royal celebration detail with refined composition and polished post-production.",
    "Elegant bride and groom portrait designed for hero banners, sliders, and feature galleries.",
    "Evening reception moment with layered light, clean retouching, and premium depth.",
]

VIDEO_TITLES = [
    "Cinematic Prelude",
    "Golden Hour Story",
    "Editorial Wedding Film",
    "Celebration Motion Edit",
    "Luxury Portrait Reel",
    "Reception Atmosphere Film",
]

PACKAGE_ORDER = ["Basic", "Premium", "Royal"]


@dataclass
class SeedResult:
    admin_count: int
    staff_count: int
    client_count: int
    booking_count: int
    gallery_count: int
    photo_count: int
    video_count: int
    payment_summary_count: int
    export_paths: list[str]
    preserved_superusers: int


def money(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def chunked(sequence, size):
    for index in range(0, len(sequence), size):
        yield sequence[index : index + size]


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[index : index + 2], 16) for index in range(0, 6, 2))


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 128), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def hardlink_or_copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        return
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


def aware_datetime(day: date, hour: int, minute: int = 0) -> datetime:
    naive = datetime.combine(day, datetime.min.time()).replace(hour=hour, minute=minute)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def load_font(size: int) -> ImageFont.ImageFont:
    for font_name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(font_name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


class PremiumDemoSeeder:
    def __init__(self, *, stream=None, seed: int = DEFAULT_SEED):
        self.stream = stream
        self.seed = seed
        self.rng = random.Random(seed)

        self.media_root = Path(settings.MEDIA_ROOT)
        self.demo_root = self.media_root / "demo_seed"
        self.source_dir = self.demo_root / "source_pool"
        self.pool_photo_dir = self.demo_root / "pool" / "photos"
        self.pool_video_dir = self.demo_root / "pool" / "videos"
        self.export_dir = self.demo_root / "exports"
        self.client_dir = self.media_root / "clients"
        self.profile_dir = self.media_root / "profiles"
        self.library_dir = self.media_root / "media-library"
        self.delivery_events_dir = self.media_root / "face_delivery" / "events"
        self.delivery_search_dir = self.media_root / "face_delivery" / "searches"
        self.delivery_download_dir = self.media_root / "face_delivery" / "downloads"

        self.role_map: dict[str, Role] = {}
        self.package_map: dict[str, Package] = {}
        self.users_by_username: dict[str, User] = {}
        self.staff_by_specialty: dict[str, list[User]] = defaultdict(list)
        self.client_specs: list[dict] = []
        self.event_specs: list[dict] = []
        self.photo_sources: list[dict] = []
        self.photo_pool: list[dict] = []
        self.video_pool: list[dict] = []
        self.credentials_rows: list[dict] = []
        self.access_rows: list[dict] = []
        self.primary_admin: User | None = None

    def log(self, message: str) -> None:
        if self.stream:
            self.stream.write(message)

    def run(self) -> SeedResult:
        self.prepare_directories()
        self.download_source_media()
        self.build_photo_pool()
        self.build_video_pool()
        preserved_superusers = self.reset_domain_data()
        self.ensure_roles()
        preserved_superusers += self.ensure_superuser()
        self.ensure_notification_controls()
        self.ensure_settings_and_content()
        self.create_packages()
        self.create_services()
        self.create_testimonials()
        self.create_inquiries()
        self.build_client_specs()
        self.create_users()
        self.create_bookings()
        self.create_event_media_and_galleries()
        self.create_payment_records()
        self.create_access_records()
        self.create_media_library_entries()
        export_paths = self.write_exports()
        return SeedResult(
            admin_count=User.objects.filter(account_type="admin").count(),
            staff_count=User.objects.filter(account_type="staff").count(),
            client_count=User.objects.filter(account_type="client").count(),
            booking_count=Booking.objects.count(),
            gallery_count=GalleryItem.objects.count(),
            photo_count=GalleryAsset.objects.count(),
            video_count=VideoItem.objects.count(),
            payment_summary_count=EventPaymentSummary.objects.count(),
            export_paths=export_paths,
            preserved_superusers=preserved_superusers,
        )

    def prepare_directories(self) -> None:
        for directory in [
            self.media_root,
            self.demo_root,
            self.source_dir,
            self.pool_photo_dir,
            self.pool_video_dir,
            self.export_dir,
            self.client_dir,
            self.profile_dir,
            self.library_dir,
            self.delivery_events_dir,
            self.delivery_search_dir,
            self.delivery_download_dir,
        ]:
            directory.mkdir(parents=True, exist_ok=True)

    def download_source_media(self) -> None:
        self.log("Downloading curated premium wedding source photos...")

        def download_one(index: int, source: dict) -> dict:
            url = source["url"]
            extension = Path(url).suffix.lower() or ".jpg"
            target = self.source_dir / f"source_{index + 1:02d}{extension}"
            if not target.exists():
                request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urlopen(request, timeout=20) as response:
                    target.write_bytes(response.read())
            with Image.open(target) as image:
                image.verify()
            return {
                "path": target,
                "keywords": source["keywords"],
                "checksum": sha256_file(target),
                "file_size": target.stat().st_size,
            }

        source_records = []
        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = [executor.submit(download_one, index, source) for index, source in enumerate(PHOTO_SOURCES)]
            for future in as_completed(futures):
                source_records.append(future.result())
        self.photo_sources = sorted(source_records, key=lambda item: item["path"].name)

    def build_photo_pool(self) -> None:
        self.log("Building premium photo pool...")
        self.photo_pool = []
        existing_files = sorted(self.pool_photo_dir.glob("premium_*.jpg"))
        if len(existing_files) == PHOTO_POOL_SIZE:
            for index, output in enumerate(existing_files):
                source = self.photo_sources[index % len(self.photo_sources)]
                self.photo_pool.append(
                    {
                        "path": output,
                        "keywords": source["keywords"],
                        "checksum": sha256_file(output),
                        "file_size": output.stat().st_size,
                        "title": " / ".join(source["keywords"][:2]),
                    }
                )
            return

        shutil.rmtree(self.pool_photo_dir, ignore_errors=True)
        self.pool_photo_dir.mkdir(parents=True, exist_ok=True)

        for index in range(PHOTO_POOL_SIZE):
            source = self.photo_sources[index % len(self.photo_sources)]
            output = self.pool_photo_dir / f"premium_{index + 1:04d}.jpg"
            self.render_premium_photo_variant(
                source_path=source["path"],
                output_path=output,
                variant_seed=self.seed + index * 13,
            )
            self.photo_pool.append(
                {
                    "path": output,
                    "keywords": source["keywords"],
                    "checksum": sha256_file(output),
                    "file_size": output.stat().st_size,
                    "title": " / ".join(source["keywords"][:2]),
                }
            )

    def render_premium_photo_variant(self, *, source_path: Path, output_path: Path, variant_seed: int) -> None:
        rng = random.Random(variant_seed)
        with Image.open(source_path) as image:
            base = ImageOps.exif_transpose(image).convert("RGB")

        width, height = base.size
        target_ratio = 3 / 2
        source_ratio = width / max(height, 1)

        if source_ratio >= target_ratio:
            crop_height = int(height * rng.uniform(0.80, 0.96))
            crop_width = int(crop_height * target_ratio)
        else:
            crop_width = int(width * rng.uniform(0.80, 0.96))
            crop_height = int(crop_width / target_ratio)

        crop_width = min(crop_width, width)
        crop_height = min(crop_height, height)
        max_x = max(width - crop_width, 0)
        max_y = max(height - crop_height, 0)
        offset_x = int(max_x * rng.uniform(0.05, 0.95)) if max_x else 0
        offset_y = int(max_y * rng.uniform(0.05, 0.95)) if max_y else 0

        cropped = base.crop((offset_x, offset_y, offset_x + crop_width, offset_y + crop_height))
        graded = cropped.resize((1600, 1067), Image.Resampling.LANCZOS)

        graded = ImageEnhance.Brightness(graded).enhance(rng.uniform(0.98, 1.08))
        graded = ImageEnhance.Contrast(graded).enhance(rng.uniform(1.05, 1.16))
        graded = ImageEnhance.Color(graded).enhance(rng.uniform(1.06, 1.18))
        graded = ImageEnhance.Sharpness(graded).enhance(rng.uniform(1.05, 1.20))

        blur = graded.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.0, 0.6)))
        graded = Image.blend(graded, blur, rng.uniform(0.02, 0.08))

        warm_overlay = Image.new("RGB", graded.size, rng.choice([(248, 214, 214), (247, 226, 212), (238, 214, 232)]))
        graded = Image.blend(graded, warm_overlay, rng.uniform(0.06, 0.14))

        array = np.array(graded).astype(np.float32)
        x_axis = np.linspace(-1.0, 1.0, array.shape[1], dtype=np.float32)
        y_axis = np.linspace(-1.0, 1.0, array.shape[0], dtype=np.float32)
        xx, yy = np.meshgrid(x_axis, y_axis)
        vignette = 1.0 - 0.16 * np.clip(xx**2 + yy**2, 0.0, 1.0)
        array *= vignette[..., None]

        noise = np.random.default_rng(variant_seed).normal(0.0, 3.0, array.shape)
        array = np.clip(array + noise, 0, 255).astype(np.uint8)
        final_image = Image.fromarray(array, mode="RGB")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_image.save(output_path, quality=86, optimize=True, progressive=True)

    def build_video_pool(self) -> None:
        self.log("Rendering cinematic video pool...")
        self.video_pool = []
        existing_videos = sorted(self.pool_video_dir.glob("cinematic_*.mp4"))
        if len(existing_videos) == VIDEO_POOL_SIZE:
            for index, output_video in enumerate(existing_videos):
                output_thumb = self.pool_video_dir / f"cinematic_{index + 1:03d}.jpg"
                self.video_pool.append(
                    {
                        "path": output_video,
                        "thumbnail_path": output_thumb,
                        "file_size": output_video.stat().st_size,
                        "title": VIDEO_TITLES[index % len(VIDEO_TITLES)],
                    }
                )
            return

        shutil.rmtree(self.pool_video_dir, ignore_errors=True)
        self.pool_video_dir.mkdir(parents=True, exist_ok=True)

        photo_paths = [item["path"] for item in self.photo_pool]
        for index in range(VIDEO_POOL_SIZE):
            variant_seed = self.seed + index * 29
            rng = random.Random(variant_seed)
            selected = [photo_paths[(index * 3 + offset * 17) % len(photo_paths)] for offset in range(3)]
            output_video = self.pool_video_dir / f"cinematic_{index + 1:03d}.mp4"
            output_thumb = self.pool_video_dir / f"cinematic_{index + 1:03d}.jpg"
            self.render_cinematic_video(
                image_paths=selected,
                output_video=output_video,
                output_thumb=output_thumb,
                variant_seed=variant_seed,
            )
            self.video_pool.append(
                {
                    "path": output_video,
                    "thumbnail_path": output_thumb,
                    "file_size": output_video.stat().st_size,
                    "title": rng.choice(VIDEO_TITLES),
                }
            )

    def render_cinematic_video(
        self,
        *,
        image_paths: list[Path],
        output_video: Path,
        output_thumb: Path,
        variant_seed: int,
    ) -> None:
        rng = random.Random(variant_seed)
        width = 640
        height = 360
        fps = 12
        frames_per_segment = 16
        writer = cv2.VideoWriter(
            str(output_video),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )

        first_preview = None
        for image_path in image_paths:
            with Image.open(image_path) as image:
                frame_source = ImageOps.exif_transpose(image).convert("RGB")
            source_array = np.array(frame_source)
            if first_preview is None:
                first_preview = frame_source.resize((1280, 720), Image.Resampling.LANCZOS)

            start_zoom = rng.uniform(1.00, 1.08)
            end_zoom = rng.uniform(1.10, 1.22)
            pan_x = rng.uniform(-0.10, 0.10)
            pan_y = rng.uniform(-0.08, 0.08)

            for frame_index in range(frames_per_segment):
                progress = frame_index / max(frames_per_segment - 1, 1)
                zoom = start_zoom + (end_zoom - start_zoom) * progress
                frame = self.ken_burns_frame(
                    source_array=source_array,
                    output_width=width,
                    output_height=height,
                    zoom=zoom,
                    pan_x=pan_x * (progress - 0.5),
                    pan_y=pan_y * (progress - 0.5),
                )
                if frame_index < 2 or frame_index >= frames_per_segment - 2:
                    fade = 0.82 if frame_index in {0, frames_per_segment - 1} else 0.90
                    frame = np.clip(frame.astype(np.float32) * fade, 0, 255).astype(np.uint8)
                writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))

        writer.release()
        if first_preview is None:
            first_preview = Image.new("RGB", (1280, 720), "#f6d9e1")
        first_preview.save(output_thumb, quality=84, optimize=True)

    def ken_burns_frame(
        self,
        *,
        source_array: np.ndarray,
        output_width: int,
        output_height: int,
        zoom: float,
        pan_x: float,
        pan_y: float,
    ) -> np.ndarray:
        source_height, source_width = source_array.shape[:2]
        target_ratio = output_width / output_height
        crop_width = int(source_width / zoom)
        crop_height = int(crop_width / target_ratio)
        if crop_height > source_height:
            crop_height = int(source_height / zoom)
            crop_width = int(crop_height * target_ratio)
        crop_width = max(min(crop_width, source_width), output_width // 2)
        crop_height = max(min(crop_height, source_height), output_height // 2)

        center_x = source_width / 2 + source_width * pan_x
        center_y = source_height / 2 + source_height * pan_y
        left = int(max(min(center_x - crop_width / 2, source_width - crop_width), 0))
        top = int(max(min(center_y - crop_height / 2, source_height - crop_height), 0))
        cropped = source_array[top : top + crop_height, left : left + crop_width]
        frame = cv2.resize(cropped, (output_width, output_height), interpolation=cv2.INTER_LANCZOS4)
        overlay = np.full(frame.shape, (248, 222, 228), dtype=np.uint8)
        return cv2.addWeighted(frame, 0.92, overlay, 0.08, 0)

    def reset_domain_data(self) -> int:
        self.log("Resetting non-system data while preserving superusers...")
        preserved_superusers = User.objects.filter(is_superuser=True).count()

        with transaction.atomic():
            DownloadHistory.objects.all().delete()
            SearchMatch.objects.all().delete()
            ClientFaceSearch.objects.all().delete()
            FaceEmbedding.objects.all().delete()
            EventPhoto.objects.all().delete()
            ClientEventAccess.objects.all().delete()
            ClientFaceProfile.objects.all().delete()
            EventGalleryAccess.objects.all().delete()

            TransactionLedger.objects.all().delete()
            ClientPayment.objects.all().delete()
            StaffPayment.objects.all().delete()
            ExpensePayment.objects.all().delete()
            StaffAssignment.objects.all().delete()
            ExpenseItem.objects.all().delete()
            EventPaymentSummary.objects.all().delete()

            GalleryAsset.objects.all().delete()
            GalleryItem.objects.all().delete()
            VideoItem.objects.all().delete()
            MediaFile.objects.all().delete()
            DashboardNotification.objects.all().delete()
            NotificationReadState.objects.all().delete()
            NotificationTypeSetting.objects.all().delete()

            Inquiry.objects.all().delete()
            Booking.objects.all().delete()
            Package.objects.all().delete()
            Service.objects.all().delete()
            Testimonial.objects.all().delete()
            SiteContentBlock.objects.all().delete()
            SocialLink.objects.all().delete()
            ContactDetail.objects.all().delete()

            CMSRevision.objects.all().delete()
            NavigationItem.objects.all().delete()
            NavigationMenu.objects.all().delete()
            WebsiteSection.objects.all().delete()
            WebsitePage.objects.all().delete()
            WebsiteSetting.objects.all().delete()

            Role.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()

        for directory in [
            self.client_dir,
            self.profile_dir,
            self.library_dir,
            self.delivery_events_dir,
            self.delivery_search_dir,
            self.delivery_download_dir,
            self.export_dir,
        ]:
            shutil.rmtree(directory, ignore_errors=True)
            directory.mkdir(parents=True, exist_ok=True)
        return preserved_superusers

    def ensure_roles(self) -> None:
        now = timezone.now()
        role_objects = [
            Role(
                name=name,
                slug=slugify(name),
                description=f"Premium demo role for {name}.",
                permissions=permissions,
                created_at=now,
                updated_at=now,
            )
            for name, permissions in ROLE_DEFINITIONS.items()
        ]
        Role.objects.bulk_create(role_objects, batch_size=BATCH_SIZE)
        self.role_map = {role.name: role for role in Role.objects.all()}

    def ensure_superuser(self) -> int:
        superusers = list(User.objects.filter(is_superuser=True))
        if not superusers:
            admin = User.objects.create_superuser(
                username="admin",
                email=f"admin@{DEMO_DOMAIN}",
                password=ADMIN_PASSWORD,
            )
            admin.full_name = "System Super Admin"
            admin.phone = f"{DEMO_PHONE_PREFIX}7001001"
            admin.account_type = "admin"
            admin.status = "active"
            admin.role = self.role_map["Super Admin"]
            profile_name = self.generate_profile_image(
                username=admin.username,
                full_name=admin.full_name,
                specialty="superuser",
            )
            admin.profile_image = profile_name
            admin.profile_photo = f"{settings.MEDIA_URL}{profile_name}"
            admin.save(
                update_fields=[
                    "full_name",
                    "phone",
                    "account_type",
                    "status",
                    "role",
                    "profile_image",
                    "profile_photo",
                ]
            )
            self.credentials_rows.append(
                {
                    "username": admin.username,
                    "email": admin.email,
                    "password": ADMIN_PASSWORD,
                    "account_type": "superuser",
                    "role_name": "Super Admin",
                    "specialty": "superuser",
                    "phone": admin.phone,
                    "full_name": admin.full_name,
                    "booking_reference": "",
                    "portal_url": "/admin/",
                }
            )
            return 1

        for index, user in enumerate(superusers, start=1):
            updated_fields = []
            if not user.full_name:
                user.full_name = f"System Superuser {index}"
                updated_fields.append("full_name")
            if not user.email:
                user.email = f"preserved.superuser{index}@{DEMO_DOMAIN}"
                updated_fields.append("email")
            if not user.phone:
                user.phone = f"{DEMO_PHONE_PREFIX}7001{index:03d}"
                updated_fields.append("phone")
            if user.account_type != "admin":
                user.account_type = "admin"
                updated_fields.append("account_type")
            if user.status != "active":
                user.status = "active"
                updated_fields.append("status")
            if not user.is_staff:
                user.is_staff = True
                updated_fields.append("is_staff")
            if user.role_id != self.role_map["Super Admin"].id:
                user.role = self.role_map["Super Admin"]
                updated_fields.append("role")
            if not user.profile_image:
                profile_name = self.generate_profile_image(
                    username=user.username,
                    full_name=user.full_name,
                    specialty="superuser",
                )
                user.profile_image = profile_name
                user.profile_photo = f"{settings.MEDIA_URL}{profile_name}"
                updated_fields.extend(["profile_image", "profile_photo"])
            if updated_fields:
                user.save(update_fields=updated_fields)
            self.credentials_rows.append(
                {
                    "username": user.username,
                    "email": user.email,
                    "password": "<unchanged>",
                    "account_type": "superuser",
                    "role_name": "Super Admin",
                    "specialty": "preserved superuser",
                    "phone": user.phone,
                    "full_name": user.full_name,
                    "booking_reference": "",
                    "portal_url": "/admin/",
                }
            )
        return 0

    def ensure_notification_controls(self) -> None:
        NotificationTypeSetting.objects.bulk_create(
            [
                NotificationTypeSetting(type_key=type_key, is_enabled=True)
                for type_key in ["general", "booking", "payment", "gallery", "delivery", "inquiry"]
            ],
            batch_size=BATCH_SIZE,
        )

    def ensure_settings_and_content(self) -> None:
        now = timezone.now()
        WebsiteSetting.objects.create(
            pk=1,
            website_name="Ever After Demo Studio",
            hero_title="A premium wedding management demo with cinematic media, polished workflows, and beautiful storytelling.",
            hero_subtitle="Resettable demo content designed for QA, frontend showcases, admin previews, and realistic gallery testing.",
            about_text="A luxurious demo environment for cinematic wedding photography, films, payments, and secure client delivery.",
            services_text="Every service, story, and payment item is generated to feel like a real premium wedding company workflow.",
            package_text="Three package tiers keep package cards and finance tables clean, useful, and visually balanced.",
            footer_text="Ever After Demo Studio",
            primary_color="#0b1a3a",
            secondary_color="#1c1518",
            button_color="#d4af37",
            input_focus_color="#d4af37",
            body_font_family="Cormorant Garamond",
            heading_font_family="Playfair Display",
            booking_button_link="/booking/",
            contact_email=f"hello@{DEMO_DOMAIN}",
            contact_phone=f"{DEMO_PHONE_PREFIX}7000101",
            contact_address="Kathmandu, Nepal",
            seo_meta_title="Ever After Demo Studio | Premium Wedding Management Demo",
            seo_meta_description="Resettable premium demo data for wedding galleries, films, payments, clients, and admin testing.",
            enable_photo_watermark=False,
            created_at=now,
            updated_at=now,
        )
        ContactDetail.objects.create(
            title="Demo Studio Contact",
            email=f"hello@{DEMO_DOMAIN}",
            phone=f"{DEMO_PHONE_PREFIX}7000101",
            address="Kathmandu, Nepal",
            whatsapp_link="https://wa.me/9779800000000",
            created_at=now,
            updated_at=now,
        )
        SiteContentBlock.objects.bulk_create(
            [
                SiteContentBlock(
                    section=section,
                    title=title,
                    body=body,
                    is_visible=True,
                    sort_order=index,
                    created_at=now,
                    updated_at=now,
                )
                for index, (section, title, body) in enumerate(CONTENT_BLOCKS)
            ],
            batch_size=BATCH_SIZE,
        )
        SocialLink.objects.bulk_create(
            [
                SocialLink(
                    platform=platform,
                    url=url,
                    icon_class=icon_class,
                    is_visible=True,
                    sort_order=index,
                    created_at=now,
                    updated_at=now,
                )
                for index, (platform, url, icon_class) in enumerate(SOCIAL_LINKS)
            ],
            batch_size=BATCH_SIZE,
        )
        ensure_default_menus()

    def create_packages(self) -> None:
        now = timezone.now()
        packages = []
        for index, name in enumerate(PACKAGE_ORDER):
            definition = PACKAGE_DEFINITIONS[name]
            packages.append(
                Package(
                    name=name,
                    price=definition["price_text"],
                    features="\n".join(definition["features"]),
                    is_featured=name == "Royal",
                    is_visible=True,
                    sort_order=index,
                    created_at=now,
                    updated_at=now,
                )
            )
        Package.objects.bulk_create(packages, batch_size=BATCH_SIZE)
        self.package_map = {package.name: package for package in Package.objects.all()}

    def create_services(self) -> None:
        now = timezone.now()
        Service.objects.bulk_create(
            [
                Service(
                    icon="fa-camera-retro",
                    title=title,
                    description=description,
                    is_enabled=True,
                    sort_order=index,
                    created_at=now,
                    updated_at=now,
                )
                for index, (title, description) in enumerate(SERVICE_DEFINITIONS)
            ],
            batch_size=BATCH_SIZE,
        )

    def create_testimonials(self) -> None:
        now = timezone.now()
        testimonials = []
        for index in range(30):
            full_name = self.person_name(index)
            event_type = ["wedding", "engagement", "reception"][index % 3]
            testimonials.append(
                Testimonial(
                    client_name=full_name,
                    event_type=event_type,
                    rating=5,
                    feedback=TESTIMONIAL_SNIPPETS[index % len(TESTIMONIAL_SNIPPETS)],
                    is_visible=True,
                    created_at=now - timedelta(days=index * 4),
                    updated_at=now - timedelta(days=index * 4),
                )
            )
        Testimonial.objects.bulk_create(testimonials, batch_size=BATCH_SIZE)

    def create_inquiries(self) -> None:
        now = timezone.now()
        inquiries = []
        inquiry_types = ["wedding", "engagement", "reception", "pre-wedding", "event"]
        for index in range(48):
            full_name = self.person_name(index + 500)
            inquiries.append(
                Inquiry(
                    name=full_name,
                    email=f"inquiry{index + 1:03d}@{DEMO_DOMAIN}",
                    phone=f"{DEMO_PHONE_PREFIX}61{index + 1000:04d}",
                    inquiry_type=inquiry_types[index % len(inquiry_types)],
                    message="Please share availability, package options, and cinematic delivery timelines for a premium wedding celebration.",
                    status="unread" if index % 3 else "read",
                    created_at=now - timedelta(days=index),
                    updated_at=now - timedelta(days=index),
                )
            )
        Inquiry.objects.bulk_create(inquiries, batch_size=BATCH_SIZE)

    def build_client_specs(self) -> None:
        self.client_specs = []
        today = timezone.localdate()
        for index in range(CLIENT_COUNT):
            username = f"client{index + 1:03d}"
            full_name = self.person_name(index)
            partner_name = self.partner_name(index)
            phone = f"{DEMO_PHONE_PREFIX}55{index + 1000:04d}"
            event_count = 3 if index < 6 else 2 if index < 36 else 1
            wedding_date = today - timedelta(days=45 + ((index * 7) % 420))
            self.client_specs.append(
                {
                    "index": index,
                    "username": username,
                    "email": f"{username}@{DEMO_DOMAIN}",
                    "full_name": full_name,
                    "partner_name": partner_name,
                    "phone": phone,
                    "event_count": event_count,
                    "wedding_date": wedding_date,
                    "venue": VENUES[index % len(VENUES)],
                    "reference": f"EVA-{index + 1:04d}",
                }
            )

    def person_name(self, index: int) -> str:
        first = CLIENT_FIRST_NAMES[index % len(CLIENT_FIRST_NAMES)]
        last = LAST_NAMES[(index // len(CLIENT_FIRST_NAMES)) % len(LAST_NAMES)]
        return f"{first} {last}"

    def partner_name(self, index: int) -> str:
        first = PARTNER_FIRST_NAMES[(index * 3) % len(PARTNER_FIRST_NAMES)]
        last = LAST_NAMES[((index // len(PARTNER_FIRST_NAMES)) + 4) % len(LAST_NAMES)]
        return f"{first} {last}"

    def create_users(self) -> None:
        self.log("Creating admin, staff, and client accounts...")
        now = timezone.now()
        users = []

        for index, (username, full_name, role_name, account_type, specialty) in enumerate(TEAM_BLUEPRINTS):
            profile_name = self.generate_profile_image(username=username, full_name=full_name, specialty=specialty)
            users.append(
                User(
                    username=username,
                    email=f"{username}@{DEMO_DOMAIN}",
                    password=make_password(ADMIN_PASSWORD if account_type == "admin" else STAFF_PASSWORD),
                    full_name=full_name,
                    phone=f"{DEMO_PHONE_PREFIX}44{index + 1000:04d}",
                    role=self.role_map[role_name],
                    profile_image=profile_name,
                    profile_photo=f"{settings.MEDIA_URL}{profile_name}",
                    account_type=account_type,
                    status="active",
                    is_active=True,
                    is_staff=True,
                    is_superuser=False,
                    date_joined=now - timedelta(days=200 - index),
                )
            )

        for spec in self.client_specs:
            profile_name = self.generate_profile_image(
                username=spec["username"],
                full_name=spec["full_name"],
                specialty="client",
            )
            users.append(
                User(
                    username=spec["username"],
                    email=spec["email"],
                    password=make_password(CLIENT_PASSWORD),
                    full_name=spec["full_name"],
                    phone=spec["phone"],
                    role=None,
                    profile_image=profile_name,
                    profile_photo=f"{settings.MEDIA_URL}{profile_name}",
                    account_type="client",
                    booking_reference=spec["reference"],
                    status="active",
                    is_active=True,
                    is_staff=False,
                    is_superuser=False,
                    date_joined=now - timedelta(days=150 - (spec["index"] % 45)),
                )
            )

        User.objects.bulk_create(users, batch_size=200)
        self.users_by_username = {user.username: user for user in User.objects.select_related("role").all()}

        for username, _full_name, role_name, account_type, specialty in TEAM_BLUEPRINTS:
            user = self.users_by_username[username]
            mapped_specialty = specialty if specialty in {"photographer", "videographer", "editor"} else None
            if mapped_specialty:
                self.staff_by_specialty[mapped_specialty].append(user)
            self.credentials_rows.append(
                {
                    "username": user.username,
                    "email": user.email,
                    "password": ADMIN_PASSWORD if account_type == "admin" else STAFF_PASSWORD,
                    "account_type": account_type,
                    "role_name": role_name,
                    "specialty": specialty,
                    "phone": user.phone,
                    "full_name": user.full_name,
                    "booking_reference": "",
                    "portal_url": "/login/",
                }
            )

        for spec in self.client_specs:
            user = self.users_by_username[spec["username"]]
            spec["user"] = user
            self.credentials_rows.append(
                {
                    "username": user.username,
                    "email": user.email,
                    "password": CLIENT_PASSWORD,
                    "account_type": "client",
                    "role_name": "Client",
                    "specialty": "client",
                    "phone": user.phone,
                    "full_name": user.full_name,
                    "booking_reference": user.booking_reference,
                    "portal_url": "/client/login/",
                }
            )

        self.primary_admin = self.users_by_username.get("demoadmin") or User.objects.filter(is_superuser=True).first()

    def generate_profile_image(self, *, username: str, full_name: str, specialty: str) -> str:
        relative_name = Path("profiles") / f"{username}.jpg"
        absolute_path = self.media_root / relative_name
        absolute_path.parent.mkdir(parents=True, exist_ok=True)

        accent_hex, soft_hex = ROLE_ACCENTS.get(specialty, ROLE_ACCENTS["client"])
        accent = hex_to_rgb(accent_hex)
        soft = hex_to_rgb(soft_hex)
        source = self.photo_sources[self.rng.randrange(len(self.photo_sources))]["path"]

        with Image.open(source) as image:
            base = ImageOps.exif_transpose(image).convert("RGB")
        side = min(base.size)
        left = (base.width - side) // 2
        top = (base.height - side) // 2
        portrait = base.crop((left, top, left + side, top + side)).resize((640, 640), Image.Resampling.LANCZOS)
        portrait = portrait.filter(ImageFilter.GaussianBlur(radius=2.0))

        overlay = Image.new("RGB", portrait.size, soft)
        portrait = Image.blend(portrait, overlay, 0.55)
        canvas = Image.new("RGB", (640, 640), soft)
        canvas.paste(portrait, (0, 0))

        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle((42, 42, 598, 598), radius=38, outline=(255, 255, 255), width=4)
        draw.ellipse((160, 118, 480, 438), fill=accent)

        initials = "".join(part[0].upper() for part in full_name.split()[:2] if part) or username[:2].upper()
        initials_font = load_font(130)
        name_font = load_font(34)
        subtitle_font = load_font(22)

        initials_box = draw.textbbox((0, 0), initials, font=initials_font)
        name_box = draw.textbbox((0, 0), full_name, font=name_font)
        subtitle_text = specialty.replace("_", " ").title()
        subtitle_box = draw.textbbox((0, 0), subtitle_text, font=subtitle_font)

        draw.text(
            ((640 - (initials_box[2] - initials_box[0])) / 2, 185),
            initials,
            fill="white",
            font=initials_font,
        )
        draw.text(
            ((640 - (name_box[2] - name_box[0])) / 2, 470),
            full_name,
            fill=(48, 34, 38),
            font=name_font,
        )
        draw.text(
            ((640 - (subtitle_box[2] - subtitle_box[0])) / 2, 520),
            subtitle_text,
            fill=(121, 99, 108),
            font=subtitle_font,
        )
        canvas.save(absolute_path, quality=88, optimize=True)
        return relative_name.as_posix()

    def create_bookings(self) -> None:
        self.log("Creating bookings and event timelines...")
        self.event_specs = []
        client_updates = []
        total_photo_count = 0
        total_video_count = 0

        for spec in self.client_specs:
            event_sequence = self.resolve_event_sequence(spec)
            first_reference = ""
            for sequence, event_type, event_date in event_sequence:
                package_name = self.resolve_package_name(event_type, spec["index"], sequence)
                payment_plan = self.resolve_payment_plan(spec["index"], sequence)
                photographer = self.choose_staff("photographer", spec["index"] + sequence)
                booking_reference = f"{spec['reference']}-{sequence}"
                booking = Booking.objects.create(
                    client_name=f"{spec['full_name']} & {spec['partner_name']}",
                    email=spec["email"],
                    phone=spec["phone"],
                    event_type=event_type,
                    event_date=event_date,
                    location=VENUES[(spec["index"] + sequence) % len(VENUES)],
                    message=(
                        f"Premium {package_name} package for a {event_type} celebration. "
                        f"Primary contact: {spec['full_name']}. Internal reference: {booking_reference}."
                    ),
                    status="completed" if payment_plan != "pending" else "confirmed",
                    assigned_staff=photographer,
                )
                photo_count = PHOTO_COUNT_MIN + ((spec["index"] + sequence) % PHOTO_COUNT_SPREAD)
                video_count = VIDEO_COUNT_MIN + (1 if (spec["index"] + sequence) % VIDEO_COUNT_SPREAD == 0 else 0)
                total_photo_count += photo_count
                total_video_count += video_count
                self.event_specs.append(
                    {
                        "client_spec": spec,
                        "client_user": spec["user"],
                        "booking": booking,
                        "sequence": sequence,
                        "event_type": event_type,
                        "event_date": event_date,
                        "package_name": package_name,
                        "payment_plan": payment_plan,
                        "booking_reference": booking_reference,
                        "photo_count": photo_count,
                        "video_count": video_count,
                    }
                )
                if not first_reference or event_type == "wedding":
                    first_reference = booking_reference
            spec["user"].booking_reference = first_reference or spec["reference"]
            client_updates.append(spec["user"])

        User.objects.bulk_update(client_updates, ["booking_reference"], batch_size=200)
        for row in self.credentials_rows:
            if row["account_type"] == "client":
                user = self.users_by_username[row["username"]]
                row["booking_reference"] = user.booking_reference
        self.log(
            f"Prepared {len(self.event_specs)} events with {total_photo_count} photos and {total_video_count} videos scheduled."
        )

    def resolve_event_sequence(self, spec: dict) -> list[tuple[int, str, date]]:
        wedding_date = spec["wedding_date"]
        if spec["event_count"] == 1:
            return [(1, "wedding", wedding_date)]
        if spec["event_count"] == 2:
            return [
                (1, "engagement", wedding_date - timedelta(days=38 + (spec["index"] % 18))),
                (2, "wedding", wedding_date),
            ]
        return [
            (1, "engagement", wedding_date - timedelta(days=45 + (spec["index"] % 20))),
            (2, "wedding", wedding_date),
            (3, "reception", wedding_date + timedelta(days=2 + (spec["index"] % 4))),
        ]

    def resolve_package_name(self, event_type: str, index: int, sequence: int) -> str:
        if event_type == "engagement":
            return "Basic" if (index + sequence) % 3 else "Premium"
        if event_type == "reception":
            return "Premium" if index % 4 else "Royal"
        return "Royal" if index % 5 == 0 else "Premium"

    def resolve_payment_plan(self, index: int, sequence: int) -> str:
        selector = (index + sequence) % 10
        if selector in {0, 1, 2, 3, 4, 5}:
            return "paid"
        if selector in {6, 7, 8}:
            return "partial"
        return "overdue"

    def choose_staff(self, specialty: str, offset: int) -> User:
        staff_pool = self.staff_by_specialty[specialty]
        return staff_pool[offset % len(staff_pool)]

    def create_event_media_and_galleries(self) -> None:
        self.log("Creating event galleries, photos, and local cinematic videos...")
        gallery_assets = []
        video_items = []
        delivery_photos = []
        delivery_event_ids = set()

        for index, event_spec in enumerate(self.event_specs):
            booking = event_spec["booking"]
            client_user = event_spec["client_user"]
            booking_slug = slugify(f"{booking.client_name}-{booking.event_type}-{booking.id}")[:60]
            event_root = self.client_dir / str(client_user.id) / str(booking.id)
            photos_dir = event_root / "photos"
            videos_dir = event_root / "videos"
            photos_dir.mkdir(parents=True, exist_ok=True)
            videos_dir.mkdir(parents=True, exist_ok=True)

            chosen_photos = random.Random(self.seed + booking.id).sample(self.photo_pool, event_spec["photo_count"])
            gallery_item = GalleryItem.objects.create(
                title=f"{booking.client_name} {booking.get_event_type_display()} Story",
                description=(
                    f"Premium {event_spec['package_name']} coverage for {booking.location} with polished color grading and cinematic storytelling."
                ),
                category=booking.event_type,
                event=booking,
                project_date=booking.event_date,
                image="",
                is_featured=event_spec["package_name"] == "Royal" or index % 4 == 0,
                is_visible=True,
                sort_order=index,
            )

            cover_name = ""
            for photo_index, photo_entry in enumerate(chosen_photos, start=1):
                relative_photo = (
                    Path("clients")
                    / str(client_user.id)
                    / str(booking.id)
                    / "photos"
                    / f"{booking_slug}-{photo_index:02d}.jpg"
                )
                target_photo = self.media_root / relative_photo
                hardlink_or_copy(photo_entry["path"], target_photo)
                if not cover_name:
                    cover_name = relative_photo.as_posix()

                delivery_relative = (
                    Path("face_delivery")
                    / "events"
                    / str(booking.id)
                    / f"{booking_slug}-{photo_index:02d}.jpg"
                )
                delivery_target = self.media_root / delivery_relative
                hardlink_or_copy(photo_entry["path"], delivery_target)

                gallery_assets.append(
                    GalleryAsset(
                        gallery_item=gallery_item,
                        title=f"{booking.client_name} frame {photo_index}",
                        caption=PHOTO_CAPTIONS[(photo_index + booking.id) % len(PHOTO_CAPTIONS)],
                        image=relative_photo.as_posix(),
                        is_visible=True,
                        sort_order=photo_index,
                        created_at=aware_datetime(booking.event_date, 11),
                        updated_at=aware_datetime(booking.event_date, 17),
                    )
                )
                delivery_photos.append(
                    EventPhoto(
                        event=booking,
                        uploaded_by=booking.assigned_staff,
                        original_image=delivery_relative.as_posix(),
                        original_name=delivery_target.name,
                        file_size=photo_entry["file_size"],
                        checksum=photo_entry["checksum"],
                        processed_status="queued",
                        face_count=0,
                        processing_note="Queued for premium demo face indexing.",
                        processed_at=None,
                        is_active=True,
                        created_at=aware_datetime(booking.event_date, 18),
                        updated_at=aware_datetime(booking.event_date, 19),
                    )
                )
                delivery_event_ids.add(booking.id)

            gallery_item.image = cover_name
            gallery_item.save(update_fields=["image"])

            chosen_videos = random.Random(self.seed + booking.id * 5).sample(self.video_pool, event_spec["video_count"])
            for video_index, video_entry in enumerate(chosen_videos, start=1):
                relative_video = (
                    Path("clients")
                    / str(client_user.id)
                    / str(booking.id)
                    / "videos"
                    / f"{booking_slug}-{video_index:02d}.mp4"
                )
                relative_thumb = (
                    Path("clients")
                    / str(client_user.id)
                    / str(booking.id)
                    / "videos"
                    / f"{booking_slug}-{video_index:02d}.jpg"
                )
                hardlink_or_copy(video_entry["path"], self.media_root / relative_video)
                hardlink_or_copy(video_entry["thumbnail_path"], self.media_root / relative_thumb)
                video_items.append(
                    VideoItem(
                        title=f"{booking.client_name} {video_entry['title']}",
                        description=f"Cinematic {booking.get_event_type_display().lower()} motion story created for premium demo playback.",
                        event=booking,
                        platform="direct",
                        video_file=relative_video.as_posix(),
                        thumbnail=relative_thumb.as_posix(),
                        is_featured=event_spec["package_name"] == "Royal" or video_index == 1,
                        is_visible=True,
                        sort_order=video_index,
                        created_at=aware_datetime(booking.event_date, 20),
                        updated_at=aware_datetime(booking.event_date, 20),
                    )
                )

        for chunk in chunked(gallery_assets, BATCH_SIZE):
            GalleryAsset.objects.bulk_create(chunk, batch_size=BATCH_SIZE)
        for chunk in chunked(video_items, BATCH_SIZE):
            VideoItem.objects.bulk_create(chunk, batch_size=BATCH_SIZE)
        for chunk in chunked(delivery_photos, BATCH_SIZE):
            EventPhoto.objects.bulk_create(chunk, batch_size=BATCH_SIZE)
        if delivery_event_ids:
            self.log("Indexing seeded AI delivery photos...")
            seeded_photo_ids = list(
                EventPhoto.objects.filter(event_id__in=delivery_event_ids)
                .order_by("event_id", "id")
                .values_list("id", flat=True)
            )
            for photo_id in seeded_photo_ids:
                process_event_photo(photo_id)

    def create_payment_records(self) -> None:
        self.log("Creating payment summaries, staff assignments, and equipment rentals...")
        today = timezone.localdate()
        for index, event_spec in enumerate(self.event_specs):
            booking = event_spec["booking"]
            package = PACKAGE_DEFINITIONS[event_spec["package_name"]]
            package_amount = package["amount"]
            discount_amount = package["discount"] if event_spec["package_name"] != "Basic" else Decimal("0.00")
            summary, _ = EventPaymentSummary.objects.get_or_create(event=booking)
            summary.package_amount = package_amount
            summary.discount_amount = discount_amount
            summary.due_date = booking.event_date + timedelta(days=14)
            summary.allow_overpayment = False
            summary.note = f"{event_spec['package_name']} package summary for {booking.client_name}."
            summary.save()
            final_payable = summary.final_payable_amount
            advance_amount = money(final_payable * Decimal("0.40"))
            balance_amount = money(final_payable - advance_amount)

            ClientPayment.objects.create(
                event_summary=summary,
                amount=advance_amount,
                payment_date=booking.event_date - timedelta(days=25),
                payment_method="bank_transfer",
                reference_number=f"ADV-{booking.id:05d}",
                note="Advance booking payment",
                received_by=self.primary_admin,
                is_advance=True,
            )

            if event_spec["payment_plan"] == "paid":
                ClientPayment.objects.create(
                    event_summary=summary,
                    amount=balance_amount,
                    payment_date=booking.event_date + timedelta(days=5),
                    payment_method="online",
                    reference_number=f"BAL-{booking.id:05d}",
                    note="Final client settlement",
                    received_by=self.primary_admin,
                    is_advance=False,
                )
            elif event_spec["payment_plan"] == "partial":
                ClientPayment.objects.create(
                    event_summary=summary,
                    amount=money(balance_amount * Decimal("0.35")),
                    payment_date=booking.event_date + timedelta(days=7),
                    payment_method="bank_transfer",
                    reference_number=f"PAR-{booking.id:05d}",
                    note="Partial follow-up payment",
                    received_by=self.primary_admin,
                    is_advance=False,
                )

            assignment_map = {
                "photographer": self.choose_staff("photographer", index),
                "videographer": self.choose_staff("videographer", index + 1),
                "editor": self.choose_staff("editor", index + 2),
            }
            assignment_bases = self.assignment_amounts(event_spec["package_name"])
            for role_name, staff_member in assignment_map.items():
                agreed_amount = assignment_bases[role_name]
                assignment = StaffAssignment.objects.create(
                    event=booking,
                    staff_member=staff_member,
                    role=role_name,
                    agreed_amount=agreed_amount,
                    due_date=booking.event_date + timedelta(days=10),
                    note=f"{role_name.title()} assignment for {booking.client_name}.",
                )
                staff_payment_ratio = Decimal("1.00") if event_spec["payment_plan"] == "paid" else Decimal("0.65")
                if event_spec["payment_plan"] == "overdue":
                    staff_payment_ratio = Decimal("0.45")
                advance_staff = money(agreed_amount * Decimal("0.35"))
                StaffPayment.objects.create(
                    assignment=assignment,
                    amount=advance_staff,
                    payment_date=booking.event_date - timedelta(days=1),
                    payment_method="cash",
                    reference_number=f"STF-A-{assignment.id:05d}",
                    note="Staff advance",
                    paid_by=self.primary_admin,
                    is_advance=True,
                )
                remaining_staff = money(agreed_amount * staff_payment_ratio - advance_staff)
                if remaining_staff > Decimal("0.00"):
                    StaffPayment.objects.create(
                        assignment=assignment,
                        amount=remaining_staff,
                        payment_date=min(today, booking.event_date + timedelta(days=7)),
                        payment_method="bank_transfer",
                        reference_number=f"STF-B-{assignment.id:05d}",
                        note="Staff balance payment",
                        paid_by=self.primary_admin,
                        is_advance=False,
                    )

            expense_values = self.expense_amounts(event_spec["package_name"])
            editing_item = ExpenseItem.objects.create(
                event=booking,
                entry_type="expense",
                category="editing_cost",
                item_name="Premium color grading and retouching",
                vendor_name="In-house Post Team",
                amount=expense_values["editing_cost"],
                incurred_on=booking.event_date + timedelta(days=1),
                due_date=booking.event_date + timedelta(days=14),
                note="Editorial Lightroom and retouching workflow.",
                created_by=self.primary_admin,
            )
            rental_item = ExpenseItem.objects.create(
                event=booking,
                entry_type="rental",
                category="camera_rental",
                item_name="Cinema camera and lens rental",
                vendor_name="Frame House Rentals",
                amount=expense_values["camera_rental"],
                incurred_on=booking.event_date,
                due_date=booking.event_date + timedelta(days=5),
                note="Primary camera body, portrait lens, and backup support kit.",
                created_by=self.primary_admin,
            )

            for item in [editing_item, rental_item]:
                ratio = Decimal("1.00") if event_spec["payment_plan"] == "paid" else Decimal("0.60")
                if event_spec["payment_plan"] == "overdue":
                    ratio = Decimal("0.35")
                payment_amount = money(item.amount * ratio)
                if payment_amount > Decimal("0.00"):
                    ExpensePayment.objects.create(
                        item=item,
                        amount=payment_amount,
                        payment_date=min(today, booking.event_date + timedelta(days=6)),
                        payment_method="bank_transfer",
                        reference_number=f"EXP-{item.id:05d}",
                        note="Seeded expense payment.",
                        paid_by=self.primary_admin,
                    )

    def assignment_amounts(self, package_name: str) -> dict[str, Decimal]:
        if package_name == "Royal":
            return {
                "photographer": money("52000"),
                "videographer": money("42000"),
                "editor": money("26000"),
            }
        if package_name == "Premium":
            return {
                "photographer": money("31000"),
                "videographer": money("25500"),
                "editor": money("17500"),
            }
        return {
            "photographer": money("18500"),
            "videographer": money("14500"),
            "editor": money("10500"),
        }

    def expense_amounts(self, package_name: str) -> dict[str, Decimal]:
        if package_name == "Royal":
            return {"editing_cost": money("18000"), "camera_rental": money("22000")}
        if package_name == "Premium":
            return {"editing_cost": money("12000"), "camera_rental": money("15000")}
        return {"editing_cost": money("7000"), "camera_rental": money("9000")}

    def create_access_records(self) -> None:
        self.log("Granting client event access links...")
        self.access_rows = []
        for event_spec in self.event_specs:
            booking = event_spec["booking"]
            client_user = event_spec["client_user"]
            gallery_access = get_or_create_event_gallery_access(booking)
            client_access = get_or_create_client_event_access(
                client_user,
                booking,
                granted_by=self.primary_admin,
                claimed=True,
            )
            self.access_rows.append(
                {
                    "client_username": client_user.username,
                    "client_email": client_user.email,
                    "event_id": booking.id,
                    "event_type": booking.event_type,
                    "event_date": booking.event_date.isoformat(),
                    "gallery_access_token": gallery_access.access_token,
                    "client_access_code": client_access.access_code,
                    "invitation_token": client_access.invitation_token,
                }
            )

    def create_media_library_entries(self) -> None:
        entries = []
        now = timezone.now()
        for index, photo_entry in enumerate(self.photo_pool[:36]):
            entries.append(
                MediaFile(
                    title=f"Premium Library Photo {index + 1:02d}",
                    file=(Path("demo_seed") / "pool" / "photos" / photo_entry["path"].name).as_posix(),
                    media_type="image",
                    alt_text=photo_entry["title"],
                    is_visible=True,
                    created_at=now - timedelta(days=index),
                    updated_at=now - timedelta(days=index),
                )
            )
        MediaFile.objects.bulk_create(entries, batch_size=BATCH_SIZE)

    def write_exports(self) -> list[str]:
        self.export_dir.mkdir(parents=True, exist_ok=True)
        credentials_csv = self.export_dir / "demo_credentials.csv"
        credentials_json = self.export_dir / "demo_credentials.json"
        access_csv = self.export_dir / "client_event_access.csv"
        summary_json = self.export_dir / "seed_summary.json"

        with credentials_csv.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[
                    "username",
                    "email",
                    "password",
                    "account_type",
                    "role_name",
                    "specialty",
                    "phone",
                    "full_name",
                    "booking_reference",
                    "portal_url",
                ],
            )
            writer.writeheader()
            writer.writerows(self.credentials_rows)

        with credentials_json.open("w", encoding="utf-8") as stream:
            import json

            json.dump(self.credentials_rows, stream, indent=2)

        with access_csv.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[
                    "client_username",
                    "client_email",
                    "event_id",
                    "event_type",
                    "event_date",
                    "gallery_access_token",
                    "client_access_code",
                    "invitation_token",
                ],
            )
            writer.writeheader()
            writer.writerows(self.access_rows)

        with summary_json.open("w", encoding="utf-8") as stream:
            import json

            json.dump(
                {
                    "seed": self.seed,
                    "client_count": User.objects.filter(account_type="client").count(),
                    "staff_count": User.objects.filter(account_type="staff").count(),
                    "admin_count": User.objects.filter(account_type="admin").count(),
                    "event_count": Booking.objects.count(),
                    "photo_count": GalleryAsset.objects.count(),
                    "video_count": VideoItem.objects.count(),
                    "payment_summary_count": EventPaymentSummary.objects.count(),
                    "credentials_csv": credentials_csv.as_posix(),
                    "access_csv": access_csv.as_posix(),
                },
                stream,
                indent=2,
            )

        return [
            credentials_csv.as_posix(),
            credentials_json.as_posix(),
            access_csv.as_posix(),
            summary_json.as_posix(),
        ]
