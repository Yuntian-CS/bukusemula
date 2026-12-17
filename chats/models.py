from django.db import models
from django.contrib.auth.models import User

# Create your models here.
def default_user():
    return User.objects.filter(pk=1).first()

class Inquiry(models.Model):
    id = models.BigAutoField(primary_key=True)
    #foreign key
    sender = models.ForeignKey(
            User,
            related_name="sender",
            on_delete=models.SET(default_user)
            )
    receiver = models.ForeignKey(
            User,
            related_name="receiver",
            on_delete=models.SET(default_user)
            )
    content = models.CharField(
            max_length=5000
            )

    CONTENT_TYPE=[
            ("TEXT", "Text"),
            ("IMAGE", "Image"),
            ("AUDIO", "Audio"),
            ("VIDEO", "Video"),
            ("BOOK", "Book"),
            ]
    content_type = models.CharField(
            max_length=200,
            choices=CONTENT_TYPE,
            default="TEXT"
            )
    timestamp = models.DateTimeField(auto_now_add=True)

class Notification(models.Model):
    id = models.BigAutoField(primary_key=True)
    #foreign key
    user = models.ForeignKey(
            User,
            on_delete=models.CASCADE
            )
    content = models.CharField(
            max_length=5000
            )
    timestamp = models.DateTimeField(auto_now_add=True)
