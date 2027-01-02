from unittest.mock import patch

from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.messages import get_messages
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from books.models import Book

from .models import Activation, UserDetail
from decimal import Decimal

TEST_USERNAME = "testuser"
TEST_EMAIL = "ock160z3sw@tanpony.com"
TEST_PASSWORD = '6>"Dzu%nJs@+qMh'


class BaseAccountsTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
                username=TEST_USERNAME,
                email=TEST_EMAIL,
                password=TEST_PASSWORD,
                is_active=True,
                )
        cls.user_detail = UserDetail.objects.create(user=cls.user)

    def login_user(self):
        self.client.force_login(
                self.user,
                backend="django.contrib.auth.backends.ModelBackend",
                )


class LogInViewTests(BaseAccountsTestCase):
    def setUp(self):
        self.url = reverse("accounts:log_in")

    def test_get_renders_template_and_sets_test_cookie(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/log_in.html")
        self.assertIn(self.client.session.TEST_COOKIE_NAME, self.client.session)

    @override_settings(LOGIN_REDIRECT_URL="/")
    def test_authenticated_user_redirected_by_guest_only_view(self):
        self.login_user()
        response = self.client.get(self.url)
        self.assertRedirects(response, "/", fetch_redirect_response=False)

    @override_settings(USE_REMEMBER_ME=True)
    def test_valid_login_without_remember_me_expires_on_browser_close(self):
        self.client.get(self.url)  # sets test cookie
        response = self.client.post(
                self.url,
                {
                    "email": TEST_EMAIL,
                    "password": TEST_PASSWORD,
                    "remember_me": False,
                    },
                )
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        self.assertNotIn(self.client.session.TEST_COOKIE_NAME, self.client.session)

    @override_settings(USE_REMEMBER_ME=True)
    def test_valid_login_with_remember_me_keeps_persistent_session(self):
        self.client.get(self.url)
        response = self.client.post(
                self.url,
                {
                    "email": TEST_EMAIL,
                    "password": TEST_PASSWORD,
                    "remember_me": True,
                    },
                )
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertFalse(self.client.session.get_expire_at_browser_close())

    @override_settings(USE_REMEMBER_ME=False)
    def test_login_respects_safe_next_url(self):
        target = reverse("accounts:profile_index")
        response = self.client.post(
                f"{self.url}?next={target}",
                {"email": TEST_EMAIL, "password": TEST_PASSWORD},
                )
        self.assertRedirects(response, target, fetch_redirect_response=False)

    @override_settings(USE_REMEMBER_ME=False, LOGIN_REDIRECT_URL="/fallback/")
    def test_login_blocks_unsafe_next_url(self):
        response = self.client.post(
                f"{self.url}?next=https://evil.example.com/phish",
                {"email": TEST_EMAIL, "password": TEST_PASSWORD},
                )
        self.assertRedirects(response, "/fallback/", fetch_redirect_response=False)

    @override_settings(USE_REMEMBER_ME=False)
    def test_invalid_password_does_not_log_in(self):
        response = self.client.post(
                self.url,
                {"email": TEST_EMAIL, "password": "wrong-password"},
                )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)


class SignUpViewTests(BaseAccountsTestCase):
    def setUp(self):
        self.url = reverse("accounts:sign_up")
        self.payload = {
                "username": "newuser",
                "email": "newuser@example.com",
                "password1": "Str0ng!Pass#2027",
                "password2": "Str0ng!Pass#2027",
                }

    def test_get_renders_template(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/sign_up.html")

    @override_settings(LOGIN_REDIRECT_URL="/")
    def test_authenticated_user_redirected(self):
        self.login_user()
        response = self.client.get(self.url)
        self.assertRedirects(response, "/", fetch_redirect_response=False)

    @override_settings(ENABLE_USER_ACTIVATION=True)
    @patch("accounts.views.send_activation_email")
    def test_signup_with_activation_enabled(self, mock_send_email):
        response = self.client.post(self.url, self.payload)
        self.assertRedirects(response, reverse("index"), fetch_redirect_response=False)

        new_user = User.objects.get(email="newuser@example.com")
        self.assertFalse(new_user.is_active)
        self.assertTrue(UserDetail.objects.filter(user=new_user).exists())

        activation = Activation.objects.get(user=new_user)
        self.assertEqual(activation.email, new_user.email)
        self.assertEqual(len(activation.code), 20)

        mock_send_email.assert_called_once()
        _, sent_email, sent_code = mock_send_email.call_args.args
        self.assertEqual(sent_email, new_user.email)
        self.assertEqual(sent_code, activation.code)
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(ENABLE_USER_ACTIVATION=False)
    @patch("accounts.views.send_activation_email")
    def test_signup_with_activation_disabled_auto_logs_in(self, mock_send_email):
        response = self.client.post(self.url, self.payload)
        self.assertRedirects(response, reverse("index"), fetch_redirect_response=False)

        new_user = User.objects.get(email="newuser@example.com")
        self.assertTrue(new_user.is_active)
        self.assertEqual(int(self.client.session["_auth_user_id"]), new_user.pk)
        mock_send_email.assert_not_called()


class ActivateViewTests(TestCase):
    def setUp(self):
        self.inactive_user = User.objects.create_user(
                username="pending",
                email=TEST_EMAIL,
                password=TEST_PASSWORD,
                is_active=False,
                )
        self.activation = Activation.objects.create(
                user=self.inactive_user,
                email=TEST_EMAIL,
                code="a" * 20,
                )

    def test_valid_code_activates_user_and_deletes_record(self):
        url = reverse("accounts:activate", kwargs={"code": self.activation.code})
        response = self.client.get(url)

        self.assertRedirects(
                response, reverse("accounts:log_in"), fetch_redirect_response=False
                )
        self.inactive_user.refresh_from_db()
        self.assertTrue(self.inactive_user.is_active)
        self.assertFalse(Activation.objects.filter(pk=self.activation.pk).exists())
        self.assertEqual(len(list(get_messages(response.wsgi_request))), 1)

    def test_invalid_code_returns_404(self):
        url = reverse("accounts:activate", kwargs={"code": "nonexistentcode12345"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)


class DeactivateViewTests(BaseAccountsTestCase):
    def setUp(self):
        self.url = reverse("accounts:deactivate")

    def test_unauthenticated_post_redirects_to_login(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:log_in"), response.url)

    def test_authenticated_post_deactivates_and_logs_out(self):
        self.login_user()
        response = self.client.post(self.url)

        self.assertRedirects(
                response, reverse("accounts:log_in"), fetch_redirect_response=False
                )
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertNotIn("_auth_user_id", self.client.session)


class ResendActivationCodeViewTests(TestCase):
    def setUp(self):
        self.url = reverse("accounts:resend_activation_code")
        self.inactive_user = User.objects.create_user(
                username=TEST_USERNAME,
                email=TEST_EMAIL,
                password=TEST_PASSWORD,
                is_active=False,
                )
        self.old_activation = Activation.objects.create(
                user=self.inactive_user,
                email=TEST_EMAIL,
                code="oldcode1234567890123",
                )

    @patch("accounts.views.send_activation_email")
    def test_replaces_old_code_and_sends_email(self, mock_send_email):
        response = self.client.post(self.url, {"email": TEST_EMAIL})
        
        print("FORM ERRORS:", response.context["form"].errors)
        self.assertRedirects(response, self.url, fetch_redirect_response=False)

        self.assertFalse(Activation.objects.filter(pk=self.old_activation.pk).exists())
        new_activation = Activation.objects.get(user=self.inactive_user)
        self.assertNotEqual(new_activation.code, "oldcode1234567890123")
        self.assertEqual(len(new_activation.code), 20)

        mock_send_email.assert_called_once()
        _, sent_email, sent_code = mock_send_email.call_args.args
        self.assertEqual(sent_email, TEST_EMAIL)
        self.assertEqual(sent_code, new_activation.code)


class RestorePasswordViewTests(BaseAccountsTestCase):
    def setUp(self):
        self.url = reverse("accounts:restore_password")

    @patch("accounts.views.send_reset_password_email")
    def test_valid_post_sends_reset_email_and_redirects(self, mock_send_email):
        response = self.client.post(self.url, {"email": TEST_EMAIL})
        self.assertRedirects(
                response,
                reverse("accounts:restore_password_done"),
                fetch_redirect_response=False,
                )
        mock_send_email.assert_called_once()
        _, sent_email, token, uid = mock_send_email.call_args.args
        self.assertEqual(sent_email, TEST_EMAIL)
        self.assertEqual(uid, urlsafe_base64_encode(force_bytes(self.user.pk)))
        self.assertTrue(default_token_generator.check_token(self.user, token))

    def test_restore_password_done_renders_template(self):
        response = self.client.get(reverse("accounts:restore_password_done"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/restore_password_done.html")

    def test_restore_password_confirm_resets_password(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        confirm_url = reverse(
                "accounts:restore_password_confirm",
                kwargs={"uidb64": uid, "token": token},
                )

        # GET stores the token in session and redirects to the set-password URL
        get_response = self.client.get(confirm_url)
        self.assertEqual(get_response.status_code, 302)

        new_password = "New!StrongPassword99"
        post_response = self.client.post(
                get_response.url,
                {"new_password1": new_password, "new_password2": new_password},
                )
        self.assertRedirects(
                post_response,
                reverse("accounts:log_in"),
                fetch_redirect_response=False,
                )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))


class ChangeProfileViewTests(BaseAccountsTestCase):
    def setUp(self):
        self.url = reverse("accounts:change_profile")

    def test_unauthenticated_redirects_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_get_populates_initial_data(self):
        self.login_user()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/profile/change_profile.html")
        self.assertEqual(response.context["form"].initial["username"], TEST_USERNAME)

    def test_post_updates_username_and_profile(self):
        self.login_user()
        # Adjust field values to match ChangeProfileForm / UserDetail fields
        response = self.client.post(
                self.url,
                {
                    "username": "updateduser",
                    "study_field": self.user_detail.study_field or "",
                    },
                )
        self.assertRedirects(
                response,
                reverse("accounts:profile_index"),
                fetch_redirect_response=False,
                )
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "updateduser")


class ChangeEmailViewTests(BaseAccountsTestCase):
    def setUp(self):
        self.url = reverse("accounts:change_email")
        self.new_email = "changed@example.com"

    @override_settings(ENABLE_ACTIVATION_AFTER_EMAIL_CHANGE=True)
    @patch("accounts.views.send_activation_change_email")
    def test_change_email_with_activation_enabled(self, mock_send_email):
        self.login_user()
        response = self.client.post(self.url, {"email": self.new_email})
        self.assertRedirects(response, self.url, fetch_redirect_response=False)

        self.user.refresh_from_db()
        self.assertEqual(self.user.email, TEST_EMAIL)

        activation = Activation.objects.get(user=self.user, email=self.new_email)
        self.assertEqual(len(activation.code), 20)
        mock_send_email.assert_called_once()

    @override_settings(ENABLE_ACTIVATION_AFTER_EMAIL_CHANGE=False)
    def test_change_email_without_activation_updates_immediately(self):
        self.login_user()
        response = self.client.post(self.url, {"email": self.new_email})
        self.assertRedirects(response, self.url, fetch_redirect_response=False)

        self.user.refresh_from_db()
        self.assertEqual(self.user.email, self.new_email)

    def test_change_email_activate_view_updates_email_and_deletes_code(self):
        activation = Activation.objects.create(
                user=self.user,
                email=self.new_email,
                code="c" * 20,
                )
        url = reverse(
                "accounts:change_email_activation", kwargs={"code": activation.code}
                )
        response = self.client.get(url)

        self.assertRedirects(response, self.url, fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, self.new_email)
        self.assertFalse(Activation.objects.filter(pk=activation.pk).exists())

    def test_change_email_activate_invalid_code_returns_404(self):
        url = reverse(
                "accounts:change_email_activation", kwargs={"code": "invalidcode123456789"}
                )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)


class ChangePasswordViewTests(BaseAccountsTestCase):
    def setUp(self):
        self.url = reverse("accounts:change_password")

    def test_unauthenticated_redirects_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_valid_password_change_keeps_user_logged_in(self):
        self.login_user()
        new_password = "Another!StrongPass42"
        response = self.client.post(
                self.url,
                {
                    "old_password": TEST_PASSWORD,
                    "new_password1": new_password,
                    "new_password2": new_password,
                    },
                )
        self.assertRedirects(response, self.url, fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)


class LogOutViewTests(BaseAccountsTestCase):
    def test_logout_clears_session_and_redirects_to_index(self):
        self.login_user()
        response = self.client.get(reverse("accounts:log_out"))
        self.assertRedirects(response, reverse("index"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)


class AccountAndProfileIndexViewTests(BaseAccountsTestCase):
    def test_profile_index_requires_login(self):
        response = self.client.get(reverse("accounts:profile_index"))
        self.assertEqual(response.status_code, 302)

    def test_profile_index_renders_template(self):
        self.login_user()
        response = self.client.get(reverse("accounts:profile_index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/profile/index.html")

    def test_account_index_counts_only_current_users_books(self):
        other_user = User.objects.create_user(
                username="other",
                email="other@example.com",
                password=TEST_PASSWORD,
                )
        # Adjust required fields to match books/models.py
        Book.objects.create(
                user=self.user,
                title="Published Book",
                price=Decimal("15.00"),
                is_published=True,
                )
        Book.objects.create(
                user=self.user,
                title="Draft Book",
                price=Decimal("10.00"),
                is_published=False,
                )
        Book.objects.create(
                user=other_user,
                title="Other Book",
                price=Decimal("20.00"),
                is_published=True,
                )

        self.login_user()
        response = self.client.get(reverse("accounts:index"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/index.html")
        self.assertEqual(response.context["total_listed"], 2)
        self.assertEqual(response.context["published_books"], 1)
        self.assertEqual(response.context["orders"], [])
