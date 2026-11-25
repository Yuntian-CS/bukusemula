from django.shortcuts import render

# Create your views here.

def index(request):
    context = { "user": "Testor"}
    return render(request, "wishlist/index.html", context)
