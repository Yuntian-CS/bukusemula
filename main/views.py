from django.views.generic import TemplateView
from django.db.models import Q
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Prefetch
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode

from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
import logging

from books.models import Book, BookImage
from books.forms import BookImageForm, BookForm
class IndexPageView(TemplateView):
    template_name = "main/index.html"
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        published_books = Book.objects.filter(
                status="PUBLISHED"
                )

        # Most recently listed books
        context["recent_books"] = published_books.order_by(
                "-id"
                )[:8]

        # Recommended books
        context["recommended_books"] = published_books.order_by(
                "id"
                )[:8]

        return context


class ChangeLanguageView(TemplateView):
    template_name = "main/change_language.html"


# ==========================================
# CREATE BOOK LISTING
# ==========================================

@login_required
def sell(request):

    if request.method == "POST":

        form = BookForm(request.POST)

        images = request.FILES.getlist("images")

        # ----------------------------------
        # LISTING STATUS
        # ----------------------------------

        status = request.POST.get(
                "status", "DRAFT"
                ).upper()

        if status not in ["DRAFT", "PUBLISHED"]:
            form.add_error(
                    None,
                    "Invalid listing status."
                    )

        # Published books require images
        if status == "PUBLISHED" and not images:
            form.add_error(
                    None,
                    "Please upload at least one book image."
                    )

        # Maximum 5 images
        if len(images) > 5:
            form.add_error(
                    None,
                    "You can upload a maximum of 5 images."
                    )

        # ----------------------------------
        # IMAGE VALIDATION
        # ----------------------------------

        for image in images:

            if image.size > 5 * 1024 * 1024:
                form.add_error(
                        None,
                        f"{image.name} exceeds the 5 MB limit."
                        )
                continue

            try:
                img = Image.open(image)

                if img.format not in ["JPEG", "PNG"]:
                    form.add_error(
                            None,
                            f"{image.name} must be JPG or PNG."
                            )

                img.verify()

            except (
                    UnidentifiedImageError,
                    OSError,
                    ValueError
                    ):
                form.add_error(
                        None,
                        f"{image.name} is not a valid image."
                        )

            finally:
                image.seek(0)

        # ----------------------------------
        # SAVE BOOK AND IMAGES
        # ----------------------------------

        if form.is_valid():

            try:

                with transaction.atomic():

                    book = form.save(commit=False)

                    # Assign current user
                    book.user = request.user

                    # Assign listing status
                    book.status = status

                    book.save()

                    # Save images
                    for index, image in enumerate(images):

                        BookImage.objects.create(
                                book=book,
                                image=image,
                                is_primary=(index == 0)
                                )

                messages.success(
                        request,
                        "Book listing saved successfully!"
                        )

                return redirect("index")

            except Exception:

                logger.exception(
                        "Error while creating book listing"
                        )

                messages.error(
                        request,
                        "Unable to save listing. Please try again."
                        )

        else:

            logger.warning(
                    "Book form validation failed: %s",
                    form.errors
                    )

    else:

        form = BookForm()

    return render(
            request,
            "main/sell.html",
            {
                "form": form
                }
            )

