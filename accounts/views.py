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
from django.urls import reverse_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic import FormView, View
from django.views.generic.base import TemplateView
from django.db.models import Prefetch

from .forms import (
        ChangeEmailForm,
        ChangeProfileForm,
        ResendActivationCodeViaEmailForm,
        RestorePasswordForm,
        SignInViaEmailForm,
        SignUpForm,
        )
from .models import Activation, UserDetail
from books.models import Book, BookImage
import uuid
from .utils import (
        send_activation_change_email,
        send_activation_email,
        send_forgotten_username_email,
        send_reset_password_email,
        )


class GuestOnlyView(View):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(settings.LOGIN_REDIRECT_URL)

        return super().dispatch(request, *args, **kwargs)


class LogInView(GuestOnlyView, FormView):
    template_name = "accounts/log_in.html"
    form_class = SignInViaEmailForm

    @method_decorator(sensitive_post_parameters("password"))
    @method_decorator(csrf_protect)
    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        request.session.set_test_cookie()
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        request = self.request

        if request.session.test_cookie_worked():
            request.session.delete_test_cookie()

        if settings.USE_REMEMBER_ME and not form.cleaned_data["remember_me"]:
            request.session.set_expiry(0)

        login(request, form.user_cache)

        redirect_to = request.POST.get(
                REDIRECT_FIELD_NAME,
                request.GET.get(REDIRECT_FIELD_NAME)
                )

        if not redirect_to:
            redirect_to = "/"

        if is_safe_url(
                redirect_to,
                allowed_hosts=request.get_host(),
                require_https=request.is_secure()
                ):
            return redirect(redirect_to)

        return redirect(settings.LOGIN_REDIRECT_URL)

class SignUpView(GuestOnlyView, FormView):
    template_name = "accounts/sign_up.html"
    form_class = SignUpForm

    def form_valid(self, form):
        request = self.request
        user = form.save(commit=False)

        user.username = form.cleaned_data["username"]
        user.is_active = not settings.ENABLE_USER_ACTIVATION
        user.save()

        code = get_random_string(20) if settings.ENABLE_USER_ACTIVATION else ""

        UserDetail.objects.create(
                user=user,
                email=user.email,
                )

        Activation.objects.create(
                user = user,
                code = code,
                )

        if settings.ENABLE_USER_ACTIVATION:
            send_activation_email(request, user.email, code)
            messages.success(
                    request,
                    _("You are signed up. Follow the link sent to your email to activate your account.")
                    )
        else:
            login(request, authenticate(
                username=user.username,
                password=form.cleaned_data["password1"]
                ))
            messages.success(request, _("You are successfully signed up!"))

        return redirect("index")

class ActivateView(View):
    @staticmethod
    def get(request, code):
        act = get_object_or_404(Activation, code=code)

        # Activate profile
        user: User = act.user
        user.is_active = True
        user.save()

        # Remove the activation record
        act.delete()

        messages.success(request, _("You have successfully activated your account!"))

        return redirect("accounts:log_in")


class DeactivateView(LoginRequiredMixin, View):

    def post(self, request, *args, **kwargs):

        # Get currently logged-in user
        user = request.user

        # Deactivate account
        user.is_active = False
        user.save(update_fields=["is_active"])

        # Log out user
        logout(request)

        # Display confirmation message
        messages.success(
                request,
                _("Your account has been successfully deactivated.")
                )

        return redirect("accounts:log_in")

class ResendActivationCodeView(GuestOnlyView, FormView):
    template_name = "accounts/resend_activation_code.html"
    form_class = ResendActivationCodeViaEmailForm

    def form_valid(self, form):
        user: User = form.user_cache

        activation: Activation | None = Activation.objects.filter(user=user).first()
        if activation:
            activation.delete()

        code = get_random_string(length=20)

        act = Activation()
        act.code = code
        act.user = user
        act.save()

        send_activation_email(self.request, user.email, code)

        messages.success(
            self.request,
            _("A new activation code has been sent to your email address."),
        )

        return redirect("accounts:resend_activation_code")

class RestorePasswordView(GuestOnlyView, FormView):
    template_name = "accounts/restore_password.html"
    form_class = RestorePasswordForm

    def form_valid(self, form):
        user: User = form.user_cache
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))

        if isinstance(uid, bytes):
            uid = uid.decode()

        send_reset_password_email(self.request, user.email, token, uid)

        return redirect("accounts:restore_password_done")

class ChangeProfileView(LoginRequiredMixin, FormView):
    template_name = "accounts/profile/change_profile.html"
    form_class = ChangeProfileForm
    success_url = reverse_lazy("accounts:profile_index")

    def get_profile(self):
        profile, _ = UserDetail.objects.get_or_create(user=self.request.user)
        return profile

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.get_profile()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        user = self.request.user
        profile = self.get_profile()

        initial["username"] = user.username
        initial["study_field"] = profile.study_field
        return initial
    def form_valid(self, form):
        user = self.request.user

        new_username = form.cleaned_data.get("username")
        if new_username and new_username != user.username:
            user.username = new_username
            user.save(update_fields=["username"])

        user_detail = form.save(commit=False)
        user_detail.user = user
        user_detail.save()
        form.save_m2m()

        messages.success(self.request, _("Profile data has been successfully updated."))
        return redirect("accounts:profile_index")

class ChangeEmailView(FormView, LoginRequiredMixin):
    template_name = "accounts/profile/change_email.html"
    form_class = ChangeEmailForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        user = self.request.user
        if isinstance(user, AnonymousUser):
            return initial
        initial["email"] = user.email
        return initial

    def form_valid(self, form):
        user = self.request.user
        if isinstance(user, AnonymousUser):
            return redirect("index")

        email = form.cleaned_data["email"]

        if settings.ENABLE_ACTIVATION_AFTER_EMAIL_CHANGE:
            code = get_random_string(length=20)

            act = Activation()
            act.code = code
            act.user = user
            act.email = email
            act.save()

            send_activation_change_email(self.request, email, code)

            messages.success(
                self.request,
                _(
                    "To complete the change of email address, click on the link sent to it."
                ),
            )
        else:
            user.email = email
            user.save()

            messages.success(self.request, _("Email successfully changed."))

        return redirect("accounts:change_email")


class ChangeEmailActivateView(View):
    @staticmethod
    def get(request, code):
        act = get_object_or_404(Activation, code=code)

        # Change the email
        user: User = act.user
        user.email = act.email
        user.save()

        # Remove the activation record
        act.delete()

        messages.success(request, _("You have successfully changed your email!"))

        return redirect("accounts:change_email")



class ChangePasswordView(BasePasswordChangeView):
    template_name = "accounts/profile/change_password.html"

    def form_valid(self, form):
        # Change the password
        user = form.save()

        # Re-authentication
        login(self.request, user)

        messages.success(self.request, _("Your password was changed."))

        return redirect("accounts:change_password")


class RestorePasswordConfirmView(BasePasswordResetConfirmView):
    template_name = "accounts/restore_password_confirm.html"

    def form_valid(self, form):
        # Change the password
        form.save()

        messages.success(
                self.request,
                _("Your password has been set. You may go ahead and log in now."),
                )

        return redirect("accounts:log_in")


class RestorePasswordDoneView(BasePasswordResetDoneView):
    template_name = "accounts/restore_password_done.html"

def LogOut(request):
    logout(request)
    return redirect("index")


@login_required
def account_index(request):

    # Retrieve all books belonging to logged-in user
    my_books = (
            Book.objects.filter(
                user=request.user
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

    # Total listings including drafts
    total_listed = my_books.count()

    # Published listings only
    published_books = my_books.filter(
            is_published = True
            ).count()

    context = {
            "my_books": my_books,
            "total_listed": total_listed,
            "published_books": published_books,
            "orders": [],
            }

    return render(
            request,
            "accounts/index.html",
            context
            )

@login_required
def profileIndex(request):
    return render(request, "accounts/profile/index.html")

