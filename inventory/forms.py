from django import forms
from django.utils import timezone

from .models import Item, Storage


def clean_display_name(value, label):
    """Collapse extra spaces and enforce the minimum length."""
    value = " ".join(value.split())
    if len(value) < 2:
        raise forms.ValidationError(f"{label} must be at least 2 characters.")
    return value


class StorageForm(forms.ModelForm):
    class Meta:
        model = Storage
        fields = ("name", "storage_type", "description")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = clean_display_name(self.cleaned_data["name"], "Storage name")
        duplicates = Storage.objects.filter(owner=self.user, name__iexact=name)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("You already have a storage with this name.")
        return name


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ("name", "quantity", "unit", "expiry_date", "notes")
        widgets = {
            "expiry_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, storage=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.storage = storage

    def clean_name(self):
        name = clean_display_name(self.cleaned_data["name"], "Item name")
        duplicates = Item.objects.filter(storage=self.storage, name__iexact=name)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError(
                "This storage already has an item with this name. Edit that item to change its quantity."
            )
        return name

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if quantity <= 0:
            raise forms.ValidationError("Quantity must be greater than zero.")
        return quantity

    def clean_expiry_date(self):
        expiry = self.cleaned_data.get("expiry_date")
        if expiry and not self.instance.pk and expiry < timezone.localdate():
            raise forms.ValidationError("A new item cannot already be expired.")
        return expiry
