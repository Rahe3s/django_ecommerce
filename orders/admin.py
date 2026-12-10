from django.contrib import admin

from .models import Address, Coupons

admin.site.register(Coupons)
admin.site.register(Address)
