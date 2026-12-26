from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


class Book(models.Model):

    # Book information
    id = models.BigAutoField(
        primary_key=True,
        verbose_name=_("ID")
    )

    LANGUAGE_OPTION = [
        ("ENGLISH", _("English")),
        ("MALAY", _("Malay")),
        ("CHINESE", _("Chinese")),
    ]

    language = models.CharField(
        max_length=200,
        choices=LANGUAGE_OPTION,
        verbose_name=_("Language"),
        default="ENGLISH"
    )

    title = models.CharField(
        max_length=200,
        verbose_name=_("Title")
    )

    author = models.CharField(
        max_length=200,
        verbose_name=_("Author")
    )

    category = models.CharField(
        max_length=200,
        verbose_name=_("Category")
    )

    description = models.TextField(
        max_length=1000,
        verbose_name=_("Description")
    )

    # Book condition
    CONDITION_CHOICES = [
        ("LIKE_NEW", _("Like New")),
        ("GOOD", _("Good")),
        ("FAIR", _("Fair")),
    ]

    condition = models.CharField(
        max_length=20,
        choices=CONDITION_CHOICES,
        verbose_name=_("Condition")
    )

    # Price and location
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_("Price")
    )

    location = models.CharField(
        max_length=200,
        blank=True,
        default="UKM",
        verbose_name=_("Location")
    )

    # Seller relationship
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name=_("Seller")
    )

    # Book publicity
    is_published = models.BooleanField(
        default=False,
        verbose_name=_("Published")
    )

    # Book availability
    is_available = models.BooleanField(
        default=True,
        verbose_name=_("Available")
    )

    # Date information
    pub_date = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_("Publication Date")
    )

    class Meta:
        verbose_name = _("Book")
        verbose_name_plural = _("Books")

    def __str__(self):
        return f"{self.title} - {self.user.username}"

    def get_absolute_url(self):
        return reverse("books:detail", args=[str(self.id)])

class BookImage(models.Model):

    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name="images",
        verbose_name=_("Book")
    )

    image = models.ImageField(
        upload_to="books/",
        null=True,
        blank=True,
        verbose_name=_("Image")
    )

    is_primary = models.BooleanField(
        default=False,
        verbose_name=_("Primary Image")
    )

    uploaded_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_("Upload Date")
    )

    class Meta:
        ordering = ["-is_primary", "uploaded_at"]
        verbose_name = _("Book Image")
        verbose_name_plural = _("Book Images")

    def __str__(self):
        return f"{self.book.title} - { _('Image') }"
