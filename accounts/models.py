import uuid
import os, random

from django.contrib.auth.models import User
from django.db import models
from django.core.validators import RegexValidator

osm_key_validator = RegexValidator(
    regex=r"^[NWR]:\d+$",
    message="Must be in the format N:<id>, W:<id>, or R:<id>.",
)


class Location(models.Model):
    osm_key = models.CharField(
        max_length=32,
        unique=True,
        validators=[osm_key_validator],
    )
    label = models.CharField(max_length=255)
    name = models.CharField(max_length=150)
    city = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    country_code = models.CharField(max_length=2)  # ISO 3166-1 alpha-2, e.g. "MY"
    lat = models.DecimalField(max_digits=9, decimal_places=6)
    lon = models.DecimalField(max_digits=9, decimal_places=6)

    def save(self, *args, **kwargs):
        # Always enforce uniform casing regardless of where data comes from
        self.osm_key = self.osm_key.strip().upper()
        self.country_code = self.country_code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.label

SQLITE_MAX_INT = 9223372036854775807
forty_bit_int = 1099511627775

def user_picture_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"accounts/{instance.user_id}/{uuid.uuid4().hex}{ext}"

def generate_uuid_int():
    return uuid.uuid4().int % forty_bit_int + 1

def get_random_profile_icon():
    return os.path.join("accounts", random.choice(os.listdir("/var/www/bukusemula.shop/content/media/accounts/")))

class UserDetail(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name='userdetail'
    )

    uuid = models.DecimalField(
        max_digits=40,
        decimal_places=0,
        unique=True,
        default=generate_uuid_int
    )

    home = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )

    study_field = models.CharField(
        max_length=200,
        blank=True,
        default=""
    )

    picture = models.ImageField(
            upload_to=user_picture_upload_path,
            max_length=255,
            blank=True,
            default=get_random_profile_icon,
            )

    def __str__(self):
        return self.user.username


class Activation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    code = models.CharField(max_length=20, unique=True)
    email = models.EmailField(blank=True)
