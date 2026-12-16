from django.urls import path
from . import views

app_name = "chat"

urlpatterns=[
        path("", views.index, name="index"),
        path("<int:book_id>/", views.index, name="book")
        ]
