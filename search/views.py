from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.shortcuts import render

from decimal import Decimal, InvalidOperation
from functools import reduce
import logging
import operator

from books.models import Book, BookImage
from .forms import SearchForm

logger = logging.getLogger(__name__)

# ==========================================
# BOOK LIBRARY
# ==========================================


def index(request):
    form = SearchForm(request.GET)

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

    search_term = ""

    if form.is_valid():
        raw_search_term = (form.cleaned_data.get("q") or "").strip()
        if raw_search_term:
            search_term = raw_search_term
            words = raw_search_term.split()
            query = reduce(
                    operator.and_,
                    (
                        Q(title__icontains=word)
                        | Q(author__icontains=word)
                        | Q(category__icontains=word)
                        | Q(description__icontains=word)
                        for word in words
                        ),
                    )
            books = books.filter(query)

    # --------------------------------------
    # CATEGORY FILTER
    # --------------------------------------
    categories = (
            Book.objects.filter(is_published=True)
            .values("category")
            .annotate(count=Count("id"))
            .order_by("category")
            )

    selected_category = request.GET.get("category", "").strip()
    if selected_category:
        books = books.filter(category=selected_category)

    # --------------------------------------
    # AUTHOR FILTER
    # --------------------------------------
    selected_author = request.GET.get("author", "").strip()
    selected_initial = request.GET.get("author_initial", "").strip().upper()

    if selected_author:
        books = books.filter(author__icontains=selected_author)

    if selected_initial:
        books = books.filter(author__istartswith=selected_initial)

    author_letters_qs = (
            Book.objects.filter(is_published=True)
            .values("author")
            .annotate(count=Count("id"))
            )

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
    valid_conditions = {value for value, _ in conditions}
    selected_conditions = [
            value
            for value in request.GET.getlist("condition")
            if value in valid_conditions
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
    paginator = Paginator(books, 12)
    page_obj = paginator.get_page(request.GET.get("page"))
    total_books = paginator.count

    query_params = request.GET.copy()
    query_params.pop("page", None)
    querystring = query_params.urlencode()

    context = {
            "form": form,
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
            "search_term": search_term,
            }

    return render(request, "search/index.html", context)
