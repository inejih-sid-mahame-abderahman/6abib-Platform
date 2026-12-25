from django.contrib import admin
from django.urls import path, include

from core import api_views

urlpatterns = [
       # --- Public API for Moneyé (must come BEFORE the catch-all) ---
    path('api/revenue/',              api_views.api_revenue,              name='api_revenue'),
    path('api/revenue/transactions/', api_views.api_revenue_transactions, name='api_revenue_transactions'),
    path('api/health/',               api_views.api_health,               name='api_health'),
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
]