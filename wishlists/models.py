from django.db import models
from django.contrib.auth.models import User
from books.models import Book

# Create your models here.
class Wishlist(models.Model):
        id = models.BigAutoField(primary_key=True)
        #one book per entry
        book = models.ForeignKey(
            Book,
            on_delete=models.CASCADE
            )         
        #User
        user = models.ForeignKey(
            User,
            on_delete=models.CASCADE
            )
        #add date
        add_time = models.DateTimeField(auto_now_add=True)
        

