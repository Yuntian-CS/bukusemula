from django.urls import path
from . import views
from .views import (
        #userdetail
        SellerProfileView,
        )

app_name = "sellers"

urlpatterns = [
        # Public user profile
        path(
            "<int:uuid>/",
            views.SellerProfileView.as_view(),
            name="public_profile"
            ),
        ]
