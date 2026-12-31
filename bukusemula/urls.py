from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from .views import ChangeLanguageView, FAQView, AboutView, HelpView, CreditsView, IndexPageView
# myproject/urls.py (your main root urls.py)
from django.urls import path, include, re_path
from django.http import HttpResponse
from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib.sitemaps import GenericSitemap  # new
from django.contrib.sitemaps.views import sitemap  # new
from debug_toolbar.toolbar import debug_toolbar_urls

from books.models import Book

info_dict = {
        "queryset": Book.objects.all(),
        "date_field": "pub_date",
        }

urlpatterns = [
        path(
            "sitemap.xml",
            sitemap,
            {"sitemaps": {"books": GenericSitemap(info_dict)}},
            ),
        ]

newpatterns = [
        path("admin/", admin.site.urls),
        path("", IndexPageView.as_view(), name="index"),
        path("i18n/", include("django.conf.urls.i18n")),
        path("language/", ChangeLanguageView.as_view(), name="change_language"),
        path("faq/", FAQView.as_view(),name="faq"),
        path("about/", AboutView.as_view(),name="about"),
        path("help/", HelpView.as_view(),name="help"),
        path("credits/", CreditsView.as_view(),name="credits"),

        path("accounts/", include("accounts.urls")),
        path("accounts/", include("allauth.urls")), #add allauth account routes
        #books
        path("books/", include('books.urls')),
        path("search/", include('search.urls')),
        path("categories/", include('categories.urls')),

        #sellers
        path("sellers/", include("sellers.urls")),
        path("listings/", include("listings.urls")),

        #wishlist
        path("wishlists/", include('wishlists.urls')),
        #chat
        path("chats/", include('chats.urls')),

        re_path(r'^rosetta/', include('rosetta.urls')),

        ]

# Prefixes all included URLs with the active language code (e.g., /en/, /ms/ , /zh-hans/)
urlpatterns += i18n_patterns(
        path('', include(newpatterns)),
        )
#add debug_toolbar
#urlpatterns = urlpatterns + debug_toolbar_urls()

if settings.DEBUG:
    urlpatterns += debug_toolbar_urls()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
