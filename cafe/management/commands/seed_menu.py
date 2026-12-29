from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from cafe.models import MenuItem, SpecialOffer, today_in_ist

SAMPLE_ITEMS = [
    {
        "name": "South Indian Filter Coffee",
        "category": "coffee",
        "diet_type": "veg",
        "price": Decimal("95.00"),
        "serving_size": "180 ml (Tumbler & Dabara)",
        "calories": 110,
        "prep_time_minutes": 5,
        "spice_level": "none",
        "description": (
            "Slow-dripped Kumbakonam-style chicory coffee decoction frothed "
            "high with creamy farm milk and served piping hot."
        ),
        "is_featured": True,
        "seed_image": "filter-coffee.jpg",
    },
    {
        "name": "Artisan Velvet Cappuccino",
        "category": "coffee",
        "diet_type": "veg",
        "price": Decimal("185.00"),
        "serving_size": "240 ml",
        "calories": 135,
        "prep_time_minutes": 6,
        "spice_level": "none",
        "description": (
            "Double-shot Chikmagalur Arabica espresso crowned with silky "
            "micro-foamed milk and hand-poured rosette art."
        ),
        "is_featured": True,
        "seed_image": "cappuccino.jpg",
    },
    {
        "name": "Cardamom Masala Chai",
        "category": "tea",
        "diet_type": "veg",
        "price": Decimal("85.00"),
        "serving_size": "200 ml",
        "calories": 95,
        "prep_time_minutes": 7,
        "spice_level": "mild",
        "description": (
            "Assam CTC tea simmered with crushed green cardamom, fresh ginger, "
            "cinnamon bark, and clove for an aromatic hug in a glass."
        ),
        "is_featured": True,
        "seed_image": "masala-chai.jpg",
    },
    {
        "name": "Salted Caramel Cold Brew",
        "category": "cold_drinks",
        "diet_type": "veg",
        "price": Decimal("220.00"),
        "serving_size": "320 ml",
        "calories": 190,
        "prep_time_minutes": 4,
        "spice_level": "none",
        "description": (
            "18-hour cold-steeped single-origin brew poured over crystal ice "
            "with house-made salted caramel swirl and chilled cream."
        ),
        "is_featured": False,
        "seed_image": "cold-brew.png",
    },
    {
        "name": "Strawberry Mint Mojito",
        "category": "cold_drinks",
        "diet_type": "vegan",
        "price": Decimal("165.00"),
        "serving_size": "350 ml",
        "calories": 120,
        "prep_time_minutes": 4,
        "spice_level": "none",
        "description": (
            "Crushed garden mint, juicy muddled strawberries, fresh lime, "
            "and sparkling soda served ice-cold."
        ),
        "is_featured": False,
        "seed_image": "berry-mojito.png",
    },
    {
        "name": "Sourdough Avocado Toast",
        "category": "breakfast",
        "diet_type": "veg",
        "price": Decimal("295.00"),
        "serving_size": "2 Slices",
        "calories": 380,
        "prep_time_minutes": 12,
        "spice_level": "mild",
        "description": (
            "Country sourdough toasted golden and layered with whipped lemon "
            "avocado, poached farm egg, sesame crunch, and chili flakes."
        ),
        "is_featured": True,
        "seed_image": "avocado-toast.jpg",
    },
    {
        "name": "Truffle Mushroom Croissant",
        "category": "breakfast",
        "diet_type": "veg",
        "price": Decimal("260.00"),
        "serving_size": "1 Stuffed Croissant",
        "calories": 420,
        "prep_time_minutes": 10,
        "spice_level": "none",
        "description": (
            "Flaky laminated butter croissant filled with roasted cremini "
            "mushrooms, thyme cream, and aged cheddar."
        ),
        "is_featured": False,
        "seed_image": "truffle-croissant.png",
    },
    {
        "name": "Smoked Paneer Tikka Panini",
        "category": "lunch",
        "diet_type": "veg",
        "price": Decimal("280.00"),
        "serving_size": "1 Full Panini (2 halves)",
        "calories": 490,
        "prep_time_minutes": 14,
        "spice_level": "medium",
        "description": (
            "Char-grilled tandoori paneer, roasted bell peppers, melted "
            "mozzarella, and mint mayo pressed crisp in herb ciabatta."
        ),
        "is_featured": True,
        "seed_image": "paneer-panini.jpg",
    },
    {
        "name": "Grilled Chicken Club Sandwich",
        "category": "lunch",
        "diet_type": "non_veg",
        "price": Decimal("340.00"),
        "serving_size": "Triple Decker + Fries",
        "calories": 610,
        "prep_time_minutes": 15,
        "spice_level": "mild",
        "description": (
            "Herb-roasted chicken breast, crisp lettuce, vine tomatoes, and "
            "smoky garlic aioli stacked on toasted brioche with seasoned fries."
        ),
        "is_featured": False,
        "seed_image": "chicken-club.png",
    },
    {
        "name": "Peri-Peri Rosemary Fries",
        "category": "snacks",
        "diet_type": "vegan",
        "price": Decimal("160.00"),
        "serving_size": "1 Sharing Bowl (220 g)",
        "calories": 340,
        "prep_time_minutes": 10,
        "spice_level": "hot",
        "description": (
            "Double-fried crispy potato fries tossed in fiery house peri-peri "
            "spice blend and fresh rosemary with dip on the side."
        ),
        "is_featured": False,
        "seed_image": "peri-peri-fries.png",
    },
    {
        "name": "Dark Chocolate Fudge Cake",
        "category": "desserts",
        "diet_type": "veg",
        "price": Decimal("230.00"),
        "serving_size": "1 Generous Slice",
        "calories": 440,
        "prep_time_minutes": 5,
        "spice_level": "none",
        "description": (
            "Rich 70% dark chocolate sponge layered with warm velvety ganache, "
            "cocoa dust, and fresh raspberry garnish."
        ),
        "is_featured": False,
        "seed_image": "chocolate-cake.png",
    },
    {
        "name": "Classic Espresso Tiramisu",
        "category": "desserts",
        "diet_type": "veg",
        "price": Decimal("255.00"),
        "serving_size": "1 Layered Slice",
        "calories": 395,
        "prep_time_minutes": 5,
        "spice_level": "none",
        "description": (
            "Espresso-soaked savoiardi biscuits folded with whipped mascarpone "
            "cream and finished with bittersweet Dutch cocoa."
        ),
        "is_featured": False,
        "seed_image": "tiramisu.png",
    },
]


class Command(BaseCommand):
    help = "Seed Brew & Bite with 12 sample menu items (INR) and today's specials."

    def handle(self, *args, **options):
        seed_dir = Path(settings.BASE_DIR) / "static" / "images" / "menu"
        created_count = 0
        updated_count = 0

        for data in SAMPLE_ITEMS:
            seed_image_name = data["seed_image"]
            fields = {k: v for k, v in data.items() if k != "seed_image"}
            item, created = MenuItem.objects.get_or_create(
                name=fields["name"],
                defaults=fields,
            )

            # Attach image from static/images/menu/ if present and not yet uploaded
            img_path = seed_dir / seed_image_name
            if not item.image and img_path.exists():
                with img_path.open("rb") as fh:
                    item.image.save(seed_image_name, File(fh), save=True)

            if created:
                created_count += 1
            else:
                updated_count += 1

        # Seed Today's Special Offer (Extra A)
        today = today_in_ist()
        chai_item = MenuItem.objects.filter(name="Cardamom Masala Chai").first()
        cold_brew_item = MenuItem.objects.filter(name="Salted Caramel Cold Brew").first()

        SpecialOffer.objects.get_or_create(
            title="Morning Brew Combo — Rs. 40 Off",
            valid_on=today,
            defaults={
                "description": (
                    "Start your day right! Pair our Cardamom Masala Chai or South "
                    "Indian Filter Coffee with any breakfast item before 11:30 AM."
                ),
                "menu_item": chai_item,
                "is_active": True,
            },
        )
        SpecialOffer.objects.get_or_create(
            title="Afternoon Chill — Free Upgrade on Cold Brew",
            valid_on=today,
            defaults={
                "description": (
                    "Beat the heat with a complimentary tall upgrade on Salted "
                    "Caramel Cold Brew between 2:00 PM and 5:00 PM today."
                ),
                "menu_item": cold_brew_item,
                "is_active": True,
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {created_count} menu items created, "
                f"{updated_count} already existed, and today's specials ensured for {today}."
            )
        )
