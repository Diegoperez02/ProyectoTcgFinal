# tcg_app/urls.py
from django.urls import path
from . import views  

app_name = 'tcg_app'

urlpatterns = [
    path('', views.login_view, name='login'), 
    path('index/', views.index_view, name='index'),
    path('register/', views.register_view, name='register'),
    path('perfil/', views.profile_view, name='perfil'),  
    path('logout/', views.logout_view, name='logout'),  
    path('buscar-cartas/', views.buscar_carta_view, name='buscar_cartas'),
    path('accionar-carta/', views.accionar_carta_view, name='accionar_carta'),
    path('inventario/', views.inventario_view, name='inventario'), 
    path('inventario/gestionar/<int:carta_id>/', views.gestionar_inventario_view, name='gestionar_inventario'),
    path('guardar-ubicacion/', views.guardar_ubicacion, name='guardar_ubicacion'),
    path('perfil/verificar/', views.verificar_carnet_view, name='verificar_carnet'),
    path('match/', views.match_view, name='match_view'),
    path('enviar-solicitud/<int:user_id>/', views.enviar_solicitud, name='enviar_solicitud'),
    path('solicitudes/', views.solicitudes_recibidas, name='solicitudes_recibidas'),
    path('aceptar/<int:friendship_id>/', views.aceptar_match_view, name='aceptar_solicitud'),
    path('solicitudes/rechazar/<int:solicitud_id>/', views.rechazar_solicitud, name='rechazar_solicitud'),
    path('amigos/', views.lista_amigos_view, name='lista_amigos'),
    path('match-intercambio/', views.match_intercambio_view, name='match_intercambio'),
    path('inventario/usuario/<int:user_id>/', views.ver_inventario, name='ver_inventario'),
    path('inventario-tienda/', views.inventario_view, name='inventario_tienda'),
    path('inventario/gestionar/<int:carta_id>/', views.gestionar_inventario_view, name='gestionar_inventario'),
    path('tienda/', views.tienda_view, name='tienda'),
    path('tienda/catalogo/', views.tienda_catalogo_view, name='tienda_catalogo'),
    path('tienda/stock/', views.tienda_stock_view, name='tienda_stock'),
    path('tienda/ventas/', views.tienda_ventas_view, name='tienda_ventas'),
    path('tienda/stock/actualizar/<int:carta_id>/', views.actualizar_stock_tienda_view, name='actualizar_stock_tienda'),
    path('eliminar-amigo/<int:amigo_id>/', views.eliminar_amigo, name='eliminar_amigo'),
    path('chat/<int:conversacion_id>/', views.sala_chat_view, name='sala_chat'),
    path('chat/<int:conversacion_id>/enviar/', views.enviar_mensaje_api, name='enviar_mensaje_api'),
    path('perfil/<int:usuario_id>/chat/', views.obtener_o_crear_chat_view, name='abrir_chat_perfil'),    
    path('chat/<int:conversacion_id>/', views.sala_chat_view, name='sala_chat'),
    path('tiendas/', views.directorio_tiendas_view, name='directorio_tiendas'),
    path('tiendas/<int:tienda_id>/catalogo/', views.catalogo_publico_tienda_view, name='catalogo_publico_tienda'),
]

