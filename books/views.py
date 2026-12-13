from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode

from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
import logging

from .models import Book, BookImage
from .forms import BookImageForm, BookForm, SearchForm

#nlp
import spacy
import importlib.resources
from symspellpy import SymSpell
import operator
from functools import reduce

logger = logging.getLogger(__name__)


# ==========================================
# BOOK LIBRARY
# ==========================================

#search term processing
nlp=spacy.load("en_core_web_sm")
sym_spell = SymSpell(max_dictionary_edit_distance=2, prefix_length=7)
dict_path = (
        importlib.resources.files("symspellpy")
        / "frequency_dictionary_en_82_765.txt"
        )
sym_spell.load_dictionary(str(dict_path), term_index=0, count_index=1)

def text_preprocess(term):
    suggestions = sym_spell.lookup_compound(
        term, max_edit_distance=2, transfer_casing=True
    )
    corrected_term = suggestions[0].term if suggestions else term
    #tokenize
    doc=nlp(corrected_term)
    #correct spelling
    #lemmatization
    term = [token.lemma_ for token in doc]
    return term

def index(request):

    form = SearchForm(request.GET)

    if form.is_valid():
        search_term = form.cleaned_data["q"]
        term = text_preprocess(search_term)
        search_term = " ".join(term)
        query = reduce(
                operator.and_,
                (
                    Q(title__icontains=word) | Q(author__icontains=word) | Q(category__icontains=word)  | Q(description__icontains=word)
                    for word in term
                    )
                )
        books = Book.objects.filter(
                query
                )

    else:
        books = Book.objects.filter(
                is_published=True
                ).select_related(
                        "user",
                        "user__userdetail"
                        ).prefetch_related(
                                Prefetch(
                                    "images",
                                    queryset=BookImage.objects.order_by(
                                        "-is_primary",
                                        "uploaded_at"
                                        )
                                    )
                                )

        search_term=""
    # --------------------------------------
    # CATEGORY FILTER
    # --------------------------------------

    categories = Book.objects.filter(
            is_published=True
            ).values(
                    "category"
                    ).annotate(
                            count=Count("id")
                            ).order_by("category")

    selected_category = request.GET.get("category", "").strip()

    if selected_category:
        books = books.filter(category=selected_category)

    # --------------------------------------
    # AUTHOR FILTER
    # --------------------------------------

    selected_author = request.GET.get("author", "").strip()

    selected_initial = request.GET.get(
            "author_initial", ""
            ).strip().upper()

    if selected_author:
        books = books.filter(
                author__icontains=selected_author
                )

    if selected_initial:
        books = books.filter(
                author__istartswith=selected_initial
                )

    # Author alphabetical counts
    author_letters = (
            Book.objects.filter(is_published=True)
            .values("author")
            .annotate(count=Count("id"))
            )

    letter_counts = {}

    for item in author_letters:
        author = item["author"].strip()

        if author:
            letter = author[0].upper()

            letter_counts[letter] = (
                    letter_counts.get(letter, 0)
                    + item["count"]
                    )

    author_letters = [
            {
                "letter": letter,
                "count": count
                }
            for letter, count in sorted(letter_counts.items())
            ]

    # --------------------------------------
    # PRICE FILTER
    # --------------------------------------

    selected_min_price = request.GET.get(
            "min_price", ""
            ).strip()

    selected_max_price = request.GET.get(
            "max_price", ""
            ).strip()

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

    selected_conditions = request.GET.getlist(
            "condition"
            )

    valid_conditions = [
            value for value, label in conditions
            ]

    selected_conditions = [
            value for value in selected_conditions
            if value in valid_conditions
            ]

    if selected_conditions:
        books = books.filter(
                condition__in=selected_conditions
                )

    # --------------------------------------
    # SORTING
    # --------------------------------------

    selected_sort = request.GET.get(
            "sort", "newest"
            )

    sort_options = {
            "newest": "-pub_date",
            "oldest": "pub_date",
            "price_low": "price",
            "price_high": "-price",
            "title": "title",
            }

    sort_field = sort_options.get(
            selected_sort, "-pub_date"
            )

    if selected_sort not in sort_options:
        selected_sort = "newest"

    books = books.order_by(sort_field, "-pk")

    # --------------------------------------
    # TOTAL BOOKS
    # --------------------------------------

    total_books = books.count()

    # --------------------------------------
    # PAGINATION
    # --------------------------------------

    paginator = Paginator(books, 12)

    page_number = request.GET.get("page")

    page_obj = paginator.get_page(page_number)

    # --------------------------------------
    # QUERY STRING
    # Preserve filters during pagination
    # --------------------------------------

    query_params = request.GET.copy()

    query_params.pop("page", None)

    querystring = query_params.urlencode()

    # --------------------------------------
    # CONTEXT
    # --------------------------------------

    context = {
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

            "search_term": search_term,
            }

    return render(
            request,
            "books/index.html",
            context
            )


# ==========================================
# BOOK DETAIL PAGE
# ==========================================

def book_detail(request, pk):

    # Retrieve published book and seller information
    book = get_object_or_404(
            Book.objects.filter(
                is_published=True
                ).select_related(
                    "user",
                    "user__userdetail"
                    ).prefetch_related(
                        Prefetch(
                            "images",
                            queryset=BookImage.objects.order_by(
                                "-is_primary",
                                "uploaded_at"
                                )
                            )
                        ),
                    pk=pk
                    )

    # Retrieve all book images
    book_images = book.images.all()

    # Retrieve similar books
    similar_books = (
            Book.objects.filter(
                is_published=True,
                category=book.category
                )
            .exclude(pk=book.pk)
            .select_related(
                "user",
                "user__userdetail"
                )
            .prefetch_related(
                Prefetch(
                    "images",
                    queryset=BookImage.objects.order_by(
                        "-is_primary",
                        "uploaded_at"
                        )
                    )
                )
            .order_by("-pub_date")[:6]
            )

    context = {
            "book": book,
            "book_images": book_images,
            "similar_books": similar_books,
            }

    return render(
            request,
            "books/book.html",
            context
            )

# ==========================================
# UPLOAD BOOK IMAGE
# ==========================================

@login_required
def upload_book_image(request, pk):

    book = get_object_or_404(
            Book,
            pk=pk,
            user=request.user
            )

    if request.method == "POST":

        form = BookImageForm(
                request.POST,
                request.FILES
                )

        if form.is_valid():

            book_image = form.save(commit=False)
            book_image.book = book
            book_image.save()

            messages.success(
                    request,
                    "Book image uploaded successfully."
                    )

            return redirect("book-detail", pk=book.pk)

    else:
        form = BookImageForm()

    return render(
            request,
            "books/upload_image.html",
            {
                "form": form,
                "book": book
                }
            )


