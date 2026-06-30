"""Knowledge-base ingestion.

Reads the JSON files in data/, flattens each into small, self-contained text
"documents" (one fact per chunk where possible), embeds them with OpenAI, and
stores them in a persistent ChromaDB collection.

Chunking strategy: the hotel KB is highly structured, so we chunk *semantically*
— one room, one amenity, one FAQ, one policy per document — rather than by token
window. Each chunk already reads as a complete statement, which keeps retrieval
precise and avoids splitting a fact across chunks.
"""
from __future__ import annotations

import json
from pathlib import Path

import chromadb

from app.config import DATA_DIR, get_settings
from app.logging_config import get_logger
from app.rag.chroma_ef import ProviderEmbeddingFunction

log = get_logger(__name__)


def _load(name: str) -> dict:
    path = DATA_DIR / name
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _docs_from_hotel_info(d: dict) -> list[tuple[str, str, dict]]:
    out: list[tuple[str, str, dict]] = []
    addr = d["address"]
    c = d["contact"]
    out.append((
        "hotel-address",
        f"{d['name']} is located at {addr['street']}, {addr['city']}, {addr['state']} "
        f"{addr['postal_code']}, {addr['country']}.",
        {"category": "hotel_info"},
    ))
    out.append((
        "hotel-contact",
        f"You can contact {d['name']} at front desk {c['phone']} or reservations "
        f"{c['reservations_phone']}. Email {c['email']} or {c['reservations_email']}. "
        f"Website: {c['website']}.",
        {"category": "hotel_info"},
    ))
    out.append((
        "hotel-overview",
        f"{d['name']} has {d['total_rooms']} rooms across {d['floors']} floors, renovated in "
        f"{d['year_renovated']}. The front desk is open {d['front_desk_hours']}. Staff speak "
        f"{', '.join(d['languages_spoken'])}. Check-in is {d['check_in_time']} and check-out is "
        f"{d['check_out_time']}.",
        {"category": "hotel_info"},
    ))
    out.append((
        "hotel-checkin-times",
        f"Check-in at {d['name']} is {d['check_in_time']}; check-out is {d['check_out_time']}. "
        f"Early check-in: {d['early_check_in']} Late check-out: {d['late_check_out']}",
        {"category": "check_in_out"},
    ))
    out.append((
        "hotel-facilities",
        f"{d['name']} facilities include: {', '.join(d['facilities'])}.",
        {"category": "amenities"},
    ))
    out.append((
        "hotel-services",
        f"{d['name']} guest services include: {', '.join(d['services'])}.",
        {"category": "services"},
    ))
    return out


def _docs_from_rooms(d: dict, pricing: dict) -> list[tuple[str, str, dict]]:
    rate_by_id = {r["room_type_id"]: r for r in pricing["rates"]}
    out: list[tuple[str, str, dict]] = []
    for room in d["room_types"]:
        rate = rate_by_id.get(room["id"], {})
        price = (
            f" Rates: ₹{rate.get('base_nightly')}/night base, "
            f"₹{rate.get('weekend_nightly')} weekends, ₹{rate.get('peak_nightly')} peak."
            if rate else ""
        )
        out.append((
            f"room-{room['id']}",
            f"{room['name']}: {room['description']} Sleeps up to {room['max_occupancy']} "
            f"guests, bed configuration {room['bed']}, {room['size_sqft']} sq ft, "
            f"{room['view']}. Features: {', '.join(room['features'])}.{price}",
            {"category": "rooms", "room_type_id": room["id"]},
        ))
    return out


def _docs_from_pricing(d: dict) -> list[tuple[str, str, dict]]:
    out = [(
        "pricing-notes",
        f"Pricing notes: {d['notes']} Seasons — peak: {d['seasons']['peak']}; "
        f"weekend: {d['seasons']['weekend']}; base: {d['seasons']['base']}.",
        {"category": "rooms"},
    )]
    for disc in d["discounts"]:
        out.append((
            f"discount-{disc['name'].lower().replace(' ', '-')}",
            f"Discount — {disc['name']}: {disc['description']}",
            {"category": "rooms"},
        ))
    return out


def _docs_from_amenities(d: dict) -> list[tuple[str, str, dict]]:
    out = []
    for a in d["amenities"]:
        out.append((
            f"amenity-{a['name'].lower().replace(' ', '-').replace('&', 'and')}",
            f"{a['name']} — location: {a['location']}; hours: {a['hours']}; cost: {a['cost']}. "
            f"{a['notes']}",
            {"category": "amenities"},
        ))
    return out


def _docs_from_restaurant(d: dict) -> list[tuple[str, str, dict]]:
    out = []
    for o in d["outlets"]:
        hours = "; ".join(f"{k}: {v}" for k, v in o["hours"].items())
        menu = "; ".join(f"{m['item']} (₹{m['price']})" for m in o.get("sample_menu", []))
        out.append((
            f"dining-{o['name'].lower().replace(' ', '-')}",
            f"{o['name']} ({o['type']}) — {o['cuisine']}, located {o['location']}. "
            f"Hours: {hours}. Dress code: {o['dress_code']}. Reservations: {o['reservations']}. "
            f"Sample menu: {menu}.",
            {"category": "food"},
        ))
    out.append((
        "dining-dietary",
        f"Dietary options available: {', '.join(d['dietary_options'])}.",
        {"category": "food"},
    ))
    return out


def _docs_from_policies(d: dict) -> list[tuple[str, str, dict]]:
    return [
        (f"policy-{p['topic'].lower().replace(' ', '-')}",
         f"{p['topic']} policy: {p['detail']}",
         {"category": "policies"})
        for p in d["policies"]
    ]


def _docs_from_local(d: dict) -> list[tuple[str, str, dict]]:
    out = []
    for a in d["attractions"]:
        out.append((
            f"local-attraction-{a['name'].lower().replace(' ', '-')}",
            f"Nearby attraction: {a['name']} ({a['distance']}, {a['travel']}). {a['notes']}",
            {"category": "local"},
        ))
    for t in d["transportation"]:
        out.append((
            f"local-transport-{t['mode'].lower().replace(' ', '-')}",
            f"Transportation — {t['mode']}: {t['detail']}",
            {"category": "local"},
        ))
    for r in d["nearby_dining"]:
        out.append((
            f"local-dining-{r['name'].lower().replace(' ', '-').replace(chr(39), '')}",
            f"Nearby dining: {r['name']} — {r['cuisine']}, {r['distance']} away.",
            {"category": "local"},
        ))
    return out


def _docs_from_faq(d: dict) -> list[tuple[str, str, dict]]:
    out = []
    for i, f in enumerate(d["faqs"]):
        out.append((
            f"faq-{i}",
            f"Q: {f['question']} A: {f['answer']}",
            {"category": f.get("category", "faq").lower()},
        ))
    return out


def build_documents() -> list[tuple[str, str, dict]]:
    """Assemble all (id, text, metadata) documents from the data directory."""
    hotel = _load("hotel_info.json")
    rooms = _load("rooms.json")
    pricing = _load("pricing.json")
    amenities = _load("amenities.json")
    restaurant = _load("restaurant.json")
    policies = _load("policies.json")
    local = _load("local_info.json")
    faq = _load("faq.json")

    docs: list[tuple[str, str, dict]] = []
    docs += _docs_from_hotel_info(hotel)
    docs += _docs_from_rooms(rooms, pricing)
    docs += _docs_from_pricing(pricing)
    docs += _docs_from_amenities(amenities)
    docs += _docs_from_restaurant(restaurant)
    docs += _docs_from_policies(policies)
    docs += _docs_from_local(local)
    docs += _docs_from_faq(faq)
    return docs


def ingest(reset: bool = True) -> int:
    """Build / rebuild the Chroma collection. Returns the document count."""
    settings = get_settings()
    Path(settings.chroma_dir).mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=settings.chroma_dir)

    if reset:
        try:
            client.delete_collection(settings.collection_name)
            log.info("Dropped existing collection %s", settings.collection_name)
        except Exception:  # noqa: BLE001 — fine if it didn't exist
            pass

    collection = client.get_or_create_collection(
        name=settings.collection_name,
        embedding_function=ProviderEmbeddingFunction(),
        metadata={"hnsw:space": "cosine"},
    )

    docs = build_documents()
    collection.add(
        ids=[d[0] for d in docs],
        documents=[d[1] for d in docs],
        metadatas=[d[2] for d in docs],
    )
    log.info("Ingested %d documents into %s", len(docs), settings.collection_name)
    return len(docs)
