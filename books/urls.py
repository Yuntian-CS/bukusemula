from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views
from .views import (
        index,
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
            )
        ]

if settings.DEBUG:
    urlpatterns += static(
            settings.MEDIA_URL,
            document_root=settings.MEDIA_ROOT
            )
