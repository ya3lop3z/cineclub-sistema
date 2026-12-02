from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Autenticación
    path('login/', views.iniciar_sesion, name='login'),
    path('registro/', views.registro_usuario, name='registro'),
    path('logout/', views.cerrar_sesion, name='logout'),

    # Cartelera, Reservas y Membresía
    path('', views.lista_cartelera, name='cartelera'),
    path('reservar/<int:funcion_id>/', views.reservar_boleto, name='reservar'),
    path('boleto/<int:reserva_id>/', views.detalle_reserva, name='detalle_reserva'),
    path('boleto/<int:reserva_id>/cancelar/', views.cancelar_reserva, name='cancelar_reserva'),
    path('mis-boletos/', views.mis_reservas, name='mis_reservas'),
    path('membresia/', views.gestion_membresia, name='membresia'),

    # Taquilla
    path('taquilla/', views.modulo_taquilla, name='taquilla'),
    path('taquilla/validar/<int:reserva_id>/', views.validar_acceso_taquilla, name='validar_acceso'),

    # Panel Administrador (Corte de Caja, Catálogo BD y Personal)
    path('panel-admin/', views.dashboard_admin, name='dashboard_admin'),
    path('panel-admin/catalogo/', views.admin_catalogo_accion, name='admin_catalogo_accion'),
    path('panel-admin/personal/', views.admin_personal_accion, name='admin_personal_accion'),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)