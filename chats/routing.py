# chat/routing.py

from django.urls import re_path

from . import consumers


websocket_urlpatterns = [

    re_path(
        r"ws/chat/(?P<receiver_id>\d+)/$",
        consumers.ChatConsumer.as_asgi()
    ),

    # Notification WebSocket
    re_path(
        r"ws/notifications/$",
        consumers.NotificationConsumer.as_asgi()
    ),

]

