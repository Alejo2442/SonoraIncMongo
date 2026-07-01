# SonoraInc — Versión MongoDB

Plataforma web de streaming musical. Esta versión reemplaza **SQL Server + Stored Procedures** por **MongoDB + pymongo**, manteniendo el mismo frontend (templates Django) y la misma funcionalidad.

---

## Tecnologías

| Capa | Original | Esta versión |
|------|----------|--------------|
| Framework | Django 6.x | Django 5.x |
| Base de datos | SQL Server 2012+ | MongoDB 6+ |
| Driver | pyodbc | pymongo |
| Frontend | HTML + CSS (Django templates) | Igual (sin cambios) |

---

## Estructura del proyecto

```
SonoraIncMongo/
├── manage.py
├── requirements.txt
├── config.json              ← Configuración de MongoDB
├── config.example.json
│
├── db/
│   └── connection.py        ← Context manager para pymongo
│
├── SonoraIncWeb/
│   ├── settings.py
│   └── urls.py
│
├── scripts/
│   └── importar_datos.py    ← Carga los JSONs a MongoDB
│
├── templates/               ← Mismos templates HTML del proyecto original
│
├── usuarios/                ← Login, registro, perfil
├── catalogo/                ← CRUD catálogo (admin)
├── explorar/                ← Home, búsqueda, detalle artista/álbum
├── interaccion/             ← Playlists, likes, artistas seguidos
├── finanzas/                ← Suscripciones, pagos, regalías
└── reportes/                ← Dashboard con agregaciones MongoDB
```

---

## Modelo de datos MongoDB

Las colecciones replican la estructura de los JSONs de migración:

| Colección | Campos principales |
|-----------|--------------------|
| `usuarios` | `_id`, `nombreUsuario`, `correoUsuario`, `passwordUsuario` (SHA-256), `rolUsuario`, `Suscripcion[]` (embebido), `idArtista[]` (seguidos), `idCancion[]` (likes) |
| `artistas` | `_id`, `nombreArtista`, `paisOrigenArtista`, `Productora` (embebido) |
| `albums` | `_id`, `tituloAlbum`, `fechaLanzamientoAlbum`, `idArtista` |
| `canciones` | `_id`, `tituloCancion`, `duracionCancion`, `Genero` (embebido), `idAlbum`, `idArtista[]` |
| `playlists` | `_id`, `nombrePlaylist`, `privacidadPlaylist`, `idUsuario`, `idCancion[]` |
| `pagos` | `_id`, `idUsuario`, `idSuscripcion`, `fechaPago`, `montoPago` |
| `regalias` | `_id`, `idCancion`, `fechaCalculoRegalia`, `cantidadReproduccionesRegalia`, `montoGeneradoRegalia` |
| `reproducciones` | `_id`, `idUsuario`, `idCancion`, `fechaReproduccion`, `duracionReproduccion` |

---

## Instalación y configuración

### 1. Requisitos previos

- Python 3.11+
- MongoDB 6+ corriendo en `localhost:27017`
- (Opcional) MongoDB Compass para visualizar datos

### 2. Entorno virtual e instalación

```bash
cd SonoraIncMongo
python -m venv entorno
entorno\Scripts\activate        # Windows
# source entorno/bin/activate   # Linux/Mac

pip install -r requirements.txt
```

### 3. Configurar conexión

Edita `config.json` si tu MongoDB no está en localhost:

```json
{
    "database": {
        "uri": "mongodb://localhost:27017/",
        "name": "SonoraInc"
    }
}
```

### 4. Importar datos de prueba

```bash
python scripts/importar_datos.py
```

Esto carga los JSONs de `MigracionNoSQL/Migracion/JSONs/` a MongoDB y **hashea automáticamente** las contraseñas con SHA-256.

### 5. Ejecutar el servidor

```bash
python manage.py runserver
```

Abre `http://localhost:8000` en el navegador.

---

## Credenciales de prueba

| Rol | Correo | Contraseña |
|-----|--------|-----------|
| Admin | admin@sonorainc.com | Admin123Sonora |
| Usuario | carlos.mendoza2@hotmail.com | Sonora2 |
| Usuario | maria.fernandez3@outlook.com | Sonora3 |

---

## Diferencias respecto a la versión SQL Server

### Lo que cambió

| Aspecto | SQL Server | MongoDB |
|---------|-----------|---------|
| Conexión | `pyodbc` + connection string ODBC | `pymongo` + URI |
| Consultas | Stored Procedures (`EXEC Procesos.sp_*`) | Métodos pymongo (`find`, `insert_one`, etc.) |
| Agregaciones | Vistas SQL (`Reportes.v*`) | Pipeline de agregación MongoDB |
| Géneros | Tabla separada | Campo embebido en `canciones.Genero` |
| Productoras | Tabla separada | Campo embebido en `artistas.Productora` |
| Suscripciones | Tabla separada | Array embebido en `usuarios.Suscripcion` |
| Likes | Tabla `UsuarioCancion` | Array `idCancion` en usuario |
| Seguidos | Tabla `UsuarioArtista` | Array `idArtista` en usuario |
| Canciones playlist | Tabla `CancionPlaylist` | Array `idCancion` en playlist |

### Lo que NO cambió

- Todos los templates HTML (frontend idéntico)
- Sistema de sesiones (Django cache sessions)
- Autenticación manual (sin `django.contrib.auth`)
- Hash de contraseñas (SHA-256 hexdigest mayúscula)
- Rutas URL
- Decoradores `@login_required` y `@admin_required`
- Estructura de apps Django

---

## Funcionalidades

### Usuario regular
- Registro e inicio de sesión
- Explorar artistas y álbumes
- Búsqueda global
- Playlists: crear, editar, agregar/quitar canciones
- Dar/quitar "me gusta" a canciones
- Seguir/dejar de seguir artistas
- Ver y gestionar suscripciones y pagos

### Administrador
- Todo lo anterior
- Panel de administración con conteos
- CRUD completo: canciones, artistas, álbumes, productoras
- Ver todas las suscripciones del sistema
- Calcular regalías globales
- Dashboard de reportes con TOP 10 en 7 categorías

---

## Notas técnicas

- **Sin migraciones Django**: no se usa el ORM. SQLite dummy solo para que Django arranque.
- **IDs enteros**: se mantiene `_id` como entero (igual que en SQL) para compatibilidad con los templates.
- **Productoras**: al ser datos embebidos, su "edición" se hace modificando el artista asociado.
- **Contraseñas**: el script `importar_datos.py` hashea las contraseñas de texto plano de los JSONs.
