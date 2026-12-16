from django.urls import path
from . import views

app_name = "wishlists"

urlpatterns=[
        path("", views.index, name="index"),
        path(
            "add/<int:book_id>/",
            views.addBook,
            name="add_book",
            ),
        path(
            "delete/<int:wishlist_id>/",
            views.deleteBook,
            name="delete_book",
            ),
        ]
