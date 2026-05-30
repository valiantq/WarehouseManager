from django import forms
from .models import Item, Location

class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ['name', 'sku', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Введите наименование'}),
            'sku': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Уникальный артикул'}),
            'description': forms.Textarea(attrs={'class': 'form-control',
                                                  'rows': 3, 'placeholder': 'Дополнительное описание товара'}),
        }

class LocationForm(forms.ModelForm):
    class Meta:
        model = Location
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Название склада или зоны'}),
        }
