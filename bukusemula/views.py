from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
import logging
import os
import glob

from django.views.generic import TemplateView
from django.db.models import Q
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Prefetch, Case, IntegerField, When
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.utils.http import urlencode

from accounts.views import check_or_create_userDetail
from books.models import Book, BookImage
from books.forms import BookImageForm, BookForm
from rs.process_user_desc import recommendBooksBaseOnDesc
class IndexPageView(TemplateView):
    template_name = "main/index.html"
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        #get hero banner
        banner_path=os.path.join('content/media/banner', "*")
        banners_fullPath = sorted(
            glob.iglob(banner_path), key=os.path.getctime, reverse=True) 
        banners = list(map(os.path.basename, banners_fullPath))
        context["banners"] = banners[:2]

        published_books = Book.objects.filter(
                is_published=True
                )

        # Most recently listed books
        context["recent_books"] = published_books.order_by(
                "-id"
                )[:20]

        # Default fallback for logged-out visitors or empty matches
        user = self.request.user
        if user.is_authenticated:
            #check or create user detail
            if check_or_create_userDetail(user):
                messages.info(
                        self.request,
                        "Please complete your profile to have most experiences."
                        )
            #get recommended_books
            recommend_book_ids = recommendBooksBaseOnDesc(user)

            if recommend_book_ids:
                preserved_order = Case(
                        *[When(id=pk, then=pos) for pos, pk in enumerate(recommend_book_ids)],
                        output_field=IntegerField(),
                        )
                ranked_books = list(
                        published_books.filter(id__in=recommend_book_ids)
                        .order_by(preserved_order)[:8]
                        )
                if ranked_books:
                    context["recommended_books"] = ranked_books

        return context

class FAQView(TemplateView):
    template_name = "main/faq.html"

class AboutView(TemplateView):
    template_name = "main/about.html"

class HelpView(TemplateView):
    template_name = "main/help.html"

class CreditsView(TemplateView):
    template_name = "main/credits.html"

