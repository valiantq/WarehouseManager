from django.db import models
from django.contrib.auth.models import User
from decimal import Decimal

class Item(models.Model):
    """Хранит данные товара"""
    name = models.CharField(max_length=255, verbose_name="Наименование")
    sku = models.CharField(max_length=50, unique=True, verbose_name="Артикул/SKU")
    description = models.TextField(blank=True, null=True, verbose_name="Описание")

    def __str__(self):
        return f"{self.sku} | {self.name}"

class Location(models.Model):
    """Хранит данные места хранения (склад, зона, ячейка)"""
    name = models.CharField(max_length=100, unique=True, verbose_name="Место хранения")

    def __str__(self):
        return self.name

class Stock(models.Model):
    """Хранит данные остатка товара в месте хранения"""
    item = models.ForeignKey(Item, on_delete=models.CASCADE, verbose_name="Товар")
    location = models.ForeignKey(Location, on_delete=models.CASCADE, verbose_name="Место хранения")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), verbose_name="Количество")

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
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES, verbose_name="Тип операции")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Количество")
    
    source_location = models.ForeignKey(Location, related_name='outbound', on_delete=models.PROTECT, null=True, blank=True, verbose_name="Исходное место")
    destination_location = models.ForeignKey(Location, related_name='inbound', on_delete=models.PROTECT, null=True, blank=True, verbose_name="Целевое место")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата и время")
    user = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name="Оператор")

class InventoryDocument(models.Model):
    """Хранит данные об инвентаризации как событии"""
    location = models.ForeignKey(Location, on_delete=models.PROTECT, verbose_name="Зона пересчета")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата открытия")
    is_closed = models.BooleanField(default=False, verbose_name="Статус закрытия")

class InventoryLine(models.Model):
    """Хранит данные об инвентаризации конкретного товара"""
    document = models.ForeignKey(InventoryDocument, on_delete=models.CASCADE, related_name='lines')
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    expected_quantity = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Учетное количество")
    actual_quantity = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Фактическое количество")
