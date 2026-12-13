from django.urls import path
from . import views

app_name = "categories"

urlpatterns=[
        path("", views.index, name="index"),
        path("<slug:category>/", views.goto_category, name="goto_category"),
        ]
