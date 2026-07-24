from api.views import redirect_by_short_id
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('s/<slug:short_id>/', redirect_by_short_id,
         name='short-link-redirect'),
    path('api/', include('api.urls')),
]
