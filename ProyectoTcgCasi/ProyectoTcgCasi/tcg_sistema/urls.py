# tcg_sistema/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    # 🔥 REPARADO: Sintaxis limpia y directa. 
    # Django leerá el 'app_name' directamente desde tu tcg_app/urls.py
    path('', include('tcg_app.urls')),
]

# Servidor de archivos multimedia para las cédulas en desarrollo
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)