from django.urls import reverse_lazy, reverse
from django.views.generic import CreateView, ListView, UpdateView, DeleteView, View, TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.db import transaction
from django.db.models import Sum, Q, F, DecimalField
from django.db.models.functions import Coalesce
from django.contrib import messages
from django.utils.timezone import make_aware
from .models import Item, Location, Transaction, Stock, InventoryDocument, InventoryLine
from .forms import ItemForm, LocationForm, TransactionForm, StockFilterForm, InventoryDocumentForm, InventoryLineFormSet, TurnoverReportForm
from datetime import datetime, time
from decimal import Decimal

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

# Inventories

class InventoryListView(LoginRequiredMixin, ListView):
    model = InventoryDocument
    template_name = 'warehouse_manager/inventory_list.html'
    context_object_name = 'documents'
    ordering = ['-created_at']

class InventoryCreateView(LoginRequiredMixin, CreateView):
    model = InventoryDocument
    form_class = InventoryDocumentForm
    template_name = 'warehouse_manager/inventory_form.html'
    
    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save()
            
            stocks = Stock.objects.filter(location=self.object.location, quantity__gt=0)
            
            inventory_lines = []
            for stock in stocks:
                inventory_lines.append(InventoryLine(
                    document=self.object,
                    item=stock.item,
                    expected_quantity=stock.quantity,
                    actual_quantity=None
                ))
            
            InventoryLine.objects.bulk_create(inventory_lines)
            
        return redirect('inventory_update', pk=self.object.pk)

class InventoryUpdateView(LoginRequiredMixin, UpdateView):
    model = InventoryDocument
    template_name = 'warehouse_manager/inventory_update.html'
    fields = []
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context['formset'] = InventoryLineFormSet(self.request.POST, instance=self.object)
        else:
            context['formset'] = InventoryLineFormSet(instance=self.object)
        return context
        
    def form_valid(self, form):
        context = self.get_context_data()
        formset = context['formset']
        
        if formset.is_valid():
            with transaction.atomic():
                self.object = form.save()
                formset.save()
            messages.success(self.request, "Результаты пересчета сохранены (черновик).")
            return redirect('inventory_list')
            
        return self.render_to_response(self.get_context_data(form=form))

class InventoryCompleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        inventory_document = get_object_or_404(InventoryDocument, pk=pk)
        
        if inventory_document.is_closed:
            messages.error(request, "Документ уже проведен.")
            return redirect('inventory_list')
            
        lines = InventoryLine.objects.filter(document=inventory_document)
        
        if lines.filter(actual_quantity__isnull=True).exists():
            messages.error(request, "Ошибка проведения: Не для всех позиций указано фактическое количество. Заполните пустые поля.")
            return redirect('inventory_update', pk=inventory_document.pk)
            
        with transaction.atomic():
            for line in lines:
                actual_quantity = line.actual_quantity
                if actual_quantity is None:
                    raise ValueError("Обнаружено незаполненное фактическое количество.")

                difference = actual_quantity - line.expected_quantity
                
                if difference != 0:
                    Transaction.objects.create(
                        item=line.item,
                        transaction_type='ADJUSTMENT',
                        quantity=abs(difference),
                        user=request.user,
                        destination_location=inventory_document.location if difference > 0 else None,
                        source_location=inventory_document.location if difference < 0 else None
                    )
                    
                    stock_item, created = Stock.objects.get_or_create(
                        item=line.item, 
                        location=inventory_document.location
                    )
                    stock_item.quantity = actual_quantity
                    stock_item.save()
            
            inventory_document.is_closed = True
            inventory_document.save()
            messages.success(request, f"Инвентаризация №{inventory_document.pk} успешно проведена. Сформированы корректировки.")
            
        return redirect('inventory_list')
    
class TurnoverReportView(LoginRequiredMixin, TemplateView):
    template_name = 'warehouse_manager/turnover_report.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        form = TurnoverReportForm(self.request.GET or None)
        context['form'] = form

        if form.is_valid():
            location = form.cleaned_data['location']
            start_date = form.cleaned_data['start_date']
            end_date = form.cleaned_data['end_date']

            start_datetime = make_aware(datetime.combine(start_date, time.min))
            end_datetime = make_aware(datetime.combine(end_date, time.max))

            items_query = Item.objects.filter(
                Q(transaction__source_location=location) | 
                Q(transaction__destination_location=location)
            ).distinct()

            report_data = items_query.annotate(
                in_before=Coalesce(
                    Sum('transaction__quantity', filter=Q(
                        transaction__destination_location=location, 
                        transaction__created_at__lt=start_datetime
                    )), Decimal('0.000'), output_field=DecimalField()
                ),
                out_before=Coalesce(
                    Sum('transaction__quantity', filter=Q(
                        transaction__source_location=location, 
                        transaction__created_at__lt=start_datetime
                    )), Decimal('0.000'), output_field=DecimalField()
                ),
                period_in=Coalesce(
                    Sum('transaction__quantity', filter=Q(
                        transaction__destination_location=location, 
                        transaction__created_at__gte=start_datetime,
                        transaction__created_at__lte=end_datetime
                    )), Decimal('0.000'), output_field=DecimalField()
                ),
                period_out=Coalesce(
                    Sum('transaction__quantity', filter=Q(
                        transaction__source_location=location, 
                        transaction__created_at__gte=start_datetime,
                        transaction__created_at__lte=end_datetime
                    )), Decimal('0.000'), output_field=DecimalField()
                )
            ).annotate(
                initial_balance=F('in_before') - F('out_before'),
                end_balance=F('in_before') - F('out_before') + F('period_in') - F('period_out')
            )

            context['report_data'] = report_data
            context['location_name'] = location.name
            context['report_generated'] = True

        return context
