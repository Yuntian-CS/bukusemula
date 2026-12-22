from django import forms
from books.models import Book, BookImage

class SearchForm(forms.Form):
    q = forms.CharField(max_length=100)
