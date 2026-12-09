import uuid

from django.contrib.auth.models import User
from django.db import models
from django.core.validators import RegexValidator

SQLITE_MAX_INT = 9223372036854775807
forty_bit_int = 1099511627775

def generate_uuid_int():
    return uuid.uuid4().int % forty_bit_int + 1

class Activation(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

#    uuid = models.DecimalField(
#        max_digits=40,
#        decimal_places=0,
#        unique=True,
#        default=generate_uuid_int
#    )

    code = models.CharField(
        max_length=20,
        unique=True
    )

    email = models.EmailField(
        blank=True
    )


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

    email = models.EmailField(
        blank=True,
        unique=True
    )

    phone_number = models.CharField(
        max_length=15,
        unique=True,
        blank=True,
        null=True,
        validators=[
            RegexValidator(
                regex=r'^\+?1?\d{9,15}$',
                message="Enter a valid phone number."
            )
        ]
    )

    study_field = models.CharField(
        max_length=30,
        blank=True,
        default=""
    )

    picture = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    def __str__(self):
        return self.email or self.user.username

