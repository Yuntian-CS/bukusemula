from django.urls import path
from . import views

app_name = "chats"

urlpatterns=[
        path("", views.index, name="index"),
        path("new/", views.negotiate, name="negotiate"),
        path('inquiry/<int:inquiryId>/', views.inquiry, name="inquiry"),
        path('inquiries/', views.inquiries, name="inquiries"),
        path("ajax/", views.testAjax, name="ajax"),
        path("channel/", views.channel, name="channel"),
        path("<str:room_name>/", views.room, name="room"),
        ]
