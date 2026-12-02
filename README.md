# Sistema de Cineclub y Reserva de Funciones

Aplicación web desarrollada en **Python (Django)** y **MySQL** para la gestión integral de un cineclub: administración de cartelera, control de aforo en tiempo real, beneficios de membresía para socios, validación de boletos en taquilla y corte de caja.

---

## Módulos y Funcionalidades Principales

* **Gestión de Usuarios y Roles:** Control de acceso diferenciado para **Administrador**, **Taquillero**, **Socio Activo** (tarifa $0.00) y **Miembro General** (tarifa $50.00).
* **Catálogo de Películas, Salas y Funciones:** Operaciones CRUD completas e integración de **Cropper.js** para el recorte interactivo de pósters (2:3) y portadas (16:9).
* **Cartelera y Control de Aforo:** Consulta de funciones activas en tiempo real, prevención de sobreventa, aplicación automática de tarifa $0.00 a Socios y generación de folios únicos (`RES-XXXX`).
* **Taquilla Presencial:** Búsqueda por código `RES-XXXX`, registro de cobro en efectivo (`PENDIENTE` → `PAGADO`) y validación de acceso con bloqueo de reuso (`UTILIZADO`).
* **Corte de Caja y Reporte de Ventas:** Indicadores financieros en tiempo real, porcentaje de ocupación por función y registro centralizado de boletos (`BOLETO`) y suscripciones (`MEMBRESIA`) en la tabla independiente `booking_reporteventa`.

---

## Tecnologías Utilizadas

* **Backend:** Python 3.13 y Django (arquitectura MVT)
* **Frontend:** HTML5, CSS3, Bootstrap 5, JavaScript y Cropper.js
* **Base de Datos:** MySQL con PyMySQL (administrada mediante DBeaver)
* **Control de Versiones:** Git y GitHub

---

## Instalación y Ejecución Local

### Requisitos previos
* Python 3.10 o superior
* Servidor MySQL instalado y en ejecución

### Pasos

1. **Clonar el repositorio:**
   ```bash
   git clone [https://github.com/ya3lop3z/cineclub-sistema.git](https://github.com/ya3lop3z/cineclub-sistema.git)
   cd cineclub-sistema
   ```

2. **Crear y activar el entorno virtual:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Instalar dependencias:**
   ```bash
   pip install django pymysql pillow
   ```

4. **Configurar e iniciar MySQL:**
   Asegúrate de tener el servicio de MySQL activo (en macOS: `brew services start mysql`) y verifica las credenciales de conexión en `cineclub_project/settings.py`.

5. **Aplicar migraciones:**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. **Crear superusuario (opcional para acceder al panel):**
   ```bash
   python manage.py createsuperuser
   ```

7. **Ejecutar el servidor de desarrollo:**
   ```bash
   python manage.py runserver
   ```

Una vez iniciado el servidor, abre tu navegador en `http://127.0.0.1:8000/`.
