from django import forms
from .models import Book, BookImage

class BookForm(forms.ModelForm):

    class Meta:
        model = Book

        fields = [
                "language",
                "title",
                "author",
                "category",
                "description",
                "condition",
                "price",
                "location",
                ]

        widgets = {
                "language": forms.Select(attrs={
                    "class": "form-select",
                    }),

                "title": forms.TextInput(attrs={
                    "class": "form-control",
                    "placeholder": "Enter book title",
                    }),

                "author": forms.TextInput(attrs={
                    "class": "form-control",
                    "placeholder": "Enter author name",
                    }),

                "category": forms.TextInput(attrs={
                    "class": "form-control",
                    "placeholder": "Enter category",
                    }),

                "description": forms.Textarea(attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "Describe your book...",
                    }),

                "condition": forms.Select(attrs={
                    "class": "form-select",
                    }),

                "price": forms.NumberInput(attrs={
                    "class": "form-control",
                    "placeholder": "0.00",
                    "step": "0.01",
                    "min": "0",
                    }),

                "location": forms.TextInput(attrs={
                    "class": "form-control",
                    }),
                }

class BookImageForm(forms.ModelForm):

    class Meta:
        model = BookImage
        fields = ["image"]

        widgets = {
                "image": forms.ClearableFileInput(
                    attrs={
                        "class": "form-control",
                        "accept": "image/*"
                        }
                    )
                }

class SearchForm(forms.Form):
    q = forms.CharField(max_length=100)
