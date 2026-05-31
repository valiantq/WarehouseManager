from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Q
from .models import Item, Location, Transaction, Stock
from .forms import ItemForm, LocationForm, TransactionForm, StockFilterForm

# Items

class ItemListView(ListView):
    model = Item
    template_name = 'warehouse_manager/item_list.html'
    context_object_name = 'items'

class ItemCreateView(CreateView):
    model = Item
    form_class = ItemForm
    template_name = 'warehouse_manager/item_form.html'
    success_url = reverse_lazy('item_list')

class ItemUpdateView(UpdateView):
    model = Item
    form_class = ItemForm
    template_name = 'warehouse_manager/item_form.html'
    success_url = reverse_lazy('item_list')

class ItemDeleteView(DeleteView):
    model = Item
    template_name = 'warehouse_manager/item_confirm_delete.html'
    success_url = reverse_lazy('item_list')

# Locations

class LocationListView(ListView):
    model = Location
    template_name = 'warehouse_manager/location_list.html'
    context_object_name = 'locations'

class LocationCreateView(CreateView):
    model = Location
    form_class = LocationForm
    template_name = 'warehouse_manager/location_form.html'
    success_url = reverse_lazy('location_list')

class LocationUpdateView(UpdateView):
    model = Location
    form_class = LocationForm
    template_name = 'warehouse_manager/location_form.html'
    success_url = reverse_lazy('location_list')

class LocationDeleteView(DeleteView):
    model = Location
    template_name = 'warehouse_manager/location_confirm_delete.html'
    success_url = reverse_lazy('location_list')

# Transactions

class TransactionListView(ListView):
    model = Transaction
    template_name = 'warehouse_manager/transaction_list.html'
    context_object_name = 'transactions'
    ordering = ['-created_at'] 

class TransactionCreateView(LoginRequiredMixin, CreateView):
    model = Transaction
    form_class = TransactionForm
    template_name = 'warehouse_manager/transaction_form.html'
    success_url = reverse_lazy('transaction_list')

    def form_valid(self, form):
        form.instance.user = self.request.user
        
        with transaction.atomic():
            response = super().form_valid(form)
            t = form.instance
            
            if t.transaction_type == 'RECEIPT':
                stock, created = Stock.objects.get_or_create(item=t.item, location=t.destination_location)
                stock.quantity += t.quantity
                stock.save()
                
            elif t.transaction_type == 'ISSUE':
                stock = Stock.objects.get(item=t.item, location=t.source_location)
                stock.quantity -= t.quantity
                stock.save()
                
            elif t.transaction_type == 'TRANSFER':
                src_stock = Stock.objects.get(item=t.item, location=t.source_location)
                src_stock.quantity -= t.quantity
                src_stock.save()
                
                dst_stock, created = Stock.objects.get_or_create(item=t.item, location=t.destination_location)
                dst_stock.quantity += t.quantity
                dst_stock.save()
                
        return response

# Stocks

class StockListView(LoginRequiredMixin, ListView):
    model = Stock
    template_name = 'warehouse_manager/stock_list.html'
    context_object_name = 'stocks'

    def get_queryset(self):
        queryset = Stock.objects.select_related('item', 'location').all()
        
        form = StockFilterForm(self.request.GET)
        
        if form.is_valid():
            location = form.cleaned_data.get('location')
            search = form.cleaned_data.get('search')
            
            if location:
                queryset = queryset.filter(location=location)
                
            if search:
                queryset = queryset.filter(
                    Q(item__name__icontains=search) | 
                    Q(item__sku__icontains=search)
                )
                
        return queryset.order_by('location__name', 'item__name')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filter_form'] = StockFilterForm(self.request.GET)
        return context
