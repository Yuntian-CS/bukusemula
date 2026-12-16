from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages

from .models import Inquiry, Notification
from books.models import Book, BookImage

# Create your views here.
@login_required
def index(request):
    # Handle sending a new inquiry
    if request.method == "POST":
        receiver_id = request.POST.get("receiver_id")
        content = request.POST.get("content", "").strip()
        if receiver_id and content:
            receiver = get_object_or_404(User, pk=receiver_id)
            Inquiry.objects.create(
                    sender=request.user,
                    receiver=receiver,
                    content=content,
                    )
            return redirect(f"{request.path}?user={receiver.id}")

    # Find all users the current user has exchanged inquiries with
    user_inquiries = Inquiry.objects.filter(
            Q(sender=request.user) | Q(receiver=request.user)
            ).select_related("sender", "receiver").order_by("-timestamp")

    seen_ids = set()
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
    active_partner = None
    if partner_id:
        active_partner = get_object_or_404(User, pk=partner_id)
    elif conversations:
        active_partner = conversations[0]["partner"]

    # Fetch thread inquiries in chronological order
    thread_inquiries = []
    if active_partner:
        thread_inquiries = Inquiry.objects.filter(
                Q(sender=request.user, receiver=active_partner)
                | Q(sender=active_partner, receiver=request.user)
                ).order_by("timestamp")

    return render(request, "chats/index.html", {
        "conversations": conversations,
        "active_partner": active_partner,
        "inquiries": thread_inquiries,
        })


@login_required
def negotiate(request):
    owner_id = request.GET.get("ownerId", 0)
    book_id = request.GET.get("sourceBookId", 0)
    try:
        owner = User.objects.filter(pk=owner_id).first()
        book = Book.objects.filter(pk=book_id).first()
        inquiry = Inquiry(
                sender=request.user,
                receiver=owner,
                content=f"Hello, I'm willing to buy book {book.title}, is it still available?",
                )
        inquiry.save()
        messages.success(request, "Successfully established connection.")
    #except IntegrityError:
    #    messages.error(request, "No ownerId or bookId attached.")
    except ValueError:
        owner = None
        book = None
        messages.error(request, "Wrong ownerId or bookId value.")
    except AttributeError:
        messages.error(request, "The owner or the book does not exist.")

    return redirect("chats:index")
