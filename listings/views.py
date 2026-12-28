from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode
from django.views.decorators.http import require_POST
from django.utils.translation import gettext as _

from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
import logging

from books.models import Book, BookImage
from categories.views import CATEGORY_SLUG_MAP, MAIN_CATEGORY_GROUPS
from .forms import BookImageForm, BookForm

# Create your views here.

logger = logging.getLogger(__name__)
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
                    _("Invalid listing status.")
                    )

            # Published books require images
        if status == "PUBLISHED" and not images:
            form.add_error(
                    None,
                    _("Please upload at least one book image.")
                    )

        # Maximum 5 images
        if len(images) > 5:
            form.add_error(
                    None,
                    _("You can upload a maximum of 5 images.")
                    )

        # ----------------------------------
        # IMAGE VALIDATION
        # ----------------------------------

        for image in images:

            if image.size > 5 * 1024 * 1024:
                form.add_error(
                        None,
                        _("%(filename)s exceeds the 5 MB limit.") % {"filename": image.name}
                        )
                continue

            try:
                img = Image.open(image)

                if img.format not in ["JPEG", "PNG"]:
                    form.add_error(
                            None,
                            _("%(filename)s must be JPG or PNG.") % {"filename": image.name}
                            )

                img.verify()

            except (
                    UnidentifiedImageError,
                    OSError,
                    ValueError
                    ):
                form.add_error(
                        None,
                        _("%(filename)s is not a valid image.") % {"filename": image.name}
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
                    book.is_published = True if status == "PUBLISHED" else False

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
                        _("Book listing saved successfully!")
                        )

                return redirect("books:detail", book.id)

            except Exception:

                logger.exception(
                        "Error while creating book listing"
                        )

                messages.error(
                        request,
                        _("Unable to save listing. Please try again.")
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
            "listings/sell.html",
            {
                "form": form,
                "category_choices": CATEGORY_SLUG_MAP,
                "main_category_groups": MAIN_CATEGORY_GROUPS,
                }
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
                    _("Book image uploaded successfully.")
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

@login_required
def index(request):
    # Base queryset for the logged-in user
    user_books = Book.objects.filter(user=request.user).prefetch_related(
            Prefetch(
                "images",
                queryset=BookImage.objects.order_by("-is_primary", "uploaded_at"),
                )
            )

    # Counts (computed before filtering so tab & card numbers stay accurate)
    published_books = user_books.filter(is_published=True)
    draft_books = user_books.filter(is_published=False)

    published_count = published_books.count()
    available_count = published_books.filter(is_available=True).count()
    unavailable_count = published_books.filter(is_available=False).count()
    drafts_count = draft_books.count()
    latest_draft = draft_books.order_by("-pub_date").first()

    # ----------------------------------
    # FILTER BY STATUS TAB
    # ----------------------------------
    current_status = request.GET.get("status", "all")

    if current_status == "available":
        listings = published_books.filter(is_available=True)
    elif current_status == "unavailable":
        listings = published_books.filter(is_available=False)
    elif current_status == "drafts":
        listings = draft_books
    else:
        current_status = "all"
        listings = published_books

    # ----------------------------------
    # SORT ORDER
    # ----------------------------------
    sort_options = {
            "newest": "-pub_date",
            "oldest": "pub_date",
            "price_low": "price",
            "price_high": "-price",
            }
    current_sort = request.GET.get("sort", "newest")
    if current_sort not in sort_options:
        current_sort = "newest"

    listings = listings.order_by(sort_options[current_sort])

    context = {
            "listings": listings,
            "published_count": published_count,
            "available_count": available_count,
            "unavailable_count": unavailable_count,
            "drafts_count": drafts_count,
            "latest_draft": latest_draft,
            "current_status": current_status,
            "current_sort": current_sort,
            }

    return render(request, "listings/index.html", context)

@require_POST
def update_availability(request, pk):
    book = get_object_or_404(Book, pk=pk, user=request.user)
    book.is_available = request.POST.get("is_available") == "true"
    book.save(update_fields=["is_available"])
    return redirect("listings:index")

@login_required
def edit(request, pk):
    book = get_object_or_404(Book, pk=pk, user=request.user)
    existing_images = book.images.order_by("-is_primary", "uploaded_at")
    current_status = "PUBLISHED" if book.is_published else "DRAFT"

    if request.method == "POST":
        form = BookForm(request.POST, instance=book)
        new_images = request.FILES.getlist("images")

        # Sanitize IDs to prevent ValueError on malformed input
        delete_image_ids = [
                int(img_id)
                for img_id in request.POST.getlist("delete_images")
                if img_id.isdigit()
                ]

        remaining_images = existing_images.exclude(pk__in=delete_image_ids)
        total_images_count = remaining_images.count() + len(new_images)

        # ----------------------------------
        # LISTING STATUS
        # ----------------------------------
        status = request.POST.get("status", "DRAFT").upper()
        current_status = status if status in ["DRAFT", "PUBLISHED"] else current_status

        if status not in ["DRAFT", "PUBLISHED"]:
            form.add_error(None, _("Invalid listing status."))

        if status == "PUBLISHED" and total_images_count == 0:
            form.add_error(None, _("Please upload at least one book image."))

        if total_images_count > 5:
            form.add_error(None, _("You can upload a maximum of 5 images."))

        # ----------------------------------
        # NEW IMAGE VALIDATION
        # ----------------------------------
        for image in new_images:
            if image.size > 5 * 1024 * 1024:
                form.add_error(None, _("%(filename)s exceeds the 5 MB limit.") % {"filename": image.name})
                continue

            try:
                img = Image.open(image)
                if img.format not in ["JPEG", "PNG"]:
                    form.add_error(None, _("%(filename)s must be JPG or PNG.") % {"filename": image.name})
                img.verify()
            except (UnidentifiedImageError, OSError, ValueError):
                form.add_error(None, _("%(filename)s is not a valid image.") % {"filename": image.name})
            finally:
                image.seek(0)

        # ----------------------------------
        # SAVE CHANGES
        # ----------------------------------
        if form.is_valid():
            try:
                with transaction.atomic():
                    updated_book = form.save(commit=False)
                    updated_book.is_published = status == "PUBLISHED"
                    updated_book.save()

                    # Remove existing images marked for deletion (and their files)
                    if delete_image_ids:
                        images_to_delete = updated_book.images.filter(pk__in=delete_image_ids)
                        for img in images_to_delete:
                            if img.image:
                                img.image.delete(save=False)
                        images_to_delete.delete()

                    # Promote oldest remaining image if primary was deleted
                    if not updated_book.images.filter(is_primary=True).exists():
                        first_existing = updated_book.images.order_by("uploaded_at").first()
                        if first_existing:
                            first_existing.is_primary = True
                            first_existing.save(update_fields=["is_primary"])

                    has_primary = updated_book.images.filter(is_primary=True).exists()

                    # Save newly uploaded images
                    for index, image in enumerate(new_images):
                        BookImage.objects.create(
                                book=updated_book,
                                image=image,
                                is_primary=(not has_primary and index == 0),
                                )

                messages.success(request, _("Book listing updated successfully!"))
                return redirect("listings:index")

            except Exception:
                logger.exception("Error while updating book listing %s", book.pk)
                messages.error(request, _("Unable to update listing. Please try again."))
        else:
            logger.warning("Book edit validation failed: %s", form.errors)
    else:
        form = BookForm(instance=book)

    return render(
            request,
            "listings/edit.html",
            {
                "form": form,
                "book": book,
                "existing_images": existing_images,
                "current_status": current_status,
                "is_edit": True,
                },
            )


@login_required
@require_POST
def delete(request, pk):
    book = get_object_or_404(Book, pk=pk, user=request.user)

    try:
        book.delete()
        messages.success(request, _("Book listing deleted successfully."))
    except Exception:
        logger.exception("Error while deleting book listing %s", book.pk)
        messages.error(request, _("Unable to delete listing. Please try again."))

    return redirect("listings:index")


