from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.http import HttpResponseBadRequest, JsonResponse, HttpResponseRedirect
from django.core.files.storage import default_storage
from django.utils.translation import gettext as _

import json
import os
import uuid
from .models import Inquiry, Notification
from books.models import Book, BookImage

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_EXTENSIONS = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        }
VALID_CONTENT_TYPES = {key for key, _ in Inquiry.CONTENT_TYPE}

def broadcast_inquiry(inquiry, event_type="chat.message"):

    user_ids = sorted([
        inquiry.sender_id,
        inquiry.receiver_id
        ])

    room_group_name = f"chat_{user_ids[0]}_{user_ids[1]}"

    channel_layer = get_channel_layer()

    async_to_sync(channel_layer.group_send)(
            room_group_name,
            {
                "type": event_type,
                "message": _serialize_inquiry(inquiry)
                }
            )

def create_notification(inquiry):
    # Format notification text
    if inquiry.content_type == "TEXT":
        message = _("%(username)s: %(content)s") % {
                "username": inquiry.sender.username,
                "content": inquiry.content,
                }
    elif inquiry.content_type == "IMAGE":
        message = _("%(username)s sent an image.") % {
                "username": inquiry.sender.username,
                }
    else:
        message = _("%(username)s sent a message (%(content_type)s).") % {
                "username": inquiry.sender.username,
                "content_type": inquiry.get_content_type_display(),
                }

    # Notify the receiver, not the sender
    notification = Notification.objects.create(
            user=inquiry.receiver,
            content=message,
            )

    # Send real-time notification through Channels
    channel_layer = get_channel_layer()
    if channel_layer is not None:
        async_to_sync(channel_layer.group_send)(
                f"notification_{inquiry.receiver_id}",
                {
                    "type": "send_notification",
                    "notification": {
                        "id": notification.id,
                        "content": notification.content,
                        "timestamp": notification.timestamp.isoformat(),
                        },
                    },
                )

    return notification

# Create your views here.
@login_required
def index(request):
    user_inquiries = Inquiry.objects.filter(
            Q(sender=request.user) | Q(receiver=request.user)
            ).select_related("sender", "receiver").order_by("-timestamp")

    seen_ids = set()
    seen_ids.add(request.user.id)
    conversations = []
    for inquiry in user_inquiries:
        partner = inquiry.receiver if inquiry.sender == request.user else inquiry.sender
        if partner.id not in seen_ids:
            seen_ids.add(partner.id)
            conversations.append({
                "partner": partner,
                "last_inquiry": inquiry,
                })

    # Determine active conversation (?user=<id> or default to most recent)
    partner_id = request.GET.get("user")
    receiver = None
    if partner_id:
        receiver = get_object_or_404(User, pk=partner_id)
    elif conversations:
        receiver = conversations[0]["partner"]

    # Fetch thread inquiries in chronological order
    thread_inquiries = []
    if receiver:
        thread_inquiries = Inquiry.objects.filter(
                Q(sender=request.user, receiver=receiver)
                | Q(sender=receiver, receiver=request.user)
                ).order_by("timestamp")

    return render(request, "chats/index.html", {
        "conversations": conversations,
        "receiver": receiver,
        "inquiries": thread_inquiries,
        })


@login_required
def negotiate(request):
    owner_id = request.GET.get("ownerId", 0)
    book_id = request.GET.get("sourceBookId", 0)
    if int(owner_id) == request.user.id:
        messages.error(request, _("You are the owner!"))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER'))
    try:
        owner = User.objects.filter(pk=owner_id).first()
        book = Book.objects.filter(pk=book_id).first()
        inquiry = Inquiry(
                sender=request.user,
                receiver=owner,
                content=_("Hello, I'm willing to buy book %(title)s, is it still available?") % {
                    "title": book.title,
                    },
                )
        inquiry.save()

        # Notify book owner
        create_notification(inquiry)

        messages.success(request, _("Successfully established connection."))
    #except IntegrityError:
    #    messages.error(request, _("No ownerId or bookId attached."))
    except ValueError:
        owner = None
        book = None
        messages.error(request, _("Wrong ownerId or bookId value."))
    except AttributeError:
        messages.error(request, _("The owner or the book does not exist."))

    return redirect("chats:index")

def _resolve_receiver(raw_receiver_id, current_user):
    try:
        receiver_pk = int(raw_receiver_id)
    except (TypeError, ValueError):
        return JsonResponse({"error": _("Invalid receiverId.")}, status=400)

    if receiver_pk == current_user.id:
        return JsonResponse({"error": _("Cannot send an inquiry to yourself.")}, status=400)

    receiver = User.objects.filter(pk=receiver_pk).first()
    if receiver is None:
        return JsonResponse({"error": _("Receiver not found.")}, status=404)

    return receiver


def _serialize_inquiry(inquiry, status=None):
    data = {
            "id": inquiry.id,
            "sender_id": inquiry.sender_id,
            "receiver_id": inquiry.receiver_id,
            "content": inquiry.content,
            "content_type": inquiry.content_type,
            "timestamp": inquiry.timestamp.isoformat(),
            }
    if status:
        data["status"] = status
    return data


@login_required
def inquiries(request):
    # request.is_ajax() was removed in Django 4.0
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if not is_ajax:
        return HttpResponseBadRequest(_("Invalid request"))

    if request.method == "GET":
        rows = (
                Inquiry.objects.filter(Q(sender=request.user) | Q(receiver=request.user))
                .select_related("sender", "receiver")
                .order_by("-id")
                )
        data = [
                {
                    "id": inq.id,
                    "sender_id": inq.sender_id,
                    "receiver_id": inq.receiver_id,
                    "senderName": inq.sender.get_full_name() or inq.sender.username,
                    "receiverName": inq.receiver.get_full_name() or inq.receiver.username,
                    "content": inq.content,
                    "content_type": inq.content_type,
                    "timestamp": inq.timestamp.isoformat(),
                    }
                for inq in rows
                ]
        return JsonResponse({"context": data})

    if request.method == "POST":
        # Image upload branch (FormData / multipart/form-data)
        if request.content_type and request.content_type.startswith("multipart/form-data"):
            image_file = request.FILES.get("image")
            receiver_id = request.POST.get("receiverId")

            if not image_file or not receiver_id:
                return JsonResponse({"error": _("Image and receiverId are required.")}, status=400)

            receiver = _resolve_receiver(receiver_id, request.user)
            if isinstance(receiver, JsonResponse):
                return receiver

            ext = ALLOWED_IMAGE_EXTENSIONS.get(image_file.content_type)
            if not ext:
                return JsonResponse({"error": _("Only JPG and PNG images are allowed.")}, status=400)

            if image_file.size > MAX_IMAGE_BYTES:
                return JsonResponse({"error": _("Image must be 5 MB or smaller.")}, status=400)

            # Use a generated filename and mapped extension rather than trusting image_file.name
            saved_path = default_storage.save(f"inquiries/{uuid.uuid4().hex}{ext}", image_file)
            image_url = default_storage.url(saved_path)

            inquiry = Inquiry.objects.create(
                    sender=request.user,
                    receiver=receiver,
                    content=image_url,
                    content_type="IMAGE",
                    )
            #create notification
            create_notification(inquiry)
            # Broadcast image message to both participants
            broadcast_inquiry(inquiry)

            return JsonResponse(
                    _serialize_inquiry(inquiry, status=_("Inquiry added!")),
                    status=201
                    )

        # Text / JSON branch
        try:
            data = json.loads(request.body)
        except (TypeError, ValueError):
            return JsonResponse({"error": _("Invalid JSON body.")}, status=400)

        payload = data.get("payload") if isinstance(data, dict) else None
        if not isinstance(payload, dict):
            return JsonResponse({"error": _("Missing payload.")}, status=400)

        receiver = _resolve_receiver(payload.get("receiverId"), request.user)
        if isinstance(receiver, JsonResponse):
            return receiver

        content = str(payload.get("content", "")).strip()
        if not content:
            return JsonResponse({"error": _("Content cannot be empty.")}, status=400)
        if len(content) > 5000:
            return JsonResponse({"error": _("Content exceeds 5000 characters.")}, status=400)

        content_type = payload.get("content_type", "TEXT")
        if content_type not in VALID_CONTENT_TYPES:
            return JsonResponse({"error": _("Invalid content_type.")}, status=400)

        inquiry = Inquiry.objects.create(
                sender=request.user,  # Always trust the authenticated user, not client senderId
                receiver=receiver,
                content=content,
                content_type=content_type,
                )

        # Generate notification for receiver
        create_notification(inquiry)

        return JsonResponse(_serialize_inquiry(inquiry, status=_("Inquiry added!")), status=201)

    return JsonResponse({"error": _("Invalid request method.")}, status=405)


@login_required
def inquiry(request, inquiryId):
    # request.is_ajax() is deprecated since django 3.1
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    if is_ajax:
        inquiry = get_object_or_404(
                Inquiry,
                id=inquiryId,
                sender=request.user
                )
        if inquiry.content_type != "TEXT":
            messages.error(request, _("Only text messages can be edited."))
            return HttpResponseBadRequest(_('Invalid request'))
        if request.method == 'PUT':
            data = json.load(request)
            updated_values = data.get('payload')
            inquiry.content = updated_values['content']
            inquiry.save()
            broadcast_inquiry(inquiry, event_type="chat.update")
            return JsonResponse({'status': _('Inquiry updated!')})

        if request.method == 'DELETE':
            deleted_id = inquiry.id

            inquiry.delete()

            broadcast_inquiry_delete(
                    deleted_id,
                    request.user,
                    receiver_id
                    )
            return JsonResponse({'status': _('Inquiry deleted!')})
        return JsonResponse({'status': _('Invalid request')}, status=400)
    else:
        return HttpResponseBadRequest(_('Invalid request'))

@login_required
def testAjax(request):
    return render(request, "chats/test.html", {
        "user": request.user,
        })


def channel(request):
    return render(request, "chats/channel.html")

def room(request, room_name):
    return render(request, "chats/room.html", {"room_name": room_name })
