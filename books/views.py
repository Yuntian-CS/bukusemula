from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Prefetch, Q, Case, IntegerField, When
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode

from .models import Book, BookImage
from rs.similar_books import recommendSimilarBooks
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

    # Retrieve similar books in similarity order
    base_qs = (
            Book.objects.filter(
                is_published=True,
                is_available=True,  # remove if sold books should appear too
                )
            .exclude(pk=book.pk)
            .select_related(
                "user",
                "user__userdetail",
                )
            .prefetch_related(
                Prefetch(
                    "images",
                    queryset=BookImage.objects.order_by(
                        "-is_primary",
                        "uploaded_at",
                        ),
                    )
                )
            )
    similar_ids = recommendSimilarBooks(book, top_n=6)
    similar_books = []
    if similar_ids:
        preserved_order = Case(
                *[When(pk=pk, then=pos) for pos, pk in enumerate(similar_ids)],
                output_field=IntegerField(),
                )
        similar_books = list(
                base_qs.filter(pk__in=similar_ids).order_by(preserved_order)[:6]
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

