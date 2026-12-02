from django.contrib import admin
from .models import PerfilUsuario, Pelicula, Sala, Funcion, Reserva

admin.site.register(PerfilUsuario)
admin.site.register(Pelicula)
admin.site.register(Sala)
admin.site.register(Funcion)
admin.site.register(Reserva)