from django.db import models
from django.contrib.auth.models import User
import uuid

# Módulo I: Estatus de Socio
class PerfilUsuario(models.Model):
    ROLES = [
        ('MIEMBRO', 'Miembro General'),
        ('SOCIO', 'Socio Activo'),
        ('TAQUILLERO', 'Taquillero'),
        ('ADMIN', 'Administrador'),
    ]
    usuario = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    rol = models.CharField(max_length=20, choices=ROLES, default='MIEMBRO')
    socio_activo = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Si es Socio Activo y aún no tiene registrada su venta de membresía, la crea
        if self.socio_activo or self.rol == 'SOCIO':
            ya_existe = ReporteVenta.objects.filter(
                usuario=self.usuario,
                tipo_venta='MEMBRESIA'
            ).exists()
            if not ya_existe:
                ReporteVenta.objects.create(
                    tipo_venta='MEMBRESIA',
                    usuario=self.usuario,
                    boletos_vendidos=0,
                    monto_cobrado=150.00,  # <--- Cambia aquí el precio de tu membresía
                )

    def __str__(self):
        return f"{self.usuario.username} - {self.rol}"

# Módulo II: Catálogo de Películas
class Pelicula(models.Model):
    titulo = models.CharField(max_length=150)
    sinopsis = models.TextField()
    clasificacion = models.CharField(max_length=10)  # Ej: A, B, B15, C
    duracion_minutos = models.PositiveIntegerField()
    poster = models.FileField(upload_to='posters/', blank=True, null=True)
    portada = models.FileField(upload_to='portadas/', blank=True, null=True)

    def __str__(self):
        return self.titulo

# Módulo II: Salas
class Sala(models.Model):
    nombre = models.CharField(max_length=50)  # Ej: Sala 1, Sala Principal
    capacidad = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.nombre} (Capacidad: {self.capacidad})"

# Módulo II: Programación de Cartelera
class Funcion(models.Model):
    pelicula = models.ForeignKey(Pelicula, on_delete=models.CASCADE)
    sala = models.ForeignKey(Sala, on_delete=models.CASCADE)
    fecha = models.DateField()
    hora_inicio = models.TimeField()
    aforo_disponible = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.pelicula.titulo} - {self.fecha} {self.hora_inicio}"

# Módulo III y IV: Reserva, Código RES-XXX y Tarifa $0
class Reserva(models.Model):
    ESTADO_PAGO = [
        ('PENDIENTE', 'Pendiente en Taquilla'),
        ('PAGADO', 'Pagado'),
    ]
    ESTADO_RESERVA = [
        ('RESERVADA', 'Reservada'),
        ('UTILIZADA', 'Utilizada'),
        ('CANCELADA', 'Cancelada'),
    ]

    usuario = models.ForeignKey(User, on_delete=models.CASCADE)
    funcion = models.ForeignKey(Funcion, on_delete=models.CASCADE)
    codigo_reserva = models.CharField(max_length=12, unique=True, editable=False)
    cantidad_boletos = models.PositiveIntegerField()
    monto_total = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    estado_pago = models.CharField(max_length=20, choices=ESTADO_PAGO, default='PENDIENTE')
    estado_reserva = models.CharField(max_length=20, choices=ESTADO_RESERVA, default='RESERVADA')
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # Genera el código único alfanumérico tipo RES-A1B2 (RF-08)
        if not self.codigo_reserva:
            self.codigo_reserva = f"RES-{uuid.uuid4().hex[:4].upper()}"
        super().save(*args, **kwargs)

        # Sincroniza automáticamente con la tabla independiente de ReporteVenta
        if self.estado_pago == 'PAGADO' and self.estado_reserva != 'CANCELADA':
            ReporteVenta.objects.update_or_create(
                reserva=self,
                defaults={
                    'funcion': self.funcion,
                    'usuario': self.usuario,
                    'boletos_vendidos': self.cantidad_boletos,
                    'monto_cobrado': self.monto_total,
                }
            )
        elif self.estado_reserva == 'CANCELADA':
            ReporteVenta.objects.filter(reserva=self).delete()

    def __str__(self):
        return f"{self.codigo_reserva} - {self.usuario.username}"

# Módulo V: Tabla Independiente de Reporte de Ventas (Boletos + Membresías)
class ReporteVenta(models.Model):
    TIPOS_VENTA = [
        ('BOLETO', 'Venta de Boletos'),
        ('MEMBRESIA', 'Suscripción de Socio'),
    ]
    tipo_venta = models.CharField(max_length=20, choices=TIPOS_VENTA, default='BOLETO')
    reserva = models.OneToOneField(Reserva, on_delete=models.CASCADE, related_name='reporte_venta', null=True, blank=True)
    funcion = models.ForeignKey(Funcion, on_delete=models.CASCADE, null=True, blank=True)
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    boletos_vendidos = models.PositiveIntegerField(default=0)
    monto_cobrado = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    fecha_venta = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        if self.tipo_venta == 'MEMBRESIA':
            return f"Membresía {self.usuario} - ${self.monto_cobrado}"
        return f"Venta {self.reserva.codigo_reserva} - ${self.monto_cobrado}"