from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib import messages

from books.models import Book, BookImage  # Replace with your actual model name
from .models import Wishlist

from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
import logging

@login_required
def index(request):
    wish_books = Wishlist.objects.filter(user=request.user)

    counts = {
            "all": wish_books.count(),
            "available": wish_books.filter(book__is_available=True).count(),
            "unavailable": wish_books.filter(book__is_available=False).count(),
            }

    # Filter by active tab
    current_tab = request.GET.get("status", "all")
    if current_tab == "available":
        listings = wish_books.filter(book__is_available=True)
    elif current_tab == "unavailable":
        listings = wish_books.filter(book__is_available=False)
    else:
        current_tab = "all"
        listings = wish_books

    # Sort queryset
    current_sort = request.GET.get("sort", "newest")
    sort_mapping = {
            "newest": "-add_time",
            "oldest": "add_time",
            "price_asc": "book__price",
            "price_desc": "-book__price",
            }
    listings = listings.order_by(sort_mapping.get(current_sort, "-add_time"))

    context = {
            "listings": listings,
            "counts": counts,
            "current_tab": current_tab,
            "current_sort": current_sort,
            }
    return render(request, "wishlists/index.html", context)

@login_required
def addBook(request, book_id):
    #check the owner
    if Book.objects.filter(id=int(book_id)).first().user == request.user:
        messages.error(request, f"You are the owner of Book {book_id}!")
        return redirect("books:detail", book_id)
    else:
        current_wishlists = Wishlist.objects.filter(user=request.user, book=Book.objects.filter(pk=book_id).first())
        if current_wishlists.exists():
            messages.error(request, f"The wishlist for Book {book_id} already exists.")
            return redirect("books:detail", book_id)
        else:
            wishlist = Wishlist(user=request.user, book=Book.objects.filter(pk=book_id).first())
            wishlist.save()
            messages.success(request, f"Book {book_id} was added to wishlist!")
        return redirect("wishlists:index")

@login_required
def deleteBook(request, wishlist_id):
    try:
        item = Wishlist.objects.filter(pk=wishlist_id).first()
        item.delete()
        messages.success(request, "Item removed from your wishlist.")
    except AttributeError:
        messages.error(request, f"The wishlist {wishlist_id} does not exist.")
    
    return redirect("wishlists:index")
