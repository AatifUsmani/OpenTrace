"""Small fictional multi-platform bundle for the in-app demo."""

from __future__ import annotations

from typing import Any

# Shared, transparent vocabulary used for calculated Relate theme paths. This is
# a fixed alias map, not a learned profile and not derived from benchmark truth.
THEME_ALIASES: dict[str, tuple[str, ...]] = {
    "home_gardening": (
        "gardening",
        "horticulture",
        "houseplants",
        "plant care",
        "herb garden",
        "compost",
    ),
    "film_photography": (
        "film photography",
        "analog camera",
        "35mm film",
        "darkroom",
        "photographic film",
    ),
    "specialty_coffee": (
        "specialty coffee",
        "espresso",
        "pour over",
        "coffee beans",
        "coffee grinder",
    ),
    "urban_cycling": (
        "urban cycling",
        "bike commuting",
        "bicycle commute",
        "cycling lanes",
        "city biking",
    ),
    "tabletop_games": (
        "tabletop games",
        "board games",
        "role playing game",
        "miniature painting",
        "game night",
    ),
    "budget_travel": ("budget travel", "train journey", "hostel", "rail pass", "backpacking"),
    "baking": ("sourdough", "bread baking", "fermentation", "starter culture", "home bakery"),
    "audio_learning": (
        "language learning",
        "spaced repetition",
        "flash cards",
        "pronunciation practice",
    ),
}


def synthetic_demo_records() -> list[dict[str, Any]]:
    """Return deterministic, fictional export-like records with source locators."""
    records: list[dict[str, Any]] = []
    examples = [
        (
            "instagram",
            "saved_post",
            "Balcony herb garden progress",
            "2025-02-14T10:00:00Z",
            "saved_posts.json",
            "record:0",
            "observed_saved_activity",
        ),
        (
            "youtube",
            "watch_history",
            "How to grow herbs indoors",
            "2025-02-18T18:20:00Z",
            "watch-history.json",
            "youtube:event:001",
            "observed_watch_activity",
        ),
        (
            "reddit",
            "public_activity",
            "Houseplant soil and watering advice",
            "2025-03-02T09:10:00Z",
            "activity.json",
            "reddit:event:004",
            "observed_public_activity",
        ),
        (
            "amazon",
            "product_view",
            "Compact indoor herb planter",
            "2025-03-05T16:30:00Z",
            "order-history.json",
            "amazon:event:008",
            "observed_product_view",
        ),
        (
            "instagram",
            "saved_post",
            "Developing a roll in the darkroom",
            "2025-01-21T11:15:00Z",
            "saved_posts.json",
            "record:1",
            "observed_saved_activity",
        ),
        (
            "youtube",
            "watch_history",
            "Analog camera review and sample roll",
            "2025-02-04T20:45:00Z",
            "watch-history.json",
            "youtube:event:012",
            "observed_watch_activity",
        ),
        (
            "reddit",
            "public_activity",
            "Which 35mm film stock do you like?",
            "2025-02-19T13:00:00Z",
            "activity.json",
            "reddit:event:016",
            "observed_public_activity",
        ),
        (
            "amazon",
            "product_view",
            "Analog film storage sleeves",
            "2025-03-08T14:00:00Z",
            "order-history.json",
            "amazon:event:021",
            "observed_product_view",
        ),
        (
            "instagram",
            "saved_post",
            "A quiet pour-over morning",
            "2025-04-04T08:20:00Z",
            "saved_posts.json",
            "record:2",
            "observed_saved_activity",
        ),
        (
            "youtube",
            "watch_history",
            "Espresso grinder comparison",
            "2025-04-07T17:00:00Z",
            "watch-history.json",
            "youtube:event:028",
            "observed_watch_activity",
        ),
        (
            "reddit",
            "public_activity",
            "Favorite independent coffee roasters",
            "2025-04-12T12:30:00Z",
            "activity.json",
            "reddit:event:032",
            "observed_public_activity",
        ),
        (
            "amazon",
            "product_view",
            "Pour-over kettle",
            "2025-04-19T15:40:00Z",
            "order-history.json",
            "amazon:event:037",
            "observed_product_view",
        ),
        (
            "instagram",
            "saved_post",
            "Bike route through downtown",
            "2025-06-11T07:50:00Z",
            "saved_posts.json",
            "record:3",
            "observed_saved_activity",
        ),
        (
            "youtube",
            "watch_history",
            "City bicycle commute setup",
            "2025-06-14T19:00:00Z",
            "watch-history.json",
            "youtube:event:041",
            "observed_watch_activity",
        ),
        (
            "reddit",
            "public_activity",
            "Best bike commute route downtown?",
            "2025-06-17T10:10:00Z",
            "activity.json",
            "reddit:event:046",
            "observed_public_activity",
        ),
        (
            "amazon",
            "product_view",
            "Commuter bicycle repair kit",
            "2025-06-21T12:00:00Z",
            "order-history.json",
            "amazon:event:051",
            "observed_product_view",
        ),
        (
            "demo_profile",
            "ad_category",
            "Gardening and horticulture",
            None,
            "ad-categories.json",
            "category:0",
            "platform_reported",
        ),
        (
            "demo_profile",
            "ad_category",
            "Film photography",
            None,
            "ad-categories.json",
            "category:1",
            "platform_reported",
        ),
        (
            "demo_profile",
            "ad_category",
            "Coffee and espresso",
            None,
            "ad-categories.json",
            "category:2",
            "platform_reported",
        ),
        (
            "demo_profile",
            "ad_category",
            "Cycling and bicycles",
            None,
            "ad-categories.json",
            "category:3",
            "platform_reported",
        ),
        (
            "demo_profile",
            "advertiser",
            "Green Balcony Garden Supply",
            None,
            "advertisers.json",
            "advertiser:0",
            "platform_reported",
        ),
        (
            "demo_profile",
            "advertiser",
            "Analog House Cameras",
            None,
            "advertisers.json",
            "advertiser:1",
            "platform_reported",
        ),
        (
            "demo_profile",
            "advertiser",
            "North Loop Coffee Roasters",
            None,
            "advertisers.json",
            "advertiser:2",
            "platform_reported",
        ),
        (
            "demo_profile",
            "advertiser",
            "City Cycle Workshop",
            None,
            "advertisers.json",
            "advertiser:3",
            "platform_reported",
        ),
        (
            "instagram",
            "saved_post",
            "Untitled",
            "2025-07-02T09:00:00Z",
            "saved_posts.json",
            "record:4",
            "observed_saved_activity",
        ),
        (
            "reddit",
            "public_activity",
            "A game about cycling through the city",
            "2025-07-03T11:00:00Z",
            "activity.json",
            "reddit:event:055",
            "observed_public_activity",
        ),
    ]
    for index, (platform, kind, name, timestamp, source_file, locator, evidence) in enumerate(
        examples
    ):
        records.append(
            {
                "record_id": f"demo-{index:03d}",
                "platform": platform,
                "kind": kind,
                "name": name,
                "occurred_at": timestamp,
                "source_file": source_file,
                "source_locator": locator,
                "evidence_class": evidence,
                "synthetic": True,
            }
        )

    # Expand the walkthrough into a small but believable research corpus rather
    # than a handful of one-off cards. Each generated event has an explicit
    # synthetic source locator, date, and evidence class; no benchmark truth is
    # imported or exposed to the application.
    activity_examples = {
        "home_gardening": {
            "instagram": [
                "Balcony herb garden progress",
                "Plant care notes for a sunny window",
                "Composting kitchen scraps at home",
                "Houseplants that tolerate winter light",
                "Starting basil seeds indoors",
                "Small-space tomato garden update",
            ],
            "youtube": [
                "How to grow herbs indoors",
                "Horticulture basics for beginners",
                "Houseplant care through winter",
                "Composting for apartment gardens",
                "Seed starting in a small greenhouse",
                "Plant care: watering and light",
            ],
            "reddit": [
                "Houseplant soil and watering advice",
                "What survives on a shady balcony?",
                "Seed starting questions for spring",
                "Composting without a backyard",
                "Plant care and pest prevention",
                "Share your herb garden setup",
            ],
            "amazon": [
                "Compact indoor herb planter",
                "Houseplant moisture meter",
                "Seed starting tray set",
                "Balcony garden compost bin",
                "Indoor plant care grow light",
                "Small-space tomato seeds",
            ],
        },
        "film_photography": {
            "instagram": [
                "Developing a roll in the darkroom",
                "35mm film walk around the city",
                "Analog camera from the weekend market",
                "Photographic film contact sheet",
                "Darkroom print experiments",
                "Camera lens test on a cloudy day",
            ],
            "youtube": [
                "Analog camera review and sample roll",
                "35mm film scanning guide",
                "How a darkroom print is made",
                "Photographic film exposure basics",
                "Camera lens comparison for street photos",
                "Developing film at home safely",
            ],
            "reddit": [
                "Which 35mm film stock do you like?",
                "Analog camera repair thread",
                "Sharing darkroom prints",
                "Photographic film scanning workflow",
                "Camera lens recommendations for travel",
                "Darkroom enlarger setup advice",
            ],
            "amazon": [
                "35mm camera strap",
                "Analog film storage sleeves",
                "Darkroom timer",
                "Photographic film canisters",
                "Camera lens cleaning kit",
                "35mm film development tank",
            ],
        },
        "specialty_coffee": {
            "instagram": [
                "A quiet pour-over morning",
                "Dialing in a specialty coffee espresso",
                "Coffee beans from a local roaster",
                "Trying a new coffee grinder setting",
                "Pour over notes from the weekend",
                "Espresso tasting with friends",
            ],
            "youtube": [
                "Espresso grinder comparison",
                "Pour over technique explained",
                "How specialty coffee is roasted",
                "Coffee beans: origin and tasting notes",
                "Coffee grinder burr cleaning guide",
                "Espresso workflow for beginners",
            ],
            "reddit": [
                "Espresso dialing-in troubleshooting",
                "Pour-over recipes and grinders",
                "Favorite independent coffee roasters",
                "Specialty coffee water recipes",
                "Coffee beans for a balanced espresso",
                "Coffee grinder upgrade advice",
            ],
            "amazon": [
                "Hand coffee grinder",
                "Espresso scale",
                "Pour-over kettle",
                "Specialty coffee bean storage jar",
                "Coffee grinder burr brush",
                "Espresso filter basket",
            ],
        },
        "urban_cycling": {
            "instagram": [
                "Bike route through downtown",
                "Commuting by bicycle this week",
                "City biking along the river path",
                "Cycling lanes on my morning route",
                "Bicycle commute in the rain",
                "Urban cycling weekend ride",
            ],
            "youtube": [
                "City bicycle commute setup",
                "Cycling lane safety discussion",
                "Fixing a commuter bike",
                "Urban cycling route planning",
                "Bicycle commute maintenance basics",
                "City biking lights and visibility",
            ],
            "reddit": [
                "Best bike commute route downtown?",
                "City cycling infrastructure discussion",
                "Bicycle repair stand recommendations",
                "Urban cycling in winter tips",
                "Cycling lanes and local route map",
                "Bicycle commute pannier advice",
            ],
            "amazon": [
                "City bike lights",
                "Commuter bicycle repair kit",
                "Reflective cycling jacket",
                "Urban cycling helmet mirror",
                "Bicycle commute rain cover",
                "City biking handlebar bag",
            ],
        },
        "tabletop_games": {
            "instagram": [
                "Our weekend tabletop campaign",
                "Painting miniatures at the table",
                "A new board game night",
                "Role playing game character sketch",
                "Tabletop games with friends",
                "Miniature painting color test",
            ],
            "youtube": [
                "Role playing game campaign recap",
                "Board game design review",
                "Painting tabletop miniatures",
                "Tabletop games for a small group",
                "Role playing game world building",
                "Board game night recommendations",
            ],
            "reddit": [
                "Looking for a role playing group",
                "Tabletop campaign ideas",
                "Board game recommendations",
                "Miniature painting technique thread",
                "Role playing game session planning",
                "Tabletop games rules question",
            ],
            "amazon": [
                "Board game organizer",
                "Miniature painting brushes",
                "Role playing dice set",
                "Tabletop campaign notebook",
                "Board game card sleeves",
                "Miniature painting starter paints",
            ],
        },
        "budget_travel": {
            "instagram": [
                "Planning a low-cost train trip",
                "Hostel notes from the coast",
                "Backpacking with one small bag",
                "Rail pass itinerary for spring",
                "Budget travel packing list",
                "Train journey through the mountains",
            ],
            "youtube": [
                "Cheap rail travel across Europe",
                "A practical hostel guide",
                "Backpacking route on a budget",
                "Budget travel with overnight trains",
                "Rail pass comparison and tips",
                "Hostel travel essentials",
            ],
            "reddit": [
                "Train travel on a tight budget",
                "Hostel etiquette questions",
                "Backpacking packing list",
                "Budget travel route suggestions",
                "Rail pass experience report",
                "Affordable hostel recommendations",
            ],
            "amazon": [
                "Lightweight hostel travel lock",
                "Rail journey packing cubes",
                "Budget backpack rain cover",
                "Backpacking travel towel",
                "Hostel sleep mask and earplugs",
                "Budget travel first aid pouch",
            ],
        },
        "baking": {
            "instagram": [
                "Sourdough starter day twelve",
                "Fresh bread from the home oven",
                "Learning a slower fermentation",
                "Bread baking weekend recipe",
                "Starter culture feeding notes",
                "Home bakery cinnamon rolls",
            ],
            "youtube": [
                "Sourdough fermentation explained",
                "Bread baking for beginners",
                "Maintaining a starter culture",
                "Home bakery loaf shaping guide",
                "Fermentation timing for sourdough",
                "Bread recipe with a crisp crust",
            ],
            "reddit": [
                "Sourdough starter troubleshooting",
                "Bread baking recipe discussion",
                "Fermentation timing questions",
                "Starter culture smells unusual",
                "Home bakery oven temperature advice",
                "Sourdough crumb feedback thread",
            ],
            "amazon": [
                "Sourdough proofing basket",
                "Bread baking lame",
                "Fermentation jar",
                "Starter culture thermometer",
                "Home bakery dough scraper",
                "Bread recipe scale and bowl",
            ],
        },
        "audio_learning": {
            "instagram": [
                "Practicing new words on the train",
                "Daily language exchange notes",
                "A tiny vocabulary study routine",
                "Pronunciation practice after work",
                "Flash cards for a new language",
                "Spaced repetition study check-in",
            ],
            "youtube": [
                "Spaced repetition language routine",
                "Pronunciation practice lesson",
                "Flash cards that actually help",
                "Language learning listening exercise",
                "Vocabulary study with short audio",
                "Language exchange conversation tips",
            ],
            "reddit": [
                "Language exchange partners wanted",
                "Spaced repetition app discussion",
                "Pronunciation practice tips",
                "Flash cards for vocabulary study",
                "Audio learning routines that stick",
                "Language learning listening resources",
            ],
            "amazon": [
                "Language vocabulary cards",
                "Pronunciation practice headset",
                "Study timer",
                "Audio learning earbuds",
                "Flash cards storage box",
                "Language exchange pocket notebook",
            ],
        },
    }
    platforms = ("instagram", "youtube", "reddit", "amazon")
    platform_files = {
        "instagram": "saved_posts.json",
        "youtube": "watch-history.json",
        "reddit": "activity.json",
        "amazon": "order-history.json",
    }
    platform_kinds = {
        "instagram": ("saved_post", "observed_saved_activity"),
        "youtube": ("watch_history", "observed_watch_activity"),
        "reddit": ("public_activity", "observed_public_activity"),
        "amazon": ("product_view", "observed_product_view"),
    }
    next_id = len(records)
    for theme_index, (theme, platform_titles) in enumerate(activity_examples.items()):
        for platform_index, platform in enumerate(platforms):
            kind, evidence = platform_kinds[platform]
            for entry_index, title in enumerate(platform_titles[platform]):
                next_id += 1
                # Spread activity over months with a modest later-year rise for
                # cycling and early-year concentration for photography.
                month = ((entry_index * 2 + theme_index + platform_index) % 12) + 1
                if theme == "film_photography":
                    month = (entry_index + platform_index) % 5 + 1
                elif theme == "urban_cycling":
                    month = (entry_index + platform_index) % 6 + 7
                day = 3 + (entry_index * 4 + platform_index) % 24
                timestamp = f"2025-{month:02d}-{day:02d}T{8 + entry_index % 12:02d}:15:00Z"
                if platform == "amazon" and entry_index in {2, 5}:
                    kind = "purchase"
                    evidence = "observed_purchase"
                else:
                    kind, evidence = platform_kinds[platform]
                records.append(
                    {
                        "record_id": f"demo-{next_id:03d}",
                        "platform": platform,
                        "kind": kind,
                        "name": title,
                        "occurred_at": timestamp,
                        "source_file": platform_files[platform],
                        "source_locator": f"{platform}:event:{next_id:03d}",
                        "evidence_class": evidence,
                        "synthetic": True,
                    }
                )

    profile_names = {
        "home_gardening": (
            "Gardening and horticulture",
            "Green Balcony Garden Supply",
            "Urban Sprout Nursery",
        ),
        "film_photography": ("Film photography", "Analog House Cameras", "Silver Grain Film Lab"),
        "specialty_coffee": (
            "Coffee and espresso",
            "North Loop Coffee Roasters",
            "Bright Cup Coffee Gear",
        ),
        "urban_cycling": ("Cycling and bicycles", "City Cycle Workshop", "River Path Bikes"),
        "tabletop_games": (
            "Board games and tabletop games",
            "Lantern Tabletop Shop",
            "Miniature Forge Games",
        ),
        "budget_travel": (
            "Budget travel and rail journeys",
            "Open Track Rail Passes",
            "Hostel Compass Travel",
        ),
        "baking": (
            "Bread baking and sourdough",
            "Daily Crust Baking Supply",
            "Starter Culture Kitchen",
        ),
        "audio_learning": (
            "Language learning and audio study",
            "Wordway Language Tools",
            "Clear Sound Learning",
        ),
    }
    category_locator_index = 4
    advertiser_locator_index = 4
    for theme, names in profile_names.items():
        for name_index, name in enumerate(names):
            next_id += 1
            kind = "ad_category" if name_index == 0 else "advertiser"
            source_file = "ad-categories.json" if kind == "ad_category" else "advertisers.json"
            if kind == "ad_category":
                source_prefix = "category"
                locator_index = category_locator_index
                category_locator_index += 1
            else:
                source_prefix = "advertiser"
                locator_index = advertiser_locator_index
                advertiser_locator_index += 1
            records.append(
                {
                    "record_id": f"demo-{next_id:03d}",
                    "platform": "demo_profile",
                    "kind": kind,
                    "name": name,
                    "occurred_at": None,
                    "source_file": source_file,
                    "source_locator": f"{source_prefix}:{locator_index}",
                    "evidence_class": "platform_reported",
                    "synthetic": True,
                }
            )
    return records
