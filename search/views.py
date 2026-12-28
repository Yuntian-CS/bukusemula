from decimal import Decimal, InvalidOperation
from functools import reduce
import operator

from django.core.paginator import Paginator
from django.db.models import Prefetch, Q, Max, Min
from django.shortcuts import render

from books.models import Book, BookImage
from .forms import SearchForm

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
                        | Q(description__icontains=word)
                        for word in words
                        ),
                    )
            books = books.filter(query)

    # --------------------------------------
    # PRICE FILTER
    # --------------------------------------
    bounds = books.aggregate(
            price_min=Min("price", default=0),
            price_max=Max("price", default=20),
            )
    selected_min_price = request.GET.get("min_price",str(bounds["price_min"])).strip()
    selected_max_price = request.GET.get("max_price", str(bounds["price_max"])).strip()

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
