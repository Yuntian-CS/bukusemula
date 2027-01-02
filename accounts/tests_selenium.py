import time
from unittest.mock import patch

from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.urls import reverse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .models import Activation, UserDetail

TEST_USERNAME = "testuser"
TEST_EMAIL = "ock160z3sw@tanpony.com"
TEST_PASSWORD = '6>"Dzu%nJs@+qMh'


class AccountsSeleniumTests(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        options = Options()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        cls.selenium = webdriver.Chrome(options=options)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "selenium"):
            time.sleep(3)
            cls.selenium.quit()
        super().tearDownClass()

    def setUp(self):
        self.user = User.objects.create_user(
                username=TEST_USERNAME,
                email=TEST_EMAIL,
                password=TEST_PASSWORD,
                is_active=True,
                )
        self.user_detail = UserDetail.objects.create(user=self.user)
        self.wait = WebDriverWait(self.selenium, 10)

    def tearDown(self):
        # Clear session and CSRF cookies between tests
        self.selenium.delete_all_cookies()
        super().tearDown()

    def full_url(self, name, **kwargs):
        return f"{self.live_server_url}{reverse(name, kwargs=kwargs or None)}"

    def wait_for_field(self, name):
        return self.wait.until(EC.visibility_of_element_located((By.NAME, name)))

    def submit_form_containing(self, element):
        form = element.find_element(By.XPATH, "./ancestor::form[1]")
        submit_btn = form.find_element(
                By.CSS_SELECTOR,
                "button[type='submit'], input[type='submit'], button:not([type])",
                )
        submit_btn.click()

    def login_via_browser(self, email=TEST_EMAIL, password=TEST_PASSWORD):
        login_url = self.full_url("accounts:log_in")
        self.selenium.get(login_url)

        email_input = self.wait_for_field("email")
        password_input = self.wait_for_field("password")
        email_input.clear()
        email_input.send_keys(email)
        password_input.clear()
        password_input.send_keys(password)
        self.submit_form_containing(password_input)

        self.wait.until(EC.url_changes(login_url))

    def test_login_valid_credentials_and_logout(self):
        self.login_via_browser()
        self.assertNotIn(reverse("accounts:log_in"), self.selenium.current_url)

        # Authenticated users should be redirected away from GuestOnlyView
        login_url = self.full_url("accounts:log_in")
        self.selenium.get(login_url)
        self.wait.until(lambda d: reverse("accounts:log_in") not in d.current_url)

        # Log out and verify the login page loads again
        self.selenium.get(self.full_url("accounts:log_out"))
        self.wait.until(lambda d: reverse("accounts:log_out") not in d.current_url)

        self.selenium.get(login_url)
        self.wait_for_field("email")
        self.assertIn(reverse("accounts:log_in"), self.selenium.current_url)

    def test_login_invalid_password_stays_on_login_page(self):
        login_url = self.full_url("accounts:log_in")
        self.selenium.get(login_url)

        email_input = self.wait_for_field("email")
        password_input = self.wait_for_field("password")
        email_input.send_keys(TEST_EMAIL)
        password_input.send_keys("wrong-password")
        self.submit_form_containing(password_input)

        self.wait_for_field("password")
        self.assertIn(reverse("accounts:log_in"), self.selenium.current_url)

    @override_settings(ENABLE_USER_ACTIVATION=True)
    @patch("accounts.views.send_activation_email")
    def test_signup_with_activation_enabled(self, mock_send_email):
        signup_url = self.full_url("accounts:sign_up")
        self.selenium.get(signup_url)

        self.wait_for_field("username").send_keys("newuser")
        self.wait_for_field("email").send_keys("newuser@example.com")
        self.wait_for_field("password1").send_keys("Str0ng!Pass#2027")
        pw2 = self.wait_for_field("password2")
        pw2.send_keys("Str0ng!Pass#2027")
        self.submit_form_containing(pw2)

        self.wait.until(EC.url_changes(signup_url))

        new_user = User.objects.get(email="newuser@example.com")
        self.assertFalse(new_user.is_active)
        self.assertTrue(UserDetail.objects.filter(user=new_user).exists())
        self.assertTrue(Activation.objects.filter(user=new_user).exists())
        mock_send_email.assert_called_once()

    @override_settings(ENABLE_USER_ACTIVATION=False)
    @patch("accounts.views.send_activation_email")
    def test_signup_with_activation_disabled_auto_logs_in(self, mock_send_email):
        signup_url = self.full_url("accounts:sign_up")
        self.selenium.get(signup_url)

        self.wait_for_field("username").send_keys("autouser")
        self.wait_for_field("email").send_keys("autouser@example.com")
        self.wait_for_field("password1").send_keys("Str0ng!Pass#2027")
        pw2 = self.wait_for_field("password2")
        pw2.send_keys("Str0ng!Pass#2027")
        self.submit_form_containing(pw2)

        self.wait.until(EC.url_changes(signup_url))

        new_user = User.objects.get(email="autouser@example.com")
        self.assertTrue(new_user.is_active)
        mock_send_email.assert_not_called()

        # Verify browser session is authenticated via GuestOnlyView redirect
        self.selenium.get(self.full_url("accounts:log_in"))
        self.wait.until(lambda d: reverse("accounts:log_in") not in d.current_url)

    def test_change_password_keeps_user_logged_in(self):
        self.login_via_browser()

        change_pw_url = self.full_url("accounts:change_password")
        self.selenium.get(change_pw_url)

        new_password = "Another!StrongPass42"
        self.wait_for_field("old_password").send_keys(TEST_PASSWORD)
        self.wait_for_field("new_password1").send_keys(new_password)
        pw2 = self.wait_for_field("new_password2")
        pw2.send_keys(new_password)
        self.submit_form_containing(pw2)

        self.wait.until(
                lambda d: User.objects.get(pk=self.user.pk).check_password(new_password)
                )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))

        # Should remain logged in (redirected away from login page)
        self.selenium.get(self.full_url("accounts:log_in"))
        self.wait.until(lambda d: reverse("accounts:log_in") not in d.current_url)

    def test_protected_pages_require_login_then_load(self):
        for route_name in ("accounts:index", "accounts:profile_index"):
            self.selenium.get(self.full_url(route_name))
            self.wait.until(lambda d: reverse("accounts:log_in") in d.current_url)

        self.login_via_browser()

        for route_name in ("accounts:index", "accounts:profile_index"):
            self.selenium.get(self.full_url(route_name))
            self.assertNotIn("Page not found", self.selenium.page_source)
            self.assertIn(reverse(route_name), self.selenium.current_url)
