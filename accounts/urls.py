from django.urls import path
from . import views
from .views import (
        ActivateView,
        ChangeEmailActivateView,
        ChangeEmailView,
        ChangePasswordView,
        ChangeProfileView,
        LogInView,
        LogOutConfirmView,
        LogOutView,
        RemindUsernameView,
        ResendActivationCodeView,
        RestorePasswordConfirmView,
        RestorePasswordDoneView,
        RestorePasswordView,
        SignUpView,
        IndexView,
        #userdetail
        UserDetailView,
        account_index,
        DeactivateView,
        )

app_name = "accounts"

urlpatterns = [
        path("", account_index, name="index"),
        path("log-in/", LogInView.as_view(), name="log_in"),
        path("log-out/confirm/", LogOutConfirmView.as_view(), name="log_out_confirm"),
        path("log-out/", LogOutView.as_view(), name="log_out"),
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
        path("remind/username/", RemindUsernameView.as_view(), name="remind_username"),
        path("change/profile/", ChangeProfileView.as_view(), name="change_profile"),
        path("change/password/", ChangePasswordView.as_view(), name="change_password"),
        path("change/email/", ChangeEmailView.as_view(), name="change_email"),
        path(
            "change/email/<code>/",
            ChangeEmailActivateView.as_view(),
            name="change_email_activation",
            ),
        # User profile management
        path(
            "profile/",
            views.MyProfileView.as_view(),
            name="profile"
            ),

        # Public user profile
        path(
            "<int:uuid>/",
            views.UserDetailView.as_view(),
            name="user_detail"
            ),
        ]
