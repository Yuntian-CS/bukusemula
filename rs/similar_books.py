import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from books.models import Book


def clean_text(text) -> str:
    if not text:
        return ""
    #lower case
    text = text.lower()
    #remove spaces
    text = re.sub(r"[^\w\s]|_", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def make_tag(prefix: str, value) -> str:
    """Turn 'John Doe' into a single exact token 'author_john_doe'."""
    cleaned = clean_text(value)
    return f"{prefix}_{cleaned.replace(' ', '_')}" if cleaned else ""


def build_book_document(title, author, category, description) -> str:
    title_clean = clean_text(title)
    cat_clean = clean_text(category)
    desc_clean = clean_text(description)
    author_tag = make_tag("author", author)

    parts = [
            cat_clean, cat_clean, cat_clean,  # highest weight: same category/subject
            author_tag, author_tag,           # strong boost for exact same author
            title_clean, title_clean,         # strong title keyword overlap
            desc_clean,                       # supporting context
            ]
    return " ".join(p for p in parts if p)


def recommendSimilarBooks(
        target_book: Book,
        top_n: int = 8,
        same_language: bool = True,
        exclude_same_seller: bool = False,
        ) -> list[int]:
    """Return IDs of available, published books most similar to target_book."""
    candidates_qs = Book.objects.filter(
            is_published=True,
            is_available=True,
            ).exclude(id=target_book.id)

    if same_language and target_book.language:
        candidates_qs = candidates_qs.filter(
                language__iexact=target_book.language.strip()
                )

    if exclude_same_seller:
        candidates_qs = candidates_qs.exclude(user_id=target_book.user_id)

    candidates = list(
            candidates_qs.values_list(
                "id", "title", "author", "category", "description", "price", "location"
                )
            )
    if not candidates:
        return []

    target_doc = build_book_document(
            target_book.title,
            target_book.author,
            target_book.category,
            target_book.description,
            )
    if not target_doc:
        return []

    book_ids, docs, prices, locations = [], [], [], []
    for book_id, title, author, category, description, price, location in candidates:
        doc = build_book_document(title, author, category, description)
        if doc:
            book_ids.append(book_id)
            docs.append(doc)
            prices.append(float(price) if price is not None else None)
            locations.append(clean_text(location))

    if not docs:
        return []

    # Fit on target + candidates so unique target terms stay in the vocabulary
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    try:
        tfidf_matrix = vectorizer.fit_transform([target_doc] + docs)
    except ValueError:
        return []

    text_scores = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()
    target_price = float(target_book.price) if target_book.price is not None else None
    target_location = clean_text(target_book.location)

    ranked = []
    for book_id, text_sim, price, location in zip(book_ids, text_scores, prices, locations):
        # Skip zero-content matches so price/location alone never surfaces unrelated books
        if text_sim <= 0:
            continue

        score = float(text_sim)

        # Up to +0.10 bonus for close price (safe when price is 0)
        if target_price is not None and price is not None:
            denom = max(target_price, price, 1.0)
            price_sim = max(0.0, 1.0 - abs(target_price - price) / denom)
            score += 0.10 * price_sim

        # +0.08 bonus for same location (handy for local pickup/shipping)
        if target_location and location == target_location:
            score += 0.08

        ranked.append((book_id, score))

    ranked.sort(key=lambda item: item[1], reverse=True)
    return [book_id for book_id, _ in ranked[:top_n]]
