"""Root URL configuration for the shop."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('home.urls')),
    path('shop/', include('shop.urls')),
    path('cart/', include('cart.urls')),
    path('checkout/', include('orders.urls')),
    path('accounts/', include('accounts.urls')),
    path('admin_dashboard/', include('admin_dashboard.urls')),
    path('product/<uuid:uid>/', include('product.urls')),
    path('order/', include('payment.urls')),
    path('profile/', include('user_profile.urls')),
]

# Serve uploaded files from Django only during development.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
