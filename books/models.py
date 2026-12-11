
from django.db import models
from django.contrib.auth.models import User


class Book(models.Model):

    # Book information
    id = models.BigAutoField(primary_key=True)
    
    LANGUAGE_OPTION = [
            ('ENGLISH', 'English'),
            ('MALAY','Malay'),
            ('CHINESE','Chinese'),
            ]
    language = models.CharField(
            max_length=200,
            choices=LANGUAGE_OPTION,
            default="ENGLISH"
            )

    title = models.CharField(max_length=200)

    author = models.CharField(max_length=200)

    category = models.CharField(max_length=200)

    description = models.TextField(max_length=1000)

    # Book condition
    CONDITION_CHOICES = [
            ('LIKE_NEW', 'Like New'),
            ('GOOD', 'Good'),
            ('FAIR', 'Fair'),
            ]

    condition = models.CharField(
            max_length=20,
            choices=CONDITION_CHOICES
            )

    # Price and location
    price = models.DecimalField(
            max_digits=10,
            decimal_places=2
            )

    location = models.CharField(
            max_length=200,
            blank=True,
            default="UKM"
            )

    # Seller relationship
    user = models.ForeignKey(
            User,
            on_delete=models.CASCADE
            )

    # Book publicity
    is_published = models.BooleanField(
            default=False,
            )

    #Book availbility
    is_available = models.BooleanField(
            default=True,
            )

    # Date information
    pub_date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.user.username}"


class BookImage(models.Model):

    book = models.ForeignKey(
            Book,
            on_delete=models.CASCADE,
            related_name="images"
            )

    image = models.ImageField(
            upload_to="books/",
            null=True,
            blank=True
            )

    is_primary = models.BooleanField(default=False)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_primary', 'uploaded_at']

    def __str__(self):
        return f"{self.book.title} - Image"

