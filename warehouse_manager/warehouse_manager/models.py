from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from django.db.models import Q

class Item(models.Model):
    """Хранит данные товара"""
    UNIT_CHOICES = [
        ('pcs', 'шт'),
        ('kg', 'кг'),
        ('l', 'л'),
        ('m', 'м'),
    ]

    name = models.CharField(max_length=255, db_index=True, verbose_name="Наименование")
    sku = models.CharField(max_length=50, unique=True, verbose_name="Артикул/SKU")
    description = models.TextField(blank=True, null=True, verbose_name="Описание")
    unit = models.CharField(max_length=5, choices=UNIT_CHOICES, default='pcs', verbose_name="Единица измерения")

    def __str__(self):
        return f"{self.sku} | {self.name}"

class Location(models.Model):
    """Хранит данные места хранения (склад, зона, ячейка)"""
    name = models.CharField(max_length=100, unique=True, verbose_name="Место хранения")

    def __str__(self):
        return self.name

class Stock(models.Model):
    """Хранит данные остатка товара в месте хранения"""
    item = models.ForeignKey(Item, on_delete=models.PROTECT, verbose_name="Товар")
    location = models.ForeignKey(Location, on_delete=models.PROTECT, verbose_name="Место хранения")
    quantity = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal('0.00'),
                                    validators=[MinValueValidator(Decimal('0.00'))], verbose_name="Количество")

    class Meta:
        unique_together = ('item', 'location')

class Transaction(models.Model):
    """Хранит данные о движении товара"""
    TRANSACTION_TYPES = [
        ('RECEIPT', 'Приемка'),
        ('ISSUE', 'Выдача'),
        ('TRANSFER', 'Перемещение'),
        ('INVENTORY', 'Инвентаризация (корректировка)'),
    ]

    item = models.ForeignKey(Item, on_delete=models.PROTECT, verbose_name="Товар")
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES, db_index=True, verbose_name="Тип операции")
    quantity = models.DecimalField(max_digits=10, decimal_places=3,
                                   validators=[MinValueValidator(Decimal('0.00'))],  verbose_name="Количество")
    
    source_location = models.ForeignKey(Location, related_name='outbound', on_delete=models.PROTECT, null=True, blank=True, verbose_name="Исходное место")
    destination_location = models.ForeignKey(Location, related_name='inbound', on_delete=models.PROTECT, null=True, blank=True, verbose_name="Целевое место")
    
    created_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="Дата и время")
    user = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name="Оператор")
    
    def clean(self):
        if self.transaction_type == 'RECEIPT' and (self.source_location is not None or self.destination_location is None):
            raise ValidationError("При приемке должно быть указано только целевое место.")
        
        if self.transaction_type == 'ISSUE' and (self.source_location is None or self.destination_location is not None):
            raise ValidationError("При выдаче должно быть указано только исходное место.")
        
        if self.transaction_type == 'TRANSFER' and (self.source_location is None or self.destination_location is None):
            raise ValidationError("При перемещении должны быть указаны оба места хранения.")
            
        if self.source_location and self.destination_location and self.source_location == self.destination_location:
            raise ValidationError("Исходное и целевое места хранения не могут совпадать.")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(source_location__isnull=True) | 
                    models.Q(destination_location__isnull=True) | 
                    ~models.Q(source_location=models.F('destination_location'))
                ),
                name='check_locations_are_different'
            )
        ]

        indexes = [
            models.Index(fields=['item', 'created_at'], name='idx_transaction_item_date'),
            models.Index(fields=['source_location', 'created_at'], name='idx_trans_source_date'),
            models.Index(fields=['destination_location', 'created_at'], name='idx_trans_dest_date'),
        ]

class InventoryDocument(models.Model):
    """Хранит данные об инвентаризации как событии"""
    location = models.ForeignKey(Location, on_delete=models.PROTECT, verbose_name="Зона пересчета")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="Дата открытия")
    is_closed = models.BooleanField(default=False, db_index=True, verbose_name="Статус закрытия")

    constraints = [
            models.UniqueConstraint(
                fields=['location'],
                condition=models.Q(is_closed=False),
                name='unique_active_inventory_per_location'
            )
        ]

class InventoryLine(models.Model):
    """Хранит данные об инвентаризации конкретного товара"""
    document = models.ForeignKey(InventoryDocument, on_delete=models.CASCADE, related_name='lines')
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    expected_quantity = models.DecimalField(max_digits=10, decimal_places=3,
                                             validators=[MinValueValidator(Decimal('0.00'))], verbose_name="Учетное количество")
    actual_quantity = models.DecimalField(max_digits=10, decimal_places=3,
                                          validators=[MinValueValidator(Decimal('0.00'))],
                                          null=True, blank=True, verbose_name="Фактическое количество")
    
    class Meta:
        unique_together = ('document', 'item')
