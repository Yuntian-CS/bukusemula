from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode

from books.models import Book, BookImage

from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
import logging

def index(request):
    return render(request, "categories/index.html")

# Format: "slug": ("Category Name", "Required Language or None")
CATEGORY_SLUG_MAP = {
        # Textbooks
        "primary-secondary": ("Primary & Secondary School", None),
        "pre-university": ("Pre-University & Exam Prep", None),
        "computer-science-it": ("Computer Science & IT", None),
        "engineering-mathematics": ("Engineering & Mathematics", None),
        "business-finance-accounting": ("Business, Finance & Accounting", None),
        "medicine-health-sciences": ("Medicine & Health Sciences", None),
        "law-social-sciences": ("Law & Social Sciences", None),
        "dictionaries-language": ("Dictionaries & Language Reference", None),
        "guide-books": ("Guide Books", None),

        # General Books
        "self-help": ("Self-Help", None),
        "popular-science": ("Popular Science", None),
        "humanities-biographies": ("Humanities & Biographies", None),
        "history": ("History", None),
        "psychology": ("Psychology", None),
        "religion-belief": ("Religion & Belief", None),
        "food-drink": ("Food & Drink", None),
        "islamic-references": ("Islamic References", None),

        # Malay (strictly language="Malay")
        "novel": ("Novel", "Malay"),
        "cinta": ("Cinta", "Malay"),
        "adaptasi": ("Adaptasi", "Malay"),
        "cerpen-drama": ("Cerpen / Drama", "Malay"),
        "misteri-thriller": ("Misteri / Thriller", "Malay"),
        "islamik": ("Islamik", "Malay"),
        "motivasi": ("Motivasi", "Malay"),
        "sastera": ("Sastera", "Malay"),
        "antalogi-puisi": ("Antalogi Puisi", "Malay"),
        "terjemahan": ("Terjemahan", "Malay"),
        "pengembaraan": ("Pengembaraan", "Malay"),
        "sejarah": ("Sejarah", "Malay"),
        "kisah-benar": ("Kisah Benar", "Malay"),
        "lain-lain": ("Lain-Lain", "Malay"),

        # Chinese (strictly language="Chinese")
        "general-interest": ("General Interest", "Chinese"),
        "business-finance": ("Business & Finance", "Chinese"),
        "chinese-self-help": ("Self-Help", "Chinese"),
        "fiction": ("Fiction", "Chinese"),
        "humanities": ("Humanities", "Chinese"),
        "lifestyle": ("Lifestyle", "Chinese"),
        "children-books": ("Children Books", "Chinese"),
        "toddler-preschool": ("Toddler / Preschool", "Chinese"),
        "comics": ("Comics", "Chinese"),
        }

MAIN_CATEGORY_GROUPS = {
        "textbooks": {
            "label": "Textbooks",
            "language": None,
            "subcategories": [
                "Primary & Secondary School",
                "Pre-University & Exam Prep",
                "Computer Science & IT",
                "Engineering & Mathematics",
                "Business, Finance & Accounting",
                "Medicine & Health Sciences",
                "Law & Social Sciences",
                "Dictionaries & Language Reference",
                "Guide Books",
                ],
            },
        "general-books": {
            "label": "General Books",
            "language": None,
            "subcategories": [
                "Self-Help",
                "Popular Science",
                "Humanities & Biographies",
                "History",
                "Psychology",
                "Religion & Belief",
                "Food & Drink",
                "Islamic References",
                ],
            },
        "malay": {
            "label": "Malay",
            "language": "Malay",
            "subcategories": [
                "Novel",
                "Cinta",
                "Adaptasi",
                "Cerpen / Drama",
                "Misteri / Thriller",
                "Islamik",
                "Motivasi",
                "Sastera",
                "Antalogi Puisi",
                "Terjemahan",
                "Pengembaraan",
                "Sejarah",
                "Kisah Benar",
                "Lain-Lain",
                ],
            },
        "chinese": {
                "label": "Chinese",
                "language": "Chinese",
                "subcategories": [
                    "General Interest",
                    "Business & Finance",
                    "Self-Help",
                    "Fiction",
                    "Humanities",
                    "Lifestyle",
                    "Children Books",
                    "Toddler / Preschool",
                    "Comics",
                    ],
                },
}

def _build_category_q(raw_values):
    """
    Build a case-insensitive Q filter that matches both category slugs
    (e.g. 'primary-secondary') and display names (e.g. 'Primary & Secondary School').
    """
    label_to_slug = {
            label.lower(): slug for slug, (label, _) in CATEGORY_SLUG_MAP.items()
            }
    terms = set()

    for val in raw_values:
        if not val:
            continue
        cleaned = val.strip()
        lower = cleaned.lower()
        terms.add(cleaned)

        if lower in CATEGORY_SLUG_MAP:
            terms.add(lower)
            terms.add(CATEGORY_SLUG_MAP[lower][0])
        elif lower in label_to_slug:
            mapped_slug = label_to_slug[lower]
            terms.add(mapped_slug)
            terms.add(CATEGORY_SLUG_MAP[mapped_slug][0])

    query = Q()
    for term in terms:
        query |= Q(category__iexact=term)
    return query

def goto_category(request, category):
    books = (
            Book.objects.filter(is_published=True)
            .select_related("user", "user__userdetail")
            .prefetch_related(
                Prefetch(
                    "images",
                    queryset=BookImage.objects.order_by("-is_primary", "uploaded_at"),
                    )
                )
            )

    # --------------------------------------
    # URL SLUG CATEGORY FILTER
    # --------------------------------------
    slug = category.strip().lower()

    if slug in MAIN_CATEGORY_GROUPS:
        group = MAIN_CATEGORY_GROUPS[slug]
        current_category = group["label"]
        subcategories = group.get("subcategories", [])

        if subcategories:
            target_values = [slug, group["label"], *subcategories]
            books = books.filter(_build_category_q(target_values))

        if group.get("language"):
            # Enforce exact language match for Malay and Chinese main categories
            books = books.filter(language__iexact=group["language"])
    else:
        if slug in CATEGORY_SLUG_MAP:
            current_category, required_language = CATEGORY_SLUG_MAP[slug]
        else:
            current_category = slug.replace("-", " ").title()
            required_language = None

        books = books.filter(_build_category_q([slug, current_category]))
        if required_language:
            books = books.filter(language__iexact=required_language)

    # Optional sub-filter from sidebar query string (?category=...)
    categories = (
            books.values("category")
            .annotate(count=Count("id"))
            .order_by("category")
            )

    selected_category = request.GET.get("category", "").strip()
    if selected_category:
        books = books.filter(_build_category_q([selected_category]))
    # --------------------------------------
    # AUTHOR FILTER
    # --------------------------------------
    selected_author = request.GET.get("author", "").strip()
    selected_initial = request.GET.get("author_initial", "").strip().upper()

    if selected_author:
        books = books.filter(author__icontains=selected_author)

    if selected_initial:
        books = books.filter(author__istartswith=selected_initial)

    # Author alphabetical counts (scoped to current category)
    author_letters_qs = books.values("author").annotate(count=Count("id"))
    letter_counts = {}

    for item in author_letters_qs:
        author = item["author"].strip()
        if author:
            letter = author[0].upper()
            letter_counts[letter] = letter_counts.get(letter, 0) + item["count"]

    author_letters = [
            {"letter": letter, "count": count}
            for letter, count in sorted(letter_counts.items())
            ]

    # --------------------------------------
    # PRICE FILTER
    # --------------------------------------
    selected_min_price = request.GET.get("min_price", "").strip()
    selected_max_price = request.GET.get("max_price", "").strip()

    try:
        if selected_min_price:
            min_price = Decimal(selected_min_price)
            if min_price < 0:
                raise InvalidOperation()
            books = books.filter(price__gte=min_price)
    except InvalidOperation:
        selected_min_price = ""

    try:
        if selected_max_price:
            max_price = Decimal(selected_max_price)
            if max_price < 0:
                raise InvalidOperation()
            books = books.filter(price__lte=max_price)
    except InvalidOperation:
        selected_max_price = ""

    # --------------------------------------
    # CONDITION FILTER
    # --------------------------------------
    conditions = Book.CONDITION_CHOICES
    selected_conditions = request.GET.getlist("condition")
    valid_conditions = [value for value, label in conditions]
    selected_conditions = [
            value for value in selected_conditions if value in valid_conditions
            ]

    if selected_conditions:
        books = books.filter(condition__in=selected_conditions)

    # --------------------------------------
    # SORTING
    # --------------------------------------
    selected_sort = request.GET.get("sort", "newest")
    sort_options = {
            "newest": "-pub_date",
            "oldest": "pub_date",
            "price_low": "price",
            "price_high": "-price",
            "title": "title",
            }

    if selected_sort not in sort_options:
        selected_sort = "newest"

    books = books.order_by(sort_options[selected_sort], "-pk")

    # --------------------------------------
    # TOTAL BOOKS & PAGINATION
    # --------------------------------------
    total_books = books.count()
    paginator = Paginator(books, 12)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # --------------------------------------
    # QUERY STRING
    # --------------------------------------
    query_params = request.GET.copy()
    query_params.pop("page", None)
    querystring = query_params.urlencode()

    context = {
            "current_category": current_category,
            "category_slug": slug,
            "categories": categories,
            "selected_category": selected_category,
            "selected_author": selected_author,
            "author_letters": author_letters,
            "selected_initial": selected_initial,
            "selected_min_price": selected_min_price,
            "selected_max_price": selected_max_price,
            "conditions": conditions,
            "selected_conditions": selected_conditions,
            "selected_sort": selected_sort,
            "total_books": total_books,
            "page_obj": page_obj,
            "querystring": querystring,
            }

    return render(request, "categories/categories.html", context)
