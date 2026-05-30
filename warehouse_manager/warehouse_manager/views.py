from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, DeleteView
from .models import Item, Location
from .forms import ItemForm, LocationForm

# Item forms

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

# Location Forms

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
