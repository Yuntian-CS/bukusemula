import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from books.models import Book

def clean_text(text) -> str:
    """Lowercase text and strip punctuation/extra whitespace."""
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"[^\w\s]|_", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def recommendBooksBaseOnDesc(user, top_n: int = 10, min_score: float = 0.0) -> list:
    """Compare user's study_field against book titles/descriptions and return top book IDs."""
    user_detail = getattr(user, "userdetail", None)
    study_field = clean_text(getattr(user_detail, "study_field", ""))
    if not study_field:
        return []

    books = list(Book.objects.values_list("id", "title", "description"))
    if not books:
        return []

    book_ids = []
    documents = []

    for book_id, title, description in books:
        title_clean = clean_text(title)
        desc_clean = clean_text(description)
        # Repeat title so title matches carry more weight than description matches
        combined = f"{title_clean} {title_clean} {desc_clean}".strip()
        if combined:
            book_ids.append(book_id)
            documents.append(combined)

    if not documents:
        return []

    # Fit TF-IDF on the book corpus, then transform the user query into the same space
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    try:
        book_vectors = vectorizer.fit_transform(documents)
    except ValueError:
        # Happens if all book texts contain only stop words
        return []

    user_vector = vectorizer.transform([study_field])
    similarities = cosine_similarity(user_vector, book_vectors).flatten()

    # Filter out non-matches and sort highest similarity first
    ranked = [
            (book_id, float(score))
            for book_id, score in zip(book_ids, similarities)
            if score > min_score
            ]
    ranked.sort(key=lambda item: item[1], reverse=True)

    return [book_id for book_id, _ in ranked[:top_n]]
