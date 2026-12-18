
# chat/consumers.py

import json

from channels.generic.websocket import WebsocketConsumer
from asgiref.sync import async_to_sync
from django.contrib.auth.models import User

from .models import Inquiry, Notification


class ChatConsumer(WebsocketConsumer):

    def connect(self):

        # Get authenticated user
        self.user = self.scope["user"]

        if not self.user.is_authenticated:
            self.close()
            return

        # Get receiver ID from URL
        try:
            self.receiver_id = int(
                self.scope["url_route"]["kwargs"]["receiver_id"]
            )
        except (KeyError, TypeError, ValueError):
            self.close()
            return

        # Prevent chatting with yourself
        if self.receiver_id == self.user.id:
            self.close()
            return

        # Check receiver exists
        if not User.objects.filter(pk=self.receiver_id).exists():
            self.close()
            return

        # Generate consistent room name
        user_ids = sorted([self.user.id, self.receiver_id])

        self.room_group_name = (
            f"chat_{user_ids[0]}_{user_ids[1]}"
        )

        # Join conversation group
        async_to_sync(self.channel_layer.group_add)(
            self.room_group_name,
            self.channel_name
        )

        self.accept()


    def disconnect(self, close_code):

        if hasattr(self, "room_group_name"):

            async_to_sync(self.channel_layer.group_discard)(
                self.room_group_name,
                self.channel_name
            )


    def receive(self, text_data):

        try:
            data = json.loads(text_data)

        except json.JSONDecodeError:
            self.send_error("Invalid JSON format.")
            return

        # Only accept chat messages
        if data.get("type") != "chat_message":
            self.send_error("Invalid message type.")
            return

        content = data.get("message", "")

        if not isinstance(content, str):
            self.send_error("Invalid message content.")
            return

        content = content.strip()

        if not content:
            self.send_error("Message cannot be empty.")
            return

        if len(content) > 5000:
            self.send_error("Message exceeds 5000 characters.")
            return

        # Get receiver
        receiver = User.objects.filter(
            pk=self.receiver_id
        ).first()

        if receiver is None:
            self.send_error("Receiver not found.")
            return

        # Save message to database
        inquiry = Inquiry.objects.create(
            sender=self.user,
            receiver=receiver,
            content=content,
            content_type="TEXT"
            )

        # Create notification
        notification = Notification.objects.create(
                user=receiver,
                content=f"New message from {self.user.username}"
                )

# Send notification to receiver's notification group
        async_to_sync(self.channel_layer.group_send)(
                f"notification_{receiver.id}",
                {
                    "type": "send_notification",
                    "notification": {
                        "id": notification.id,
                        "content": notification.content,
                        "timestamp": notification.timestamp.isoformat(),
                        }
                    }
                )

        # Prepare message data
        message_data = self.serialize_inquiry(inquiry)

        # Broadcast to both participants
        async_to_sync(self.channel_layer.group_send)(
                self.room_group_name,
                {
                    "type": "chat.message",
                    "message": message_data
                    }
                )


    def chat_message(self, event):

        self.send(text_data=json.dumps({
            "type": "chat_message",
            "message": event["message"]
            }))


    def serialize_inquiry(self, inquiry):

        return {
                "id": inquiry.id,
                "sender_id": inquiry.sender_id,
                "receiver_id": inquiry.receiver_id,
                "senderName": (
                    inquiry.sender.get_full_name()
                    or inquiry.sender.username
                    ),
                "receiverName": (
                    inquiry.receiver.get_full_name()
                    or inquiry.receiver.username
                    ),
                "content": inquiry.content,
                "content_type": inquiry.content_type,
                "timestamp": inquiry.timestamp.isoformat(),
                }


    def send_error(self, message):

        self.send(text_data=json.dumps({
            "type": "error",
            "message": message
            }))

class NotificationConsumer(WebsocketConsumer):

    def connect(self):

        self.user = self.scope["user"]

        if not self.user.is_authenticated:
            self.close()
            return

        # Each user has their own notification group
        self.notification_group_name = (
            f"notification_{self.user.id}"
        )

        async_to_sync(self.channel_layer.group_add)(
            self.notification_group_name,
            self.channel_name
        )

        self.accept()


    def disconnect(self, close_code):

        if hasattr(self, "notification_group_name"):

            async_to_sync(self.channel_layer.group_discard)(
                self.notification_group_name,
                self.channel_name
            )


    def send_notification(self, event):

        self.send(text_data=json.dumps({
            "type": "notification",
            "notification": event["notification"]
        }))
