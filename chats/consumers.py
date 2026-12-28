"""Synchronous Django Channels consumers for the WebSocket-only chat UI."""
import base64
import binascii
import json
import logging
from io import BytesIO
from uuid import uuid4

from asgiref.sync import async_to_sync
from channels.generic.websocket import WebsocketConsumer
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q
from PIL import Image, UnidentifiedImageError

from .models import Inquiry, Notification

logger = logging.getLogger(__name__)
User = get_user_model()
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_FRAME_BYTES = 4 * ((MAX_IMAGE_BYTES + 2) // 3) + 16 * 1024
MAX_IMAGE_PIXELS = 20_000_000


class ChatConsumer(WebsocketConsumer):
    def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            self.close(code=4401)
            return

        # /ws/chat/ subscribes to the inbox without selecting a recipient.
        raw_receiver = self.scope["url_route"]["kwargs"].get("receiver_id")
        self.receiver_id = None
        if raw_receiver is not None:
            try:
                self.receiver_id = int(raw_receiver)
            except (TypeError, ValueError):
                self.close(code=4400)
                return
            if (
                    self.receiver_id == self.user.pk
                    or not User.objects.filter(pk=self.receiver_id).exists()
                    ):
                self.close(code=4404)
                return

        # Every open socket receives only events for its authenticated user.
        self.user_group = f"chat_user_{self.user.pk}"
        async_to_sync(self.channel_layer.group_add)(
                self.user_group, self.channel_name
                )
        self.accept()

    def disconnect(self, close_code):
        if hasattr(self, "user_group"):
            async_to_sync(self.channel_layer.group_discard)(
                    self.user_group, self.channel_name
                    )

    def receive(self, text_data=None, bytes_data=None):
        request_id = None
        try:
            if not isinstance(text_data, str) or len(text_data) > MAX_FRAME_BYTES:
                raise ValueError("Invalid or oversized message.")
            data = json.loads(text_data)
            if not isinstance(data, dict):
                raise ValueError("Invalid message format.")
            request_id = data.get("requestId")
            if request_id is not None and (
                    not isinstance(request_id, str) or len(request_id) > 128
                    ):
                request_id = None
                raise ValueError("Invalid request ID.")

            kind = data.get("type")
            if kind == "get_history":
                self.get_history()
                return

            if kind not in (
                    "chat_message", "chat_image", "chat_edit", "chat_delete"
                    ):
                raise ValueError("Invalid message type.")
            if self.receiver_id is None:
                raise ValueError("Open a conversation first.")

            if kind == "chat_message":
                content = self.validate_text(data.get("message"))
                self.create_inquiry(content, "TEXT", request_id)
            elif kind == "chat_image":
                self.create_image(data, request_id)
            elif kind == "chat_edit":
                self.edit_inquiry(data, request_id)
            elif kind == "chat_delete":
                self.delete_inquiry(data, request_id)

        except (ValueError, json.JSONDecodeError) as exc:
            self.send_error(str(exc), request_id)
        except Exception:
            logger.exception("Chat command failed for user %s", self.user.pk)
            self.send_error(
                    "Chat request could not be confirmed. Reopen the conversation "
                    "and check its history before retrying.",
                    request_id,
                    )

    def get_history(self):
        inquiries = (
                Inquiry.objects.filter(
                    Q(sender_id=self.user.pk) | Q(receiver_id=self.user.pk)
                    )
                .select_related(
                    "sender",
                    "receiver",
                    "sender__userdetail",
                    "receiver__userdetail",
                    )
                .order_by("timestamp", "pk")
                )
        self.send_json({
            "type": "chat_history",
            "messages": [self.serialize_inquiry(item) for item in inquiries],
            })

    @staticmethod
    def validate_text(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Message cannot be empty.")
        value = value.strip()
        if len(value) > 5000:
            raise ValueError("Message exceeds 5000 characters.")
        return value

    def create_inquiry(self, content, content_type, request_id):
        receiver = User.objects.filter(pk=self.receiver_id).first()
        if receiver is None:
            raise ValueError("Receiver not found.")

        with transaction.atomic():
            inquiry = Inquiry.objects.create(
                    sender=self.user,
                    receiver=receiver,
                    content=content,
                    content_type=content_type,
                    )
            notification = Notification.objects.create(
                    user=receiver,
                    content=f"{inquiry.sender.username}: {inquiry.content}",
                    )
        # Storage has committed before either event is published.
        self.publish_message(inquiry, notification, request_id)

    def publish_message(self, inquiry, notification, request_id):
        self.broadcast(
                inquiry.receiver_id,
                {"type": "chat_message", "message": self.serialize_inquiry(inquiry)},
                request_id,
                )
        try:
            async_to_sync(self.channel_layer.group_send)(
                    f"notification_{inquiry.receiver_id}",
                    {
                        "type": "send_notification",
                        "notification": {
                            "id": notification.pk,
                            "content": notification.content,
                            "timestamp": notification.timestamp.isoformat(),
                            },
                        },
                    )
        except Exception:
            # The chat is already persisted. Do not report its send as failed
            # just because notification delivery was temporarily unavailable.
            logger.exception("Could not deliver notification %s", notification.pk)

    def create_image(self, data, request_id):
        encoded = data.get("image")
        mime = data.get("mimeType")
        permitted = {"image/jpeg": ("JPEG", "jpg"), "image/png": ("PNG", "png")}
        if not isinstance(mime, str) or mime not in permitted:
            raise ValueError("Only JPG and PNG images are allowed.")
        if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_IMAGE_BYTES + 2) // 3):
            raise ValueError("Image must be 5 MB or smaller.")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid image data.") from None
        if not raw or len(raw) > MAX_IMAGE_BYTES:
            raise ValueError("Image must be 5 MB or smaller.")

        expected_format, extension = permitted[mime]
        try:
            with Image.open(BytesIO(raw)) as image:
                if image.format != expected_format or image.width * image.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Unsupported image format or dimensions.")
                image.verify()
            with Image.open(BytesIO(raw)) as image:
                image.load()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise ValueError("Invalid or damaged image.") from None

        receiver = User.objects.filter(pk=self.receiver_id).first()
        if receiver is None:
            raise ValueError("Receiver not found.")

        # Use a generated name (never trust a browser-provided filename).
        path = default_storage.save(
                f"inquiries/{uuid4().hex}.{extension}", ContentFile(raw)
                )
        try:
            with transaction.atomic():
                inquiry = Inquiry.objects.create(
                        sender=self.user,
                        receiver=receiver,
                        content=path,
                        content_type="IMAGE",
                        )
                notification = Notification.objects.create(
                        user=receiver,
                        content=f"{inquiry.sender.username} sent an image",
                        )
        except Exception:
            # Only remove the file when database persistence has failed.
            default_storage.delete(path)
            raise
        self.publish_message(inquiry, notification, request_id)

    def owned_inquiry(self, data):
        value = data.get("id")
        if not isinstance(value, (str, int)) or isinstance(value, bool):
            raise ValueError("Invalid inquiry ID.")
        try:
            inquiry_id = int(value)
        except (TypeError, ValueError):
            raise ValueError("Invalid inquiry ID.") from None
        if not 0 < inquiry_id <= 9223372036854775807:
            raise ValueError("Invalid inquiry ID.")
        inquiry = (
                Inquiry.objects.select_for_update()
                .select_related("sender", "receiver")
                .filter(
                    pk=inquiry_id,
                    sender_id=self.user.pk,
                    receiver_id=self.receiver_id,
                    ).first()
                )
        if inquiry is None:
            raise ValueError("Inquiry not found or permission denied.")
        return inquiry

    def edit_inquiry(self, data, request_id):
        content = self.validate_text(data.get("content"))
        with transaction.atomic():
            inquiry = self.owned_inquiry(data)
            if inquiry.content_type != "TEXT":
                raise ValueError("Only text inquiries can be edited.")
            inquiry.content = content
            inquiry.save(update_fields=["content"])
            payload = self.serialize_inquiry(inquiry)
        self.broadcast(
                inquiry.receiver_id,
                {"type": "chat_updated", "message": payload},
                request_id,
                )

    def delete_inquiry(self, data, request_id):
        with transaction.atomic():
            inquiry = self.owned_inquiry(data)
            inquiry_id = inquiry.pk
            receiver_id = inquiry.receiver_id
            inquiry.delete()
        # Media cleanup is intentionally separate: existing file paths may be shared.
        self.broadcast(
                receiver_id,
                {"type": "chat_deleted", "id": inquiry_id},
                request_id,
                )

    def broadcast(self, receiver_id, payload, request_id):
        # Use both authenticated participants' inbox groups (not a room-only
        # group), so messages from other conversations update the sidebar.
        event = {
                "type": "deliver_chat_event",
                "payload": payload,
                "origin": self.channel_name,
                "request_id": request_id,
                }
        for user_id in {self.user.pk, receiver_id}:
            async_to_sync(self.channel_layer.group_send)(
                    f"chat_user_{user_id}", event
                    )

    def deliver_chat_event(self, event):
        payload = dict(event["payload"])
        # Do not expose another socket's request ID. The originating socket
        # alone gets the correlation ID used to confirm a pending command.
        if event.get("origin") == self.channel_name and event.get("request_id"):
            payload["requestId"] = event["request_id"]
        self.send_json(payload)

    @staticmethod
    def get_picture(user):
        detail = getattr(user, "userdetail", None)

        if detail and detail.picture:
            return detail.picture.url

        return ""

    def serialize_inquiry(self, inquiry):
        return {
                "id": inquiry.pk,
                "sender_id": inquiry.sender_id,
                "receiver_id": inquiry.receiver_id,
                "senderName": inquiry.sender.get_full_name() or inquiry.sender.username,
                "receiverName": inquiry.receiver.get_full_name() or inquiry.receiver.username,
                "senderPicture": self.get_picture(inquiry.sender),
                "receiverPicture": self.get_picture(inquiry.receiver),
                "content": str(inquiry.content),
                "content_type": inquiry.content_type,
                "timestamp": inquiry.timestamp.isoformat(),
                }

    def send_json(self, payload):
        self.send(text_data=json.dumps(payload))

    def send_error(self, message, request_id=None):
        self.send_json({
            "type": "error",
            "message": message,
            "requestId": request_id,
            })


class NotificationConsumer(WebsocketConsumer):
    def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            self.close()
            return
        self.notification_group_name = f"notification_{self.user.pk}"
        async_to_sync(self.channel_layer.group_add)(
                self.notification_group_name,
                self.channel_name,
                )
        self.accept()

    def disconnect(self, close_code):
        if hasattr(self, "notification_group_name"):
            async_to_sync(self.channel_layer.group_discard)(
                    self.notification_group_name,
                    self.channel_name,
                    )

    def send_notification(self, event):
        self.send(text_data=json.dumps({
            "type": "notification",
            "notification": event["notification"],
            }))
