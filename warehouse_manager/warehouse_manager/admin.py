from django.contrib import admin
from .models import Item, Location, Stock, Transaction, InventoryDocument

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('id', 'created_at', 'transaction_type', 'item', 'quantity', 'source_location', 'destination_location')
    
    search_fields = ('item__name', 'item__sku')
    
    list_filter = ('transaction_type', 'source_location', 'destination_location')
    
    date_hierarchy = 'created_at' 
    
    ordering = ('-created_at',)

admin.site.register(Item)
admin.site.register(Location)
admin.site.register(Stock)
admin.site.register(InventoryDocument)
