from django.contrib import admin
from modeltranslation.admin import TranslationAdmin
from .models import Book, BookImage
# Register your models here.

@admin.register(Book)
class BookAdmin(TranslationAdmin):
    pass
