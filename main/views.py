from django.views.generic import TemplateView
from django.db.models import Q
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Prefetch
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode

from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
import logging

from books.models import Book, BookImage
from books.forms import BookImageForm, BookForm
class IndexPageView(TemplateView):
    template_name = "main/index.html"
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        published_books = Book.objects.filter(
                is_published=True
                )

        # Most recently listed books
        context["recent_books"] = published_books.order_by(
                "-id"
                )[:8]

        # Recommended books
        context["recommended_books"] = published_books.order_by(
                "id"
                )[:8]

        return context

class ChangeLanguageView(TemplateView):
    template_name = "main/change_language.html"

class FAQView(TemplateView):
    template_name = "main/faq.html"

class AboutView(TemplateView):
    template_name = "main/about.html"

class HelpView(TemplateView):
    template_name = "main/help.html"

class CreditsView(TemplateView):
    template_name = "main/credits.html"

