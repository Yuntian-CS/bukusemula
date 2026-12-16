from django.urls import path
from . import views

app_name = "chats"

urlpatterns=[
        path("", views.index, name="index"),
        path("new/", views.negotiate, name="negotiate")
        ]
