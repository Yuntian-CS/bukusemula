from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode
from django.utils.translation import gettext as _, gettext_noop

from books.models import Book, BookImage

from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
import logging

def index(request):
    return render(request, "categories/index.html")

# Format: "slug": ("Category Name", "Required Language or None")
# Mark labels for extraction without translating stored filter values.
CATEGORY_SLUG_MAP = {
        # Textbooks
        "primary-secondary": (gettext_noop("Primary & Secondary School"), None),
        "pre-university": (gettext_noop("Pre-University & Exam Prep"), None),
        "computer-science-it": (gettext_noop("Computer Science & IT"), None),
        "engineering-mathematics": (gettext_noop("Engineering & Mathematics"), None),
        "business-finance-accounting": (gettext_noop("Business, Finance & Accounting"), None),
        "medicine-health-sciences": (gettext_noop("Medicine & Health Sciences"), None),
        "law-social-sciences": (gettext_noop("Law & Social Sciences"), None),
        "dictionaries-language": (gettext_noop("Dictionaries & Language Reference"), None),
        "guide-books": (gettext_noop("Guide Books"), None),

        # General Books
        "self-help": (gettext_noop("Self-Help"), None),
        "popular-science": (gettext_noop("Popular Science"), None),
        "humanities-biographies": (gettext_noop("Humanities & Biographies"), None),
        "history": (gettext_noop("History"), None),
        "psychology": (gettext_noop("Psychology"), None),
        "religion-belief": (gettext_noop("Religion & Belief"), None),
        "food-drink": (gettext_noop("Food & Drink"), None),
        "islamic-references": (gettext_noop("Islamic References"), None),

        # Malay (strictly language="Malay")
        "novel": (gettext_noop("Novel"), "Malay"),
        "cinta": (gettext_noop("Cinta"), "Malay"),
        "adaptasi": (gettext_noop("Adaptasi"), "Malay"),
        "cerpen-drama": (gettext_noop("Cerpen / Drama"), "Malay"),
        "misteri-thriller": (gettext_noop("Misteri / Thriller"), "Malay"),
        "islamik": (gettext_noop("Islamik"), "Malay"),
        "motivasi": (gettext_noop("Motivasi"), "Malay"),
        "sastera": (gettext_noop("Sastera"), "Malay"),
        "antalogi-puisi": (gettext_noop("Antalogi Puisi"), "Malay"),
        "terjemahan": (gettext_noop("Terjemahan"), "Malay"),
        "pengembaraan": (gettext_noop("Pengembaraan"), "Malay"),
        "sejarah": (gettext_noop("Sejarah"), "Malay"),
        "kisah-benar": (gettext_noop("Kisah Benar"), "Malay"),
        "lain-lain": (gettext_noop("Lain-Lain"), "Malay"),

        # Chinese (strictly language="Chinese")
        "general-interest": (gettext_noop("General Interest"), "Chinese"),
        "business-finance": (gettext_noop("Business & Finance"), "Chinese"),
        "chinese-self-help": (gettext_noop("Self-Help"), "Chinese"),
        "fiction": (gettext_noop("Fiction"), "Chinese"),
        "humanities": (gettext_noop("Humanities"), "Chinese"),
        "lifestyle": (gettext_noop("Lifestyle"), "Chinese"),
        "children-books": (gettext_noop("Children Books"), "Chinese"),
        "toddler-preschool": (gettext_noop("Toddler / Preschool"), "Chinese"),
        "comics": (gettext_noop("Comics"), "Chinese"),
        }

MAIN_CATEGORY_GROUPS = {
        "textbooks": {
            "label": gettext_noop("Textbooks"),
            "language": None,
            "subcategories": [
                gettext_noop("Primary & Secondary School"),
                gettext_noop("Pre-University & Exam Prep"),
                gettext_noop("Computer Science & IT"),
                gettext_noop("Engineering & Mathematics"),
                gettext_noop("Business, Finance & Accounting"),
                gettext_noop("Medicine & Health Sciences"),
                gettext_noop("Law & Social Sciences"),
                gettext_noop("Dictionaries & Language Reference"),
                gettext_noop("Guide Books"),
                ],
            },
        "general-books": {
            "label": gettext_noop("General Books"),
            "language": None,
            "subcategories": [
                gettext_noop("Self-Help"),
                gettext_noop("Popular Science"),
                gettext_noop("Humanities & Biographies"),
                gettext_noop("History"),
                gettext_noop("Psychology"),
                gettext_noop("Religion & Belief"),
                gettext_noop("Food & Drink"),
                gettext_noop("Islamic References"),
                ],
            },
        "malay": {
            "label": gettext_noop("Malay"),
            "language": "Malay",
            "subcategories": [
                gettext_noop("Novel"),
                gettext_noop("Cinta"),
                gettext_noop("Adaptasi"),
                gettext_noop("Cerpen / Drama"),
                gettext_noop("Misteri / Thriller"),
                gettext_noop("Islamik"),
                gettext_noop("Motivasi"),
                gettext_noop("Sastera"),
                gettext_noop("Antalogi Puisi"),
                gettext_noop("Terjemahan"),
                gettext_noop("Pengembaraan"),
                gettext_noop("Sejarah"),
                gettext_noop("Kisah Benar"),
                gettext_noop("Lain-Lain"),
                ],
            },
        "chinese": {
                "label": gettext_noop("Chinese"),
                "language": "Chinese",
                "subcategories": [
                    gettext_noop("General Interest"),
                    gettext_noop("Business & Finance"),
                    gettext_noop("Self-Help"),
                    gettext_noop("Fiction"),
                    gettext_noop("Humanities"),
                    gettext_noop("Lifestyle"),
                    gettext_noop("Children Books"),
                    gettext_noop("Toddler / Preschool"),
                    gettext_noop("Comics"),
                    ],
                },
}

def _category_label(value):
    """Return a translated display label without changing the stored value."""
    key = value.strip().lower()

    if key in MAIN_CATEGORY_GROUPS:
        return _(MAIN_CATEGORY_GROUPS[key]["label"])

    if key in CATEGORY_SLUG_MAP:
        return _(CATEGORY_SLUG_MAP[key][0])

    for label, required_language in CATEGORY_SLUG_MAP.values():
        if label.lower() == key:
            return _(label)

    for group in MAIN_CATEGORY_GROUPS.values():
        if group["label"].lower() == key:
            return _(group["label"])

    return value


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

    # Preserve the original category value for filtering, translate only its label.
    categories = [
            {**item, "label": _category_label(item["category"])}
            for item in categories
            ]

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
            "current_category": _category_label(current_category),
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
