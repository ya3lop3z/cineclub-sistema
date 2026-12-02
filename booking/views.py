import re
import uuid
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.db import transaction, IntegrityError
from django.contrib import messages
from .models import Pelicula, Sala, Funcion, Reserva, PerfilUsuario


def es_personal_taquilla(user):
    if user.is_staff or user.is_superuser:
        return True
    perfil, _ = PerfilUsuario.objects.get_or_create(usuario=user)
    return perfil.rol in ['TAQUILLERO', 'ADMIN']


def es_admin(user):
    if user.is_superuser:
        return True
    perfil, _ = PerfilUsuario.objects.get_or_create(usuario=user)
    return perfil.rol == 'ADMIN'


# --- AUTENTICACIÓN Y REGISTRO ---

def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect('cartelera')

    if request.method == 'POST':
        tipo_actor = request.POST.get('tipo_actor', 'CLIENTE')
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            usuario = form.get_user()
            perfil, _ = PerfilUsuario.objects.get_or_create(usuario=usuario)

            if tipo_actor == 'ADMIN':
                if not (usuario.is_superuser or perfil.rol == 'ADMIN'):
                    messages.error(request, "Acceso denegado: Esta cuenta no tiene permisos de Administrador.")
                    return render(request, 'booking/login.html', {'form': form})
                login(request, usuario)
                return redirect('dashboard_admin')

            elif tipo_actor == 'TAQUILLERO':
                if not (usuario.is_staff or usuario.is_superuser or perfil.rol in ['TAQUILLERO', 'ADMIN']):
                    messages.error(request, "Acceso denegado: Esta cuenta no tiene permisos de Taquillero.")
                    return render(request, 'booking/login.html', {'form': form})
                login(request, usuario)
                return redirect('taquilla')
            elif tipo_actor == 'TECNICO':
                if not usuario.is_superuser:
                    messages.error(request, "Acceso denegado: El acceso Técnico es exclusivo para superusuarios de soporte.")
                    return render(request, 'booking/login.html', {'form': form})
                login(request, usuario)
                return redirect('/admin/')
            else:
                login(request, usuario)
                return redirect('cartelera')
        else:
            messages.error(request, "Usuario/nombre o contraseña/código incorrectos.")
    else:
        form = AuthenticationForm()

    return render(request, 'booking/login.html', {'form': form})


def registro_usuario(request):
    if request.user.is_authenticated:
        return redirect('cartelera')

    username_valor = ''

    if request.method == 'POST':
        username_valor = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        errores = []

        # 1. Validar nombre de usuario
        if not username_valor:
            errores.append("Debes ingresar un nombre de usuario.")
        elif not re.match(r'^[a-zA-Z0-9_.-]+$', username_valor):
            errores.append("El usuario solo puede contener letras, números, guiones o puntos (sin espacios).")
        elif User.objects.filter(username__iexact=username_valor).exists():
            errores.append(f"El usuario '{username_valor}' ya existe. Elige otro nombre o inicia sesión.")

        # 2. Validar reglas personalizadas de contraseña
        if not password:
            errores.append("Debes ingresar una contraseña.")
        else:
            if not password.isalnum():
                errores.append("La contraseña solo debe llevar letras y números (sin caracteres especiales ni espacios).")
            if not re.search(r'[A-Z]', password):
                errores.append("La contraseña debe incluir al menos una letra mayúscula.")
            if not re.search(r'[a-zA-Z]', password) or not re.search(r'\d', password):
                errores.append("La contraseña debe combinar letras y números.")

        if password != confirm_password:
            errores.append("Las contraseñas no coinciden.")

        if errores:
            for err in errores:
                messages.error(request, err)
            return render(request, 'booking/registro.html', {'username_valor': username_valor})

        try:
            with transaction.atomic():
                usuario = User.objects.create_user(username=username_valor, password=password)
                PerfilUsuario.objects.get_or_create(
                    usuario=usuario,
                    defaults={'rol': 'MIEMBRO', 'socio_activo': False}
                )
            login(request, usuario)
            messages.success(request, f"¡Bienvenido al Cineclub, {usuario.username}! Tu cuenta ha sido creada.")
            return redirect('cartelera')
        except IntegrityError:
            messages.error(request, "Ese nombre de usuario ya fue registrado. Por favor elige otro.")

    return render(request, 'booking/registro.html', {'username_valor': username_valor})


def cerrar_sesion(request):
    logout(request)
    messages.info(request, "Has cerrado sesión correctamente.")
    return redirect('login')

# --- CARTELERA Y RESERVAS ---

@login_required
def lista_cartelera(request):
    funciones = (
        Funcion.objects.select_related('pelicula', 'sala')
        .filter(aforo_disponible__gt=0)
        .order_by('pelicula__titulo', 'fecha', 'hora_inicio')
    )

    cartelera_agrupada = {}
    for f in funciones:
        capacidad = f.sala.capacidad
        porcentaje_disponible = (f.aforo_disponible / capacidad * 100) if capacidad > 0 else 0

        if porcentaje_disponible > 50:
            nivel_cupo = 'ALTO'       # > 50% libre: solo muestra el horario
        elif porcentaje_disponible > 20:
            nivel_cupo = 'MEDIO'      # 21% a 50% libre: señal amarilla
        else:
            nivel_cupo = 'BAJO'       # <= 20% libre: señal roja (últimos lugares)

        pelicula_id = f.pelicula.id
        if pelicula_id not in cartelera_agrupada:
            cartelera_agrupada[pelicula_id] = {
                'pelicula': f.pelicula,
                'funciones': []
            }

        cartelera_agrupada[pelicula_id]['funciones'].append({
            'objeto': f,
            'nivel_cupo': nivel_cupo,
            'porcentaje_libre': round(porcentaje_disponible),
        })

    return render(request, 'booking/cartelera.html', {
        'cartelera': list(cartelera_agrupada.values())
    })

@login_required
def reservar_boleto(request, funcion_id):
    funcion = get_object_or_404(Funcion, id=funcion_id)
    perfil, _ = PerfilUsuario.objects.get_or_create(usuario=request.user)
    es_socio = (perfil.rol == 'SOCIO' or perfil.socio_activo)
    precio_unitario = 0.00 if es_socio else 50.00

    if request.method == 'POST':
        cantidad = int(request.POST.get('cantidad', 1))
        if cantidad < 1:
            messages.error(request, "Debes seleccionar al menos 1 boleto.")
            return redirect('reservar', funcion_id=funcion.id)

        with transaction.atomic():
            funcion_refrescada = Funcion.objects.select_for_update().get(id=funcion.id)

            if cantidad > funcion_refrescada.aforo_disponible:
                messages.error(request, f"Cupo insuficiente. Lugares disponibles: {funcion_refrescada.aforo_disponible}")
                return redirect('cartelera')

            monto_total = precio_unitario * cantidad

            funcion_refrescada.aforo_disponible -= cantidad
            funcion_refrescada.save()

            reserva = Reserva.objects.create(
                usuario=request.user,
                funcion=funcion_refrescada,
                cantidad_boletos=cantidad,
                monto_total=monto_total,
                estado_pago='PAGADO' if monto_total == 0 else 'PENDIENTE'
            )

            return redirect('detalle_reserva', reserva_id=reserva.id)

    return render(request, 'booking/reservar.html', {
        'funcion': funcion,
        'es_socio': es_socio,
        'precio_unitario': precio_unitario
    })


@login_required
def detalle_reserva(request, reserva_id):
    reserva = get_object_or_404(Reserva, id=reserva_id)
    if reserva.usuario != request.user and not es_personal_taquilla(request.user):
        messages.error(request, "No tienes permiso para ver este boleto.")
        return redirect('cartelera')

    return render(request, 'booking/detalle_reserva.html', {'reserva': reserva})


@login_required
def mis_reservas(request):
    reservas = Reserva.objects.filter(usuario=request.user).order_by('-fecha_creacion')
    return render(request, 'booking/mis_reservas.html', {'reservas': reservas})


@login_required
def cancelar_reserva(request, reserva_id):
    if request.method != 'POST':
        return redirect('mis_reservas')

    with transaction.atomic():
        reserva = get_object_or_404(Reserva.objects.select_for_update(), id=reserva_id)

        if reserva.usuario != request.user:
            messages.error(request, "No tienes permiso para cancelar esta reserva.")
            return redirect('mis_reservas')

        if reserva.estado_reserva != 'RESERVADA':
            messages.error(request, f"No se puede cancelar un boleto en estado '{reserva.get_estado_reserva_display()}'.")
            return redirect('mis_reservas')

        funcion = Funcion.objects.select_for_update().get(id=reserva.funcion.id)
        funcion.aforo_disponible += reserva.cantidad_boletos
        funcion.save()

        reserva.estado_reserva = 'CANCELADA'
        reserva.save()

        messages.success(
            request,
            f"Reserva {reserva.codigo_reserva} cancelada. Se devolvieron {reserva.cantidad_boletos} lugar(es) disponibles."
        )

    return redirect('mis_reservas')


# --- GESTIÓN DE MEMBRESÍA / LICENCIA DE SOCIO ---

@login_required
def gestion_membresia(request):
    perfil, _ = PerfilUsuario.objects.get_or_create(usuario=request.user)
    es_socio = (perfil.rol == 'SOCIO' or perfil.socio_activo)

    if request.method == 'POST':
        accion = request.POST.get('accion', 'activar')

        if accion == 'cancelar':
            perfil.socio_activo = False
            if perfil.rol == 'SOCIO':
                perfil.rol = 'MIEMBRO'
            perfil.save()
            messages.info(request, "Has cancelado tu licencia de Socio. Tu cuenta volvió a tarifa Miembro General ($50.00).")
            return redirect('membresia')

        plan = request.POST.get('plan', 'MENSUAL')
        titular = request.POST.get('titular', '').strip()
        numero_tarjeta = request.POST.get('numero_tarjeta', '').replace(' ', '')
        expiracion = request.POST.get('expiracion', '').strip()
        cvv = request.POST.get('cvv', '').strip()

        if not titular or len(numero_tarjeta) < 13 or not numero_tarjeta.isdigit() or not expiracion or len(cvv) < 3 or not cvv.isdigit():
            messages.error(request, "Por favor completa correctamente los datos de la tarjeta (16 dígitos, vencimiento y CVV).")
            return redirect('membresia')

        monto = "120.00" if plan == 'MENSUAL' else "1,100.00"
        nombre_plan = "Mensual" if plan == 'MENSUAL' else "Anual"
        folio = f"TXN-{uuid.uuid4().hex[:6].upper()}"

        perfil.socio_activo = True
        if perfil.rol == 'MIEMBRO':
            perfil.rol = 'SOCIO'
        perfil.save()

        messages.success(
            request,
            f"¡Pago aprobado (Folio: {folio})! Licencia de Socio ({nombre_plan}) activada por ${monto} MXN. Ahora tus boletos cuestan $0.00."
        )
        return redirect('membresia')

    return render(request, 'booking/membresia.html', {
        'perfil': perfil,
        'es_socio': es_socio,
    })


# --- MÓDULO DE TAQUILLA ---

@login_required
def modulo_taquilla(request):
    if not es_personal_taquilla(request.user):
        messages.error(request, "Acceso denegado: El módulo de Taquilla es exclusivo para personal autorizado.")
        return redirect('cartelera')

    reserva = None
    codigo = request.GET.get('codigo', '').strip()

    if codigo:
        try:
            reserva = Reserva.objects.get(codigo_reserva__iexact=codigo)
        except Reserva.DoesNotExist:
            messages.error(request, "Código inválido o reserva inexistente.")

    return render(request, 'booking/taquilla.html', {'reserva': reserva, 'codigo': codigo})


@login_required
def validar_acceso_taquilla(request, reserva_id):
    if not es_personal_taquilla(request.user):
        messages.error(request, "Acceso denegado: No tienes permisos para autorizar ingresos.")
        return redirect('cartelera')

    reserva = get_object_or_404(Reserva, id=reserva_id)

    if reserva.estado_reserva == 'UTILIZADA':
        messages.error(request, "Este código ya ha sido utilizado anteriormente.")
    elif reserva.estado_reserva == 'CANCELADA':
        messages.error(request, "Esta reserva fue cancelada por el usuario y ya no es válida.")
    else:
        reserva.estado_pago = 'PAGADO'
        reserva.estado_reserva = 'UTILIZADA'
        reserva.save()
        messages.success(request, f"Acceso autorizado para {reserva.usuario.username}. Boleto validado correctamente.")

    return redirect('taquilla')


# --- PANEL ADMINISTRADOR (SIDEBAR: CORTE DE CAJA, CATÁLOGO Y PERSONAL) ---

@login_required
def dashboard_admin(request):
    if not es_admin(request.user):
        messages.error(request, "Acceso denegado: El Panel de Administración es exclusivo para Administradores.")
        return redirect('cartelera')

    seccion = request.GET.get('seccion', 'caja')

    # Datos Sección 1: Corte de Caja
    reservas_activas = Reserva.objects.exclude(estado_reserva='CANCELADA')
    recaudacion_total = sum(r.monto_total for r in reservas_activas.filter(estado_pago='PAGADO'))
    pendiente_cobro = sum(r.monto_total for r in reservas_activas.filter(estado_pago='PENDIENTE'))
    boletos_socios = sum(r.cantidad_boletos for r in reservas_activas.filter(monto_total=0))
    boletos_pagados = sum(r.cantidad_boletos for r in reservas_activas.filter(monto_total__gt=0))

    funciones = Funcion.objects.select_related('pelicula', 'sala').all().order_by('fecha', 'hora_inicio')
    reporte_funciones = []
    for f in funciones:
        capacidad = f.sala.capacidad
        vendidos = max(0, capacidad - f.aforo_disponible)
        ocupacion = round((vendidos / capacidad) * 100, 1) if capacidad > 0 else 0
        reservas_f = f.reserva_set.exclude(estado_reserva='CANCELADA')
        recaudado_f = sum(r.monto_total for r in reservas_f.filter(estado_pago='PAGADO'))
        pendiente_f = sum(r.monto_total for r in reservas_f.filter(estado_pago='PENDIENTE'))

        reporte_funciones.append({
            'funcion': f,
            'capacidad': capacidad,
            'vendidos': vendidos,
            'ocupacion': ocupacion,
            'recaudado': recaudado_f,
            'pendiente': pendiente_f,
        })

    # Datos Sección 2: Películas, Salas y Funciones
    peliculas = Pelicula.objects.all().order_by('-id')
    salas = Sala.objects.all().order_by('nombre')

    # Datos Sección 3: Usuarios y Roles
    usuarios = User.objects.select_related('perfil').all().order_by('username')
    for u in usuarios:
        PerfilUsuario.objects.get_or_create(usuario=u)

    return render(request, 'booking/dashboard_admin.html', {
        'seccion': seccion,
        'recaudacion_total': recaudacion_total,
        'pendiente_cobro': pendiente_cobro,
        'boletos_socios': boletos_socios,
        'boletos_pagados': boletos_pagados,
        'total_boletos': boletos_socios + boletos_pagados,
        'reporte_funciones': reporte_funciones,
        'peliculas': peliculas,
        'salas': salas,
        'funciones': funciones,
        'usuarios': usuarios,
    })


@login_required
def admin_catalogo_accion(request):
    if not es_admin(request.user):
        return redirect('cartelera')

    if request.method == 'POST':
        tipo = request.POST.get('tipo')

        # --- SALAS ---
        if tipo == 'crear_sala':
            nombre = request.POST.get('nombre', '').strip()
            capacidad = int(request.POST.get('capacidad', 0))
            if nombre and capacidad > 0:
                Sala.objects.create(nombre=nombre, capacidad=capacidad)
                messages.success(request, f"Sala '{nombre}' agregada con capacidad para {capacidad} lugares.")

        elif tipo == 'editar_sala':
            sala = get_object_or_404(Sala, id=request.POST.get('id'))
            nombre = request.POST.get('nombre', '').strip()
            nueva_capacidad = int(request.POST.get('capacidad', 0))
            if nombre and nueva_capacidad > 0:
                diferencia = nueva_capacidad - sala.capacidad
                sala.nombre = nombre
                sala.capacidad = nueva_capacidad
                sala.save()
                # Actualiza el aforo disponible de sus funciones respetando boletos ya vendidos
                for f in Funcion.objects.filter(sala=sala):
                    f.aforo_disponible = max(0, f.aforo_disponible + diferencia)
                    f.save()
                messages.success(request, f"Sala '{nombre}' actualizada correctamente.")

        elif tipo == 'eliminar_sala':
            sala = get_object_or_404(Sala, id=request.POST.get('id'))
            nombre = sala.nombre
            sala.delete()
            messages.info(request, f"Sala '{nombre}' eliminada.")

        # --- PELÍCULAS ---
       # --- PELÍCULAS ---
        elif tipo == 'crear_pelicula':
            titulo = request.POST.get('titulo', '').strip()
            clasificacion = request.POST.get('clasificacion', 'B')
            duracion = int(request.POST.get('duracion_minutos', 90))
            sinopsis = request.POST.get('sinopsis', '').strip()
            poster = request.FILES.get('poster')
            portada = request.FILES.get('portada')
            if titulo and duracion > 0:
                Pelicula.objects.create(
                    titulo=titulo,
                    clasificacion=clasificacion,
                    duracion_minutos=duracion,
                    sinopsis=sinopsis or "Sin sinopsis registrada.",
                    poster=poster,
                    portada=portada
                )
                messages.success(request, f"Película '{titulo}' dada de alta en el catálogo.")

        elif tipo == 'editar_pelicula':
            pelicula = get_object_or_404(Pelicula, id=request.POST.get('id'))
            titulo = request.POST.get('titulo', '').strip()
            clasificacion = request.POST.get('clasificacion', 'B')
            duracion = int(request.POST.get('duracion_minutos', 90))
            sinopsis = request.POST.get('sinopsis', '').strip()
            if titulo and duracion > 0:
                pelicula.titulo = titulo
                pelicula.clasificacion = clasificacion
                pelicula.duracion_minutos = duracion
                pelicula.sinopsis = sinopsis or "Sin sinopsis registrada."
                if request.FILES.get('poster'):
                    pelicula.poster = request.FILES.get('poster')
                if request.FILES.get('portada'):
                    pelicula.portada = request.FILES.get('portada')
                pelicula.save()
                messages.success(request, f"Película '{titulo}' modificada correctamente.")
                
        elif tipo == 'eliminar_pelicula':
            pelicula = get_object_or_404(Pelicula, id=request.POST.get('id'))
            titulo = pelicula.titulo
            pelicula.delete()
            messages.info(request, f"Película '{titulo}' dada de baja.")

        # --- FUNCIONES ---
        elif tipo == 'crear_funcion':
            pelicula_id = request.POST.get('pelicula_id')
            sala_id = request.POST.get('sala_id')
            fecha = request.POST.get('fecha')
            hora_inicio = request.POST.get('hora_inicio')
            if pelicula_id and sala_id and fecha and hora_inicio:
                pelicula = get_object_or_404(Pelicula, id=pelicula_id)
                sala = get_object_or_404(Sala, id=sala_id)
                Funcion.objects.create(
                    pelicula=pelicula,
                    sala=sala,
                    fecha=fecha,
                    hora_inicio=hora_inicio,
                    aforo_disponible=sala.capacidad
                )
                messages.success(request, f"Función programada: {pelicula.titulo} en {sala.nombre} ({fecha} {hora_inicio}).")

        elif tipo == 'editar_funcion':
            funcion = get_object_or_404(Funcion, id=request.POST.get('id'))
            pelicula_id = request.POST.get('pelicula_id')
            sala_id = request.POST.get('sala_id')
            fecha = request.POST.get('fecha')
            hora_inicio = request.POST.get('hora_inicio')
            if pelicula_id and sala_id and fecha and hora_inicio:
                pelicula = get_object_or_404(Pelicula, id=pelicula_id)
                nueva_sala = get_object_or_404(Sala, id=sala_id)
                boletos_vendidos = max(0, funcion.sala.capacidad - funcion.aforo_disponible)

                funcion.pelicula = pelicula
                funcion.sala = nueva_sala
                funcion.fecha = fecha
                funcion.hora_inicio = hora_inicio
                funcion.aforo_disponible = max(0, nueva_sala.capacidad - boletos_vendidos)
                funcion.save()
                messages.success(request, f"Función actualizada: {pelicula.titulo} ({fecha} {hora_inicio}).")

        elif tipo == 'eliminar_funcion':
            funcion = get_object_or_404(Funcion, id=request.POST.get('id'))
            funcion.delete()
            messages.info(request, "Función eliminada de la cartelera.")

    return redirect(f"{reverse('dashboard_admin')}?seccion=catalogo")

@login_required
def admin_personal_accion(request):
    if not es_admin(request.user):
        return redirect('cartelera')

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'crear_taquillero':
            nombre = request.POST.get('nombre', '').strip()
            codigo = request.POST.get('codigo', '').strip()

            if not nombre or not codigo:
                messages.error(request, "Debes ingresar el nombre y un código de acceso para el taquillero.")
            elif User.objects.filter(username__iexact=nombre).exists():
                messages.error(request, f"El usuario '{nombre}' ya existe. Elige otro nombre.")
            else:
                usuario = User.objects.create_user(username=nombre, password=codigo)
                usuario.is_staff = True
                usuario.save()
                PerfilUsuario.objects.create(usuario=usuario, rol='TAQUILLERO', socio_activo=False)
                messages.success(request, f"Taquillero '{nombre}' registrado con código '{codigo}'. Ya puede iniciar sesión.")

        elif accion == 'cambiar_rol':
            usuario = get_object_or_404(User, id=request.POST.get('user_id'))
            nuevo_rol = request.POST.get('nuevo_rol')

            if usuario == request.user and nuevo_rol != 'ADMIN':
                messages.error(request, "No puedes quitarte el rol de Administrador a ti mismo.")
            elif nuevo_rol in ['MIEMBRO', 'SOCIO', 'TAQUILLERO', 'ADMIN']:
                perfil, _ = PerfilUsuario.objects.get_or_create(usuario=usuario)
                perfil.rol = nuevo_rol
                perfil.socio_activo = (nuevo_rol == 'SOCIO')
                perfil.save()

                usuario.is_staff = (nuevo_rol in ['TAQUILLERO', 'ADMIN'] or usuario.is_superuser)
                usuario.save()
                messages.success(request, f"Rol de '{usuario.username}' actualizado a {perfil.get_rol_display()}.")

        elif accion == 'eliminar_usuario':
            usuario = get_object_or_404(User, id=request.POST.get('user_id'))
            if usuario == request.user or usuario.is_superuser:
                messages.error(request, "No se puede eliminar al Administrador principal.")
            else:
                nombre = usuario.username
                usuario.delete()
                messages.info(request, f"Cuenta '{nombre}' eliminada.")

    return redirect(f"{reverse('dashboard_admin')}?seccion=personal")