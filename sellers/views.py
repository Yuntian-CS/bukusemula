from django.shortcuts import render
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import REDIRECT_FIELD_NAME, authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import AnonymousUser, User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import (
        LogoutView as BaseLogoutView,
        )
from django.contrib.auth.views import (
        PasswordChangeView as BasePasswordChangeView,
        )
from django.contrib.auth.views import (
        PasswordResetConfirmView as BasePasswordResetConfirmView,
        )
from django.contrib.auth.views import (
        PasswordResetDoneView as BasePasswordResetDoneView,
        )
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import get_random_string
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes
from django.utils.http import url_has_allowed_host_and_scheme as is_safe_url
from django.utils.http import urlsafe_base64_encode
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic import FormView, View
from django.views.generic.base import TemplateView
from django.db.models import Prefetch

from accounts.models import UserDetail
from books.models import Book, BookImage
import uuid

# Create your views here.

class SellerProfileView(TemplateView):

    template_name = "accounts/user_detail.html"

    def get_context_data(self, **kwargs):

        context = super().get_context_data(**kwargs)

        # Retrieve user profile
        user_detail = get_object_or_404(
                UserDetail.objects.select_related("user"),
                uuid=self.kwargs["uuid"]
                )

        # Retrieve published books belonging to this user
        user_books = (
                Book.objects.filter(
                    user=user_detail.user,
                    is_published=True
                    )
                .select_related(
                    "user",
                    "user__userdetail"
                    )
                .prefetch_related(
                    Prefetch(
                        "images",
                        queryset=BookImage.objects.order_by(
                            "-is_primary",
                            "uploaded_at"
                            )
                        )
                    )
                .order_by("-pub_date")
                )

        # Listing statistics
        total_listed = user_books.count()

        # Currently, PUBLISHED is the only available listing status.
        available_books = total_listed

        context["profile"] = user_detail
        context["profile_user"] = user_detail.user

        context["user_books"] = user_books

        context["total_listed"] = total_listed
        context["available_books"] = available_books

        return context


