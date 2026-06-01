from django import forms
from django.forms import inlineformset_factory
from .models import Item, Location, Transaction, Stock, InventoryDocument, InventoryLine

class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ['name', 'sku', 'unit', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Введите наименование'}),
            'sku': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Уникальный артикул'}),
            'unit': forms.Select(attrs={'class': 'form-select'}),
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

class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['item', 'transaction_type', 'quantity', 'source_location', 'destination_location']
        widgets = {
            'item': forms.Select(attrs={'class': 'form-select'}),
            'transaction_type': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': '0.01', 'step': '0.01'}),
            'source_location': forms.Select(attrs={'class': 'form-select'}),
            'destination_location': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            if 'transaction_type' in self.fields:
                available_choices = [
                    choice for choice in self.fields['transaction_type'].choices 
                    if choice[0] != 'ADJUSTMENT'
                ]
                self.fields['transaction_type'].choices = available_choices

    def clean(self):
        cleaned_data = super().clean()
        t_type = cleaned_data.get('transaction_type')
        qty = cleaned_data.get('quantity')
        src = cleaned_data.get('source_location')
        dst = cleaned_data.get('destination_location')
        item = cleaned_data.get('item')

        # Проверка отсутствия активной инвентаризаци на объектах
        if src:
            src_has_active_inventory = InventoryDocument.objects.filter(
                location=src,
                is_closed=False
            ).exists()
            if src_has_active_inventory:
                self.add_error(
                    'source_location', 
                    f"Склад '{src.name}' заблокирован: на нем сейчас проводится инвентаризация."
                )

        if dst:
            dst_has_active_inventory = InventoryDocument.objects.filter(
                location=dst,
                is_closed=False
            ).exists()
            if dst_has_active_inventory:
                self.add_error(
                    'destination_location', 
                    f"Склад '{dst.name}' заблокирован: на нем сейчас проводится инвентаризация."
                )

        # Валидация целочисленности количества для штучных товаров
        if item and qty is not None:
            if item.unit == 'pcs':
                if qty % 1 != 0:
                    self.add_error(
                        'quantity', 
                        f"Ошибка: Товар '{item.name}' измеряется в целых штуках. Вы ввели дробное число: {qty}"
                    )

        # Валидация заполнения мест хранения
        if t_type == 'RECEIPT':
            if src is not None or dst is None:
                self.add_error('destination_location', "При приемке укажите только целевое место.")
                if src is not None:
                    self.add_error('source_location', "При приемке исходное место должно быть пустым.")
        
        elif t_type == 'ISSUE':
            if src is None or dst is not None:
                self.add_error('source_location', "При выдаче укажите только исходное место.")
                if dst is not None:
                    self.add_error('destination_location', "При выдаче целевое место должно быть пустым.")
                    
        elif t_type == 'TRANSFER':
            if src is None or dst is None:
                raise forms.ValidationError("При перемещении должны быть указаны оба места хранения.")
            if src == dst:
                raise forms.ValidationError("Исходное и целевое места не могут совпадать.")

        # Валидация наличия остатков на складе
        if t_type in ['ISSUE', 'TRANSFER'] and src and item and qty:
            stock = Stock.objects.filter(item=item, location=src).first()
            if not stock:
                self.add_error('quantity', "Этого товара вообще нет на выбранном исходном складе.")
            elif stock.quantity < qty:
                self.add_error('quantity', f"Недостаточно товара! Доступно для списания: {stock.quantity}")

        return cleaned_data

class StockFilterForm(forms.Form):
    location = forms.ModelChoiceField(
        queryset=Location.objects.all(),
        required=False,
        empty_label="Все склады",
        widget=forms.Select(attrs={'class': 'form-select', 'onchange': 'this.form.submit();'})
    )
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Поиск по названию или артикулу...'}),
        label="Поиск товара"
    )

class InventoryDocumentForm(forms.ModelForm):
    class Meta:
        model = InventoryDocument
        fields = ['location']
        widgets = {
            'location': forms.Select(attrs={'class': 'form-select'})
        }

    def clean_location(self):
        selected_location = self.cleaned_data.get('location')
        
        if selected_location:
            active_document_exists = InventoryDocument.objects.filter(
                location=selected_location,
                is_closed=False
            ).exists()
            
            if active_document_exists:
                raise forms.ValidationError(
                    f"Ошибка: Для объекта '{selected_location.name}' уже запущен процесс инвентаризации. "
                    f"Сначала завершите или удалите предыдущий акт."
                )
                
        return selected_location

class InventoryLineForm(forms.ModelForm):
    class Meta:
        model = InventoryLine
        fields = ['actual_quantity']
        widgets = {
            'actual_quantity': forms.NumberInput(attrs={
                'class': 'form-control text-center', 
                'step': '0.001',
                'placeholder': 'Не задано'
            })
        }

    def clean_actual_quantity(self):
        actual_qty = self.cleaned_data.get('actual_quantity')
        
        item = self.instance.item
        
        if actual_qty is not None and item:
            if item.unit == 'pcs':
                if actual_qty % 1 != 0:
                    raise forms.ValidationError(f"Ошибка: '{item.name}' измеряется в целых штуках.")

        return actual_qty

InventoryLineFormSet = inlineformset_factory(
    parent_model=InventoryDocument,
    model=InventoryLine,
    form=InventoryLineForm,
    extra=0,
    can_delete=False,
)

class TurnoverReportForm(forms.Form):
    location = forms.ModelChoiceField(
        queryset=Location.objects.all(), 
        label="Склад", 
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    start_date = forms.DateField(
        label="Начало периода", 
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    end_date = forms.DateField(
        label="Конец периода", 
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
