from datetime import datetime, timedelta
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.conf import settings
from django.forms import CharField, HiddenInput, ImageField, ModelForm, TextInput
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.forms import (
    BooleanField,
    CharField,
    EmailField,
    ImageField,
    Form,
    ModelForm,  
    PasswordInput,
    ValidationError,
)
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import User, Activation,UserDetail, Location

User = get_user_model()
OSM_KEY_RE = re.compile(r"^[NWR]:\d+$")

class UserCacheMixin:
    user_cache: User | None = None


class SignIn(UserCacheMixin, Form):
    password = CharField(label=_("Password"), strip=False, widget=PasswordInput)

    @property
    def field_order(self):
        if settings.USE_REMEMBER_ME:
            return ["username", "password", "remember_me"]
        return ["username", "password"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if settings.USE_REMEMBER_ME:
            self.fields["remember_me"] = BooleanField(
                label=_("Remember me"), required=False
            )

    def clean_password(self):
        password = self.cleaned_data["password"]

        if not self.user_cache:
            return password

        if not self.user_cache.check_password(password):
            raise ValidationError(_("You entered an invalid password."))

        return password


class EmailForm(UserCacheMixin, Form):
    email = EmailField(label=_("Email"))

    def clean_email(self):
        email = self.cleaned_data["email"]

        user: User | None = User.objects.filter(email__iexact=email).first()
        if not user:
            raise ValidationError(_("You entered an invalid email address."))

        if not user.is_active:
            raise ValidationError(_("This account is not active."))

        self.user_cache = user

        return email


class SignInViaEmailForm(SignIn, EmailForm):
    @property
    def field_order(self):
        if settings.USE_REMEMBER_ME:
            return ["email", "password", "remember_me"]
        return ["email", "password"]


class SignUpForm(UserCreationForm):
    class Meta:
        model = User
        fields = settings.SIGN_UP_FIELDS

    email = EmailField(
        label=_("Email"), help_text=_("Required. Enter an existing email address.")
    )

    def clean_email(self):
        email = self.cleaned_data["email"]

        user = User.objects.filter(email__iexact=email).exists()
        if user:
            raise ValidationError(_("You can not use this email address."))

        return email


class ResendActivationCodeViaEmailForm(UserCacheMixin, Form):
    email = EmailField(label=_("Email"))

    def clean_email(self):
        email = self.cleaned_data["email"]

        user: User | None = User.objects.filter(email__iexact=email).first()
        if not user:
            raise ValidationError(_("You entered an invalid email address."))

        if user.is_active:
            raise ValidationError(_("This account has already been activated."))

        activation: Activation | None = Activation.objects.filter(user=user).first()
        if not activation:
            raise ValidationError(_("Activation code not found."))

        created_at: datetime = activation.created_at
        now_with_shift = timezone.now() - timedelta(minutes=10)
        if created_at > now_with_shift:
            raise ValidationError(
                _(
                    "Activation code has already been sent. You can request a new code in 10 minutes."
                )
            )

        self.user_cache = user

        return email


class RestorePasswordForm(EmailForm):
    pass

def _parse_coord(raw, min_val, max_val):
    try:
        val = Decimal(str(raw).strip()).quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, ValueError):
        raise ValidationError(_("Invalid coordinate value."))
    if not (min_val <= val <= max_val):
        raise ValidationError(_("Coordinate out of valid range."))
    return val


class ChangeProfileForm(ModelForm):
    username = CharField(label=_("Username"), max_length=30, required=False)
    study_field = CharField(label=_("Study field"), max_length=200, required=True)
    picture = ImageField(label=_("Picture"), required=False)

    # Visible search box (users type here, then pick a result)
    location_search = CharField(
        label=_("Location"),
        max_length=255,
        required=False,
        widget=TextInput(
            attrs={
                "id": "id_location_search",
                "class": "form-control",
                "placeholder": _("Search town, campus, or station..."),
                "autocomplete": "off",
            }
        ),
    )

    # Hidden canonical fields populated when a dropdown result is clicked
    location_osm_key = CharField(
        max_length=32, required=False, widget=HiddenInput(attrs={"id": "id_location_osm_key"})
    )
    location_label = CharField(
        max_length=255, required=False, widget=HiddenInput(attrs={"id": "id_location_label"})
    )
    location_name = CharField(
        max_length=150, required=False, widget=HiddenInput(attrs={"id": "id_location_name"})
    )
    location_city = CharField(
        max_length=100, required=False, widget=HiddenInput(attrs={"id": "id_location_city"})
    )
    location_state = CharField(
        max_length=100, required=False, widget=HiddenInput(attrs={"id": "id_location_state"})
    )
    location_country_code = CharField(
        max_length=2, required=False, widget=HiddenInput(attrs={"id": "id_location_country_code"})
    )
    # Kept as CharField so 7th-digit float noise doesn't break validation before quantizing
    location_lat = CharField(
        max_length=32, required=False, widget=HiddenInput(attrs={"id": "id_location_lat"})
    )
    location_lon = CharField(
        max_length=32, required=False, widget=HiddenInput(attrs={"id": "id_location_lon"})
    )

    class Meta:
        model = UserDetail
        fields = ["study_field", "picture"]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user or getattr(self.instance, "user", None)
        self._parsed_location = None

        if not self.is_bound:
            if self.user:
                self.fields["username"].initial = self.user.username

            # Pre-fill saved location so the preview window shows it immediately
            home = getattr(self.instance, "home", None)
            if home:
                self.fields["location_search"].initial = home.label
                self.fields["location_osm_key"].initial = home.osm_key
                self.fields["location_label"].initial = home.label
                self.fields["location_name"].initial = home.name
                self.fields["location_city"].initial = home.city
                self.fields["location_state"].initial = home.state
                self.fields["location_country_code"].initial = home.country_code
                self.fields["location_lat"].initial = str(home.lat)
                self.fields["location_lon"].initial = str(home.lon)

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if not username:
            return username

        qs = User.objects.filter(username=username)
        if self.user and self.user.pk:
            qs = qs.exclude(pk=self.user.pk)

        if qs.exists():
            raise ValidationError(_("This username already exists."))

        return username

    def clean(self):
        cleaned = super().clean()
        search_text = (cleaned.get("location_search") or "").strip()
        osm_key = (cleaned.get("location_osm_key") or "").strip().upper()

        # User typed text without selecting a result from the dropdown
        if search_text and not osm_key:
            self.add_error(
                "location_search",
                _("Please select a location from the dropdown list."),
            )
            return cleaned

        if not osm_key:
            self._parsed_location = None
            return cleaned

        if not OSM_KEY_RE.match(osm_key):
            self.add_error("location_search", _("Invalid location identifier."))
            return cleaned

        label = (cleaned.get("location_label") or "").strip()[:255]
        name = (cleaned.get("location_name") or "").strip()[:150]
        country_code = (cleaned.get("location_country_code") or "").strip().upper()

        if not label or not name or len(country_code) != 2 or not country_code.isalpha():
            self.add_error(
                "location_search",
                _("Incomplete location details. Please select again from the list."),
            )
            return cleaned

        try:
            lat = _parse_coord(cleaned.get("location_lat"), Decimal("-90"), Decimal("90"))
            lon = _parse_coord(cleaned.get("location_lon"), Decimal("-180"), Decimal("180"))
        except ValidationError as exc:
            self.add_error("location_search", exc)
            return cleaned

        self._parsed_location = {
            "osm_key": osm_key,
            "label": label,
            "name": name,
            "city": (cleaned.get("location_city") or "").strip()[:100],
            "state": (cleaned.get("location_state") or "").strip()[:100],
            "country_code": country_code,
            "lat": lat,
            "lon": lon,
        }
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)

        if self._parsed_location is not None:
            loc_data = self._parsed_location
            location, _created = Location.objects.get_or_create(
                osm_key=loc_data["osm_key"],
                defaults={
                    "label": loc_data["label"],
                    "name": loc_data["name"],
                    "city": loc_data["city"],
                    "state": loc_data["state"],
                    "country_code": loc_data["country_code"],
                    "lat": loc_data["lat"],
                    "lon": loc_data["lon"],
                },
            )
            instance.home = location
        else:
            instance.home = None

        if commit:
            instance.save()
        return instance

class ChangeEmailForm(Form):
    email = EmailField(label=_("Email"))

    def __init__(self, user, **kwargs):
        self.user = user
        super().__init__(**kwargs)  # pyrefly: ignore

    def clean_email(self):
        email = self.cleaned_data["email"]

        if email == self.user.email:
            raise ValidationError(_("Please enter another email."))

        user = User.objects.filter(
            Q(email__iexact=email) & ~Q(id=self.user.id)
        ).exists()
        if user:
            raise ValidationError(_("You can not use this mail."))

        return email

