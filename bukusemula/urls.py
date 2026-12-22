from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from .views import ChangeLanguageView, FAQView, AboutView, HelpView, CreditsView, IndexPageView
# myproject/urls.py (your main root urls.py)
from django.urls import path, include
from django.http import HttpResponse
from django.conf import settings


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", IndexPageView.as_view(), name="index"),
    path("i18n/", include("django.conf.urls.i18n")),
    path("language/", ChangeLanguageView.as_view(), name="change_language"),
    path("faq/", FAQView.as_view(),name="faq"),
    path("about/", AboutView.as_view(),name="about"),
    path("help/", HelpView.as_view(),name="help"),
    path("credits/", CreditsView.as_view(),name="credits"),

    path("accounts/", include("accounts.urls")),

    #books
    path("books/", include('books.urls')),
    path("search/", include('search.urls')),
    path("categories/", include('categories.urls')),
    
    #sellers
    path("listings/", include("listings.urls")),

    #wishlist
    path("wishlists/", include('wishlists.urls')),
    #chat
    path("chats/", include('chats.urls')),


    ]  + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
