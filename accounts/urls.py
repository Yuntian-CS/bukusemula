from django.urls import path
from . import views
from .views import (
        ActivateView,
        ChangeEmailActivateView,
        ChangeEmailView,
        ChangePasswordView,
        ChangeProfileView,
        LogInView,
        LogOut,
        ResendActivationCodeView,
        RestorePasswordConfirmView,
        RestorePasswordDoneView,
        RestorePasswordView,
        SignUpView,
        account_index,
        DeactivateView,
        profileIndex,
        )

app_name = "accounts"

urlpatterns = [
        path("", account_index, name="index"),
        path("log-in/", LogInView.as_view(), name="log_in"),
        path("log-out/", LogOut, name="log_out"),
        path(
            "resend/activation-code/",
            ResendActivationCodeView.as_view(),
            name="resend_activation_code",
            ),
        path("sign-up/", SignUpView.as_view(), name="sign_up"),
        path("activate/<code>/", ActivateView.as_view(), name="activate"),
        path("deactivate/", DeactivateView.as_view(), name="deactivate"),
        path("restore/password/", RestorePasswordView.as_view(), name="restore_password"),
        path(
            "restore/password/done/",
            RestorePasswordDoneView.as_view(),
            name="restore_password_done",
            ),
        path(
            "restore/<uidb64>/<token>/",
            RestorePasswordConfirmView.as_view(),
            name="restore_password_confirm",
            ),
        path("change/profile/", ChangeProfileView.as_view(), name="change_profile"),
        path("locations/search/", views.location_search, name="location_search"),
        path("change/password/", ChangePasswordView.as_view(), name="change_password"),
        path("change/email/", ChangeEmailView.as_view(), name="change_email"),
        path(
            "change/email/<code>/",
            ChangeEmailActivateView.as_view(),
            name="change_email_activation",
            ),
        path("profile/", profileIndex, name="profile_index")
        ]
