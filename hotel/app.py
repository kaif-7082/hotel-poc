from datetime import datetime
from typing import List, Dict, Any
import sqlite3
from pathlib import Path
import csv

from flask import Flask, jsonify, request, render_template


DB_PATH = Path("hotel_reviews.db")
REVIEWS_FILE = Path("reviews.csv")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT NOT NULL,
                rating REAL NOT NULL,
                text TEXT NOT NULL,
                sentiment TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def fake_ai_extract_reviews(raw_text: str, platform: str) -> List[Dict[str, Any]]:
    """
    Very simple 'AI-like' extractor.
    In a real app you would call an external AI API here.
    For this project we split by newline and create one review per non-empty line.
    Sentiment is also decided by simple keyword rules.
    """
    reviews: List[Dict[str, Any]] = []
    for line in raw_text.splitlines():
        text = line.strip()
        if not text:
            continue

        lowered = text.lower()
        if any(word in lowered for word in ["excellent", "great", "amazing", "wonderful", "perfect"]):
            sentiment = "positive"
            rating = 5.0
        elif any(word in lowered for word in ["bad", "terrible", "dirty", "rude", "worst"]):
            sentiment = "negative"
            rating = 2.0
        else:
            sentiment = "neutral"
            rating = 3.0

        reviews.append(
            {
                "platform": platform,
                "rating": rating,
                "text": text,
                "sentiment": sentiment,
                "created_at": datetime.utcnow(),
            }
        )
    return reviews


def seed_sample_reviews() -> None:
    """
    Insert reviews into the database if the table is empty.

    Priority:
    1. If a 'reviews.csv' file exists, load REAL reviews from there.
       Expected columns: platform,text
       Rating & sentiment are computed by fake_ai_extract_reviews.
    2. Otherwise, fall back to built-in demo reviews.
    """
    conn = get_connection()
    try:
        cur = conn.execute("SELECT COUNT(*) AS c FROM reviews")
        row = cur.fetchone()
        if row and row["c"] > 0:
            return

        # 1) Try to load REAL reviews from reviews.csv if it exists
        if REVIEWS_FILE.exists():
            with REVIEWS_FILE.open("r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for r in reader:
                    platform = (r.get("platform") or "").strip() or "Unknown"
                    text = (r.get("text") or "").strip()
                    if not text:
                        continue
                    extracted = fake_ai_extract_reviews(text, platform)
                    for item in extracted:
                        conn.execute(
                            """
                            INSERT INTO reviews (platform, rating, text, sentiment, created_at)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            (
                                item["platform"],
                                item["rating"],
                                item["text"],
                                item["sentiment"],
                                item["created_at"].isoformat(timespec="seconds"),
                            ),
                        )
        else:
            # 2) Fallback to built-in demo reviews
            raw_google = """
            Excellent stay at Sunrise Beach Hotel, the staff were very friendly and helpful.
            Room at Sunrise Beach Hotel was clean but breakfast was average.
            Location of Sunrise Beach Hotel is great but the street outside is a bit noisy.
            """

            raw_booking = """
            The room at Sunrise Beach Hotel was dirty and the bathroom smelled bad.
            Amazing view from the balcony of Sunrise Beach Hotel, we loved it.
            Check-in at Sunrise Beach Hotel was slow but the receptionist was polite.
            """

            raw_tripadvisor = """
            Wonderful stay at Sunrise Beach Hotel, perfect for a weekend getaway.
            Worst experience ever at Sunrise Beach Hotel, the air conditioning did not work.
            Food at Sunrise Beach Hotel was okay, nothing special.
            """

            all_raw = [
                (raw_google, "Google"),
                (raw_booking, "Booking.com"),
                (raw_tripadvisor, "Tripadvisor"),
            ]

            for raw_text, platform in all_raw:
                extracted = fake_ai_extract_reviews(raw_text, platform)
                for item in extracted:
                    conn.execute(
                        """
                        INSERT INTO reviews (platform, rating, text, sentiment, created_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            item["platform"],
                            item["rating"],
                            item["text"],
                            item["sentiment"],
                            item["created_at"].isoformat(timespec="seconds"),
                        ),
                    )

        conn.commit()
    finally:
        conn.close()


app = Flask(__name__)
init_db()
seed_sample_reviews()


@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/reviews")
def get_reviews():
    """
    Return all reviews with optional filters:
    - platform
    - sentiment
    """
    platform = request.args.get("platform")
    sentiment = request.args.get("sentiment")

    conn = get_connection()
    try:
        sql = "SELECT id, platform, rating, text, sentiment, created_at FROM reviews WHERE 1=1"
        params: list[Any] = []

        if platform:
            sql += " AND platform = ?"
            params.append(platform)
        if sentiment:
            sql += " AND sentiment = ?"
            params.append(sentiment)

        sql += " ORDER BY datetime(created_at) DESC"

        cur = conn.execute(sql, params)
        rows = cur.fetchall()

        data = [
            {
                "id": row["id"],
                "platform": row["platform"],
                "rating": float(row["rating"]),
                "text": row["text"],
                "sentiment": row["sentiment"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
        return jsonify(data)
    finally:
        conn.close()


@app.get("/api/summary")
def get_summary():
    """Return simple KPIs for the dashboard."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT platform, rating, sentiment FROM reviews"
        )
        rows = cur.fetchall()
        if not rows:
            return jsonify(
                {
                    "total_reviews": 0,
                    "average_rating": 0,
                    "by_sentiment": {},
                    "by_platform": {},
                    "ai_insights": "No reviews available yet.",
                }
            )

        total = len(rows)
        avg_rating = sum(float(r["rating"]) for r in rows) / total

        by_sentiment: Dict[str, int] = {}
        by_platform: Dict[str, int] = {}
        for r in rows:
            sentiment = r["sentiment"]
            platform = r["platform"]
            by_sentiment[sentiment] = by_sentiment.get(sentiment, 0) + 1
            by_platform[platform] = by_platform.get(platform, 0) + 1

        positive = by_sentiment.get("positive", 0)
        negative = by_sentiment.get("negative", 0)

        if negative > positive:
            insight = "Guests report more negative experiences overall. Focus on resolving frequent complaints quickly."
        elif positive > negative and negative == 0:
            insight = "Guests are very satisfied overall. Keep up the good work and maintain service quality."
        elif positive > negative:
            insight = "Most guests are happy, but there are some recurring issues that need attention."
        else:
            insight = "Feedback is mixed. Investigate both positive and negative themes to improve the stay."

        return jsonify(
            {
                "total_reviews": total,
                "average_rating": round(avg_rating, 2),
                "by_sentiment": by_sentiment,
                "by_platform": by_platform,
                "ai_insights": insight,
            }
        )
    finally:
        conn.close()


if __name__ == "__main__":
    app.run(debug=True)

