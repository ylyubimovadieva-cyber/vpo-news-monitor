"""Повтори: та сама подія з інших джерел через день не стає новою чернеткою."""
from vpo_news import dedupe, pipeline
from vpo_news.util import iso, utcnow

OLD = ("ПОВЕРНЕННЯ – право на приналежність\n\nЗ тимчасово окупованих територій повернулися ще 23 українці, "
       "серед них маломобільні й тяжкохворі. За словами Уповноваженого, тим, хто не має де жити, підбирають житло.\n\n"
       "Джерело: https://hromadske.ua/suspilstvo/1-23")


class DupClassifier:
    """Як справжня модель: якщо серед недавніх дописів є та сама подія – повертає її номер."""

    def __init__(self):
        self.recent_seen = []

    def classify(self, rep, others, body_range, recent=()):
        self.recent_seen = [d["id"] for d in recent]
        dup = next((d["id"] for d in recent if "23" in d["text"] and "23" in rep["title"]), 0)
        lo, _ = body_range
        return {"relevant": True, "pillar": "POVERNENNIA", "secondary_pillar": "NONE", "same_event_urls": [],
                "is_rumor_or_unconfirmed": False, "verified": True,
                "verification_basis": {"type": "primary", "urls": [rep["url"]]}, "deadline": "",
                "summary_uk": "Текст. " * (lo // 7 + 2), "duplicate_of": dup, "international": False, "summary_en": "",
                "confidence": 0.9, "reason": "тест"}

    def review_image(self, *a):
        return {"usable": False, "identifiable_faces": False, "personal_data": False, "third_party_copyright": False,
                "graphic_content": False, "reason": "тест"}


def _item(db, url, title):
    now = iso(utcnow())
    iid = db.insert_item(url=url, url_norm=url, title=title, title_key=dedupe.title_key(title), source_name="Омбудсман",
                         domain="ombudsman.gov.ua", kind="primary", owner="ombudsman", published_at=now,
                         summary=title, body=title, status="waiting")
    db.set_item_cluster(iid, iid)
    return iid


def test_same_event_from_other_source_is_not_drafted_again(cfg, db):
    old_item = _item(db, "https://hromadske.ua/suspilstvo/1-23", "З ТОТ повернулися ще 23 українці")
    db.set_item_status(old_item, "drafted")
    old = db.insert_draft(cluster_id=old_item, item_id=old_item, pillar="POVERNENNIA", text=OLD,
                          source_url="https://hromadske.ua/suspilstvo/1-23", verification_basis={"type": "two_media"},
                          confidence=0.9, warnings=[], status="published", created_at=iso(utcnow()))
    new_item = _item(db, "https://ombudsman.gov.ua/news/23", "З тимчасово окупованих територій повернули ще 23 людей")
    clf = DupClassifier()
    stats = pipeline.process_clusters(cfg, db, clf)
    assert old in clf.recent_seen                       # модель бачила недавній допис
    assert stats["duplicates"] == 1 and stats["drafts"] == 0
    row = db.query("SELECT status, reason FROM items WHERE id=?", (new_item,))[0]
    assert row["status"] == "duplicate" and row["reason"] == f"повтор допису №{old}"


def test_unrelated_news_still_drafted(cfg, db):
    _item(db, "https://ombudsman.gov.ua/news/x", "Уповноважений провів прийом громадян щодо виплат")
    stats = pipeline.process_clusters(cfg, db, DupClassifier())
    assert stats["duplicates"] == 0
