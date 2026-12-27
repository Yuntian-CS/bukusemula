from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views
from .views import book_detail

app_name = "books"

urlpatterns = [
        # Book detail
        path("<int:pk>/", book_detail, name="detail"),
        ]
