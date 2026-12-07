"""Fill the dev database with realistic sample listings.

    python manage.py seed_listings            # 48 listings
    python manage.py seed_listings --count 100
    python manage.py seed_listings --reset    # delete earlier seed data first

Seed owners use phones +917000000001 onwards, so --reset removes only them
and their listings.
"""

import random
from datetime import timedelta

from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.listings.models import Amenity, Listing, Preference, SafetyFeature

SEED_PHONE_PREFIX = "+9170000000"

OWNER_NAMES = [
    "Anil Sharma", "Priya Nair", "Rahul Verma", "Sneha Kulkarni",
    "Imran Shaikh", "Kavya Reddy", "Vikram Singh", "Meera Iyer",
]  # fmt: skip

# city -> (pincode prefix, rent per bedroom, [(locality, lat, lng), ...])
CITIES = {
    "Bengaluru": ("560", 14000, [
        ("Koramangala", 12.9352, 77.6245), ("Indiranagar", 12.9784, 77.6408),
        ("HSR Layout", 12.9116, 77.6474), ("Whitefield", 12.9698, 77.7500),
        ("Jayanagar", 12.9308, 77.5838), ("Electronic City", 12.8399, 77.6770),
    ]),
    "Mumbai": ("400", 26000, [
        ("Andheri West", 19.1364, 72.8296), ("Powai", 19.1176, 72.9060),
        ("Bandra West", 19.0596, 72.8295), ("Malad West", 19.1874, 72.8484),
        ("Thane West", 19.2183, 72.9781),
    ]),
    "Pune": ("411", 11000, [
        ("Baner", 18.5590, 73.7868), ("Kothrud", 18.5074, 73.8077),
        ("Viman Nagar", 18.5679, 73.9143), ("Hinjewadi", 18.5913, 73.7389),
    ]),
    "Hyderabad": ("500", 12000, [
        ("Gachibowli", 17.4401, 78.3489), ("Madhapur", 17.4483, 78.3915),
        ("Kondapur", 17.4622, 78.3568), ("Banjara Hills", 17.4156, 78.4347),
    ]),
    "Delhi": ("110", 18000, [
        ("Saket", 28.5245, 77.2066), ("Lajpat Nagar", 28.5677, 77.2433),
        ("Dwarka", 28.5921, 77.0460), ("Mayur Vihar", 28.6077, 77.2953),
    ]),
    "Gurugram": ("122", 17000, [
        ("DLF Phase 3", 28.4925, 77.0930), ("Sohna Road", 28.4089, 77.0418),
        ("Golf Course Road", 28.4503, 77.0997),
    ]),
}  # fmt: skip

DESCRIPTIONS = [
    (
        "Bright, airy flat with cross ventilation and a balcony facing the park. "
        "Walking distance to the metro, supermarkets and schools."
    ),
    (
        "Well-maintained home in a quiet lane. Modular kitchen, wardrobes in every "
        "bedroom and covered parking. Owner lives nearby and responds quickly."
    ),
    (
        "Recently repainted with new fittings in the bathrooms. Close to tech parks "
        "with easy cab and bus access. Society has a friendly residents' group."
    ),
    (
        "Corner unit with lots of natural light. Piped gas, RO water and a utility "
        "area for a washing machine. Ideal for a long-term stay."
    ),
    (
        "Spacious layout in a calm neighbourhood with good restaurants and a "
        "hospital within 2 km. Society allows home deliveries round the clock."
    ),
]

PREFERENCE_SETS = [
    [Preference.FAMILIES],
    [Preference.FAMILIES, Preference.COUPLES],
    [Preference.FAMILIES, Preference.COUPLES, Preference.BACHELORS],
    [Preference.BACHELORS, Preference.STUDENTS],
    [Preference.WOMEN_ONLY],
    [Preference.COUPLES, Preference.PETS],
    [Preference.FAMILIES, Preference.COUPLES, Preference.BACHELORS, Preference.PETS],
]


class Command(BaseCommand):
    help = "Create sample owners and listings for local development."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=48)
        parser.add_argument(
            "--reset", action="store_true", help="Delete earlier seed data first."
        )
        parser.add_argument("--seed", type=int, default=42, help="Random seed.")

    @transaction.atomic
    def handle(self, *args, count, reset, seed, **options):
        if not settings.DEBUG:
            raise CommandError("seed_listings only runs with DEBUG on.")
        rng = random.Random(seed)

        if reset:
            seeded = User.objects.filter(phone__startswith=SEED_PHONE_PREFIX)
            deleted, _ = Listing.objects.filter(owner__in=seeded).delete()
            seeded.delete()
            self.stdout.write(f"Deleted {deleted} seed listings.")

        owners = [
            User.objects.get_or_create(
                phone=f"{SEED_PHONE_PREFIX}{i + 1:02d}",
                defaults={"name": name, "role": User.Role.OWNER},
            )[0]
            for i, name in enumerate(OWNER_NAMES)
        ]

        listings = [self._make_listing(rng, rng.choice(owners)) for _ in range(count)]
        Listing.objects.bulk_create(listings)
        live = sum(1 for listing in listings if listing.status == Listing.Status.LIVE)
        self.stdout.write(
            self.style.SUCCESS(f"Created {len(listings)} listings ({live} live).")
        )

    def _make_listing(self, rng, owner):
        city = rng.choice(list(CITIES))
        pin_prefix, rent_per_bed, localities = CITIES[city]
        locality, lat, lng = rng.choice(localities)

        property_type = rng.choices(
            list(Listing.PropertyType), weights=[70, 12, 6, 12]
        )[0]
        bedrooms = (
            1
            if property_type == Listing.PropertyType.STUDIO
            else rng.choice([1, 2, 2, 3, 3, 4])
        )
        furnishing = rng.choice(list(Listing.Furnishing))
        furnishing_bump = {"unfurnished": 0.9, "semi": 1.0, "full": 1.2}[furnishing]
        rent = round(
            rent_per_bed * bedrooms * furnishing_bump * rng.uniform(0.85, 1.25), -3
        )
        total_floors = (
            rng.randint(4, 22) if property_type == "apartment" else rng.randint(1, 3)
        )

        if property_type == Listing.PropertyType.STUDIO:
            title = f"{furnishing.label} studio in {locality}"
        else:
            title = f"{bedrooms} BHK {furnishing.label.lower()} {property_type.label.lower()} in {locality}"

        status = rng.choices(
            [Listing.Status.LIVE, Listing.Status.IN_REVIEW, Listing.Status.DRAFT],
            weights=[85, 10, 5],
        )[0]
        now = timezone.now()
        return Listing(
            owner=owner,
            status=status,
            verified_at=now - timedelta(days=rng.randint(0, 20))
            if status == Listing.Status.LIVE and rng.random() < 0.7
            else None,
            title=title,
            description=rng.choice(DESCRIPTIONS),
            property_type=property_type,
            bedrooms=bedrooms,
            bathrooms=max(1, bedrooms - rng.choice([0, 0, 1])),
            area_sqft=int(bedrooms * rng.uniform(450, 650) + 150),
            furnishing=furnishing,
            floor=rng.randint(0, total_floors),
            total_floors=total_floors,
            rent=int(rent),
            deposit=int(rent * rng.choice([2, 3, 3, 6, 10])),
            maintenance=rng.choice([0, 1500, 2500, 3500, 5000]),
            available_from=(now + timedelta(days=rng.randint(0, 45))).date(),
            address_line=f"Flat {rng.randint(101, 1204)}, {locality}",
            locality=locality,
            city=city,
            pincode=f"{pin_prefix}{rng.randint(1, 99):03d}",
            # Spread flats up to ~1.5 km around the locality centre.
            location=Point(
                lng + rng.uniform(-0.014, 0.014),
                lat + rng.uniform(-0.014, 0.014),
                srid=4326,
            ),
            preferences=rng.choice(PREFERENCE_SETS),
            safety_features=rng.sample(SafetyFeature.values, k=rng.randint(1, 4)),
            amenities=rng.sample(Amenity.values, k=rng.randint(2, 6)),
        )
