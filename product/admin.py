from django.contrib import admin

from .models import Category, ProductVariant, productImages, products


class ProductImageInline(admin.TabularInline):
    model = productImages
    extra = 0


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0


@admin.register(products)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('product_name', 'category', 'price', 'created_date')
    list_filter = ('category',)
    search_fields = ('product_name',)
    inlines = [ProductVariantInline, ProductImageInline]


admin.site.register(Category)
