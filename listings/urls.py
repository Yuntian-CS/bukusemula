from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views
from .views import (
        index,
        sell, 
        update_availability, 
        edit, 
        delete,
        )

app_name = "listings"

urlpatterns = [
        path("", index, name="index"),
        # Upload book images
        path(
            "<int:pk>/upload-image/",
            views.upload_book_image,
            name="upload_image"
            ),
        path("sell/", sell, name="sell"),
        path(
            "<int:pk>/update-availability/",
            update_availability,
            name="update_availability",
            ),
        path(
            "<int:pk>/edit/",
            edit,
            name="edit",
            ),
        path(
            "<int:pk>/delete/",
            delete,
            name="delete",
            ),

        ]
