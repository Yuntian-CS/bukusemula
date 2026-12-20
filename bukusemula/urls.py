from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from main.views import manage_listings, update_listing_status, edit_listing, delete_listing, ChangeLanguageView, FAQView, AboutView, HelpView, CreditsView, IndexPageView, sell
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
    path("manage-listings/", manage_listings, name="manage-listings"),    
    path(
        "manage-listings/<int:pk>/availability/",
        update_listing_status,
        name="update_listing_status",
        ),
    path(
        "manage-listings/<int:pk>/edit/",
        edit_listing,
        name="edit_listing",
        ),
    path(
        "manage-listings/<int:pk>/delete/",
        delete_listing,
        name="delete_listing",
        ),
    path("books/", include('books.urls')),
    path("sell/", sell, name="sell"),

    path("wishlists/", include('wishlists.urls')),
    path("chats/", include('chats.urls')),
    path("categories/", include('categories.urls')),


    ]  + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
