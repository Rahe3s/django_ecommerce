from django.contrib import admin

from .models import Order, OrderItem, Wallet


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product_variant', 'product_name', 'size', 'color', 'quantity', 'price')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('uid', 'user', 'final_amount', 'payment_method', 'payment_status', 'order_status', 'created_at')
    list_filter = ('payment_status', 'order_status', 'payment_method')
    inlines = [OrderItemInline]


admin.site.register(Wallet)
