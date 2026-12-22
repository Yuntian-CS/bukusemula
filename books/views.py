from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode

from .models import Book, BookImage

# ==========================================
# BOOK LIBRARY
# ==========================================

def index(request):
    return redirect("/", request)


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

