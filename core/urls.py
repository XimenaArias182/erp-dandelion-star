from django.urls import re_path
from django.views.static import serve
from productos.views import producto_detalle_variantes, producto_agregar_color, producto_eliminar_color, producto_agregar_imagenes, producto_eliminar_imagen, api_catalogo_variantes
# core/urls.py — agregar las rutas de API y token
from django.contrib import admin
from django.urls import path, include 
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.authtoken.views import obtain_auth_token
from . import views
from catalogo.webhook_views import stripe_webhook

# Importar y combinar todas las URLs de la API
from productos.api_urls   import urlpatterns as productos_api
from clientes.api_urls    import urlpatterns as clientes_api
from proveedores.api_urls import urlpatterns as proveedores_api
from ventas.api_urls      import urlpatterns as ventas_api

api_urlpatterns = (
    productos_api +
    clientes_api  +
    proveedores_api +
    ventas_api
)

urlpatterns = [

    path("productos/<int:pk>/vista/", producto_detalle_variantes, name="producto_detalle_variantes"),
    path("productos/<int:pk>/colores/agregar/", producto_agregar_color, name="producto_agregar_color"),
    path("productos/<int:pk>/colores/<int:color_id>/eliminar/", producto_eliminar_color, name="producto_eliminar_color"),
    path("productos/<int:pk>/imagenes/agregar/", producto_agregar_imagenes, name="producto_agregar_imagenes"),
    path("productos/<int:pk>/imagenes/<int:img_id>/eliminar/", producto_eliminar_imagen, name="producto_eliminar_imagen"),
    path("api/productos/variantes/", api_catalogo_variantes, name="api_catalogo_variantes"),

    path('admin/',      admin.site.urls),
    path('',            views.bienvenida,             name='inicio'),
    path('accounts/',   include('allauth.urls')),
    path('logo/', views.logo, name='logo'),

    # Webhook de Stripe en la raíz
    path('webhook/stripe/', stripe_webhook, name='stripe_webhook'),

    # API REST
    path('api/',        include((api_urlpatterns, 'api'))),
    path('api/auth/token/', obtain_auth_token, name='api_token'),
    # Apps del ERP (interfaz web)
    path('catalogo/', include('catalogo.urls', namespace='catalogo')),
    path('clientes/',    include('clientes.urls',    namespace='clientes')),
    path('proveedores/', include('proveedores.urls', namespace='proveedores')),
    path('productos/',   include('productos.urls',   namespace='productos')),
    path('ventas/',      include('ventas.urls',       namespace='ventas')),
    path('reportes/',    include('reportes.urls',     namespace='reportes')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

from django.conf import settings
from django.conf.urls.static import static

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
urlpatterns += [re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT})]

from django.urls import re_path as _media_re_path
from core.media_serve import serve_media_file as _serve_media_file
urlpatterns = [
    _media_re_path(r'^media/(?P<path>.*)$', _serve_media_file),
] + urlpatterns
