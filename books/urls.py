from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views
from .views import (
        index,
        sell,
        manage_listings, 
        update_listing_status, 
        edit_listing, 
        delete_listing,
        )

app_name = "books"

urlpatterns = [
        path("", index, name="index"),
        # Book detail
        path("<int:pk>/", views.book_detail, name="detail"),
        # Upload book images
        path(
            "<int:pk>/upload-image/",
            views.upload_book_image,
            name="upload_image"
            ),
        path(
            "recommendation/",
            index,
            name="recommendation"
            ),
        path("sell/", sell, name="sell"),
        path("manage-listings/", manage_listings, name="manage-listings"),
        path(
            "manage-listings/<int:pk>/availability/",
            update_listing_status,
            name="update_listing_status",
            ),
        path(
            "manage-listings/<int:pk>/edit/",
            edit_listing,
            name="edit_listing",
            ),
        path(
            "manage-listings/<int:pk>/delete/",
            delete_listing,
            name="delete_listing",
            ),

        ]

if settings.DEBUG:
    urlpatterns += static(
            settings.MEDIA_URL,
            document_root=settings.MEDIA_ROOT
            )
