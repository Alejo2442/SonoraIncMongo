import hashlib
import re
from datetime import date
from django.shortcuts import render, redirect
from django.contrib import messages
from pymongo.errors import PyMongoError
from db.connection import DB, mongo_error_msg

_SOLO_LETRAS = re.compile(r'^[a-zA-ZáéíóúÁÉÍÓÚñÑüÜ\s]+$')
_EMAIL_RE    = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]{2,}$')


def _hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest().upper()


def _next_id(db, collection: str) -> int:
    doc = db[collection].find_one(sort=[('_id', -1)])
    return (doc['_id'] + 1) if doc else 1


def _validar_password(password: str) -> list:
    errores = []
    if len(password) < 8:
        errores.append('La contraseña debe tener mínimo 8 caracteres.')
    if password.isdigit():
        errores.append('La contraseña no puede ser solo números.')
    if not re.search(r'[a-zA-Z]', password):
        errores.append('La contraseña debe contener al menos una letra.')
    if not re.search(r'\d', password):
        errores.append('La contraseña debe contener al menos un número.')
    return errores


def _validar_nombre(valor: str, campo: str) -> list:
    errores = []
    if len(valor) < 2:
        errores.append(f'El {campo} debe tener al menos 2 caracteres.')
    if not _SOLO_LETRAS.match(valor):
        errores.append(f'El {campo} solo puede contener letras y espacios (sin números ni símbolos).')
    return errores


def login_view(request):
    if request.session.get('usuario_id'):
        return redirect('usuarios:perfil')

    if request.method == 'POST':
        correo   = request.POST.get('correo', '').strip()
        password = request.POST.get('password', '')

        if not correo or not password:
            messages.error(request, 'Completa todos los campos.')
            return render(request, 'usuarios/login.html')

        try:
            with DB() as db:
                usuario = db.usuarios.find_one({
                    'correoUsuario':  correo,
                    'passwordUsuario': _hash(password),
                })
            if not usuario:
                messages.error(request, 'Credenciales incorrectas.')
                return render(request, 'usuarios/login.html')

            request.session['usuario_id']     = usuario['_id']
            request.session['usuario_nombre'] = usuario['nombreUsuario']
            request.session['usuario_correo'] = usuario['correoUsuario']
            request.session['is_admin']       = (str(usuario.get('rolUsuario', '')).lower() == 'admin')
            messages.success(request, f"Bienvenido, {usuario['nombreUsuario']}.")
            return redirect('explorar:home')

        except Exception as e:
            print(f"[LOGIN ERROR] {type(e).__name__}: {e}")
            messages.error(request, mongo_error_msg(e) if isinstance(e, PyMongoError) else str(e))

    return render(request, 'usuarios/login.html')


def logout_view(request):
    request.session.flush()
    messages.success(request, 'Sesión cerrada.')
    return redirect('usuarios:login')


def registro_view(request):
    if request.session.get('usuario_id'):
        return redirect('usuarios:perfil')

    if request.method == 'POST':
        nombre       = request.POST.get('nombre', '').strip()
        seg_nombre   = request.POST.get('seg_nombre', '').strip() or None
        apellido     = request.POST.get('apellido', '').strip()
        seg_apellido = request.POST.get('seg_apellido', '').strip() or None
        correo       = request.POST.get('correo', '').strip()
        password     = request.POST.get('password', '')
        password2    = request.POST.get('password2', '')
        fecha        = str(date.today())

        errores = []
        if not all([nombre, apellido, correo, password]):
            errores.append('Todos los campos obligatorios (*) deben completarse.')
        else:
            errores += _validar_nombre(nombre, 'nombre')
            errores += _validar_nombre(apellido, 'apellido')
            if seg_nombre:
                errores += _validar_nombre(seg_nombre, 'segundo nombre')
            if seg_apellido:
                errores += _validar_nombre(seg_apellido, 'segundo apellido')
            if not _EMAIL_RE.match(correo):
                errores.append('El correo electrónico no tiene un formato válido.')
            if password != password2:
                errores.append('Las contraseñas no coinciden.')
            errores += _validar_password(password)

        if errores:
            for e in errores:
                messages.error(request, e)
            return render(request, 'usuarios/registro.html', {'post': request.POST})

        try:
            with DB() as db:
                if db.usuarios.find_one({'correoUsuario': correo}):
                    messages.error(request, 'El correo ya está registrado.')
                    return render(request, 'usuarios/registro.html', {'post': request.POST})

                nuevo_id = _next_id(db, 'usuarios')
                db.usuarios.insert_one({
                    '_id':                    nuevo_id,
                    'nombreUsuario':           nombre,
                    'apellidoUsuario':         apellido,
                    'segunNombreUsuario':      seg_nombre,
                    'segundoApellidoUsuario':  seg_apellido,
                    'correoUsuario':           correo,
                    'fechaRegistroUsuario':    fecha,
                    'rolUsuario':              'usuario',
                    'passwordUsuario':         _hash(password),
                    'Suscripcion':             [],
                    'idArtista':               [],
                    'idCancion':               [],
                })
            messages.success(request, 'Cuenta creada. Ya puedes iniciar sesión.')
            return redirect('usuarios:login')

        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
            return render(request, 'usuarios/registro.html', {'post': request.POST})

    return render(request, 'usuarios/registro.html')


def perfil_view(request):
    if not request.session.get('usuario_id'):
        return redirect('usuarios:login')

    usuario_id  = request.session['usuario_id']
    usuario     = None
    suscripcion = None
    try:
        with DB() as db:
            usuario = db.usuarios.find_one({'_id': usuario_id})
        if usuario:
            subs = usuario.get('Suscripcion', [])
            suscripcion = next((s for s in subs if s.get('estadoSuscripcion') == 'Activa'), None)
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))

    return render(request, 'usuarios/perfil.html', {
        'usuario':     usuario,
        'suscripcion': suscripcion,
    })


def perfil_editar_view(request):
    if not request.session.get('usuario_id'):
        return redirect('usuarios:login')

    if request.method == 'POST':
        usuario_id   = request.session['usuario_id']
        nombre       = request.POST.get('nombre', '').strip()
        apellido     = request.POST.get('apellido', '').strip()
        seg_nombre   = request.POST.get('seg_nombre', '').strip() or None
        seg_apellido = request.POST.get('seg_apellido', '').strip() or None
        correo       = request.POST.get('correo', '').strip()

        editar_errs = []
        if not all([nombre, apellido, correo]):
            editar_errs.append('Nombre, apellido y correo son obligatorios.')
        else:
            editar_errs += _validar_nombre(nombre, 'nombre')
            editar_errs += _validar_nombre(apellido, 'apellido')
            if seg_nombre:
                editar_errs += _validar_nombre(seg_nombre, 'segundo nombre')
            if seg_apellido:
                editar_errs += _validar_nombre(seg_apellido, 'segundo apellido')
            if not _EMAIL_RE.match(correo):
                editar_errs.append('El correo electrónico no tiene un formato válido.')
        if editar_errs:
            for e in editar_errs:
                messages.error(request, e)
            return redirect('usuarios:perfil')

        try:
            with DB() as db:
                db.usuarios.update_one(
                    {'_id': usuario_id},
                    {'$set': {
                        'nombreUsuario':          nombre,
                        'apellidoUsuario':        apellido,
                        'segunNombreUsuario':     seg_nombre,
                        'segundoApellidoUsuario': seg_apellido,
                        'correoUsuario':          correo,
                    }}
                )
            request.session['usuario_nombre'] = nombre
            request.session['usuario_correo'] = correo
            messages.success(request, 'Perfil actualizado correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('usuarios:perfil')


def perfil_cambiar_password_view(request):
    if not request.session.get('usuario_id'):
        return redirect('usuarios:login')

    if request.method == 'POST':
        usuario_id = request.session['usuario_id']
        actual     = request.POST.get('password_actual', '')
        nueva      = request.POST.get('password_nueva', '')
        nueva2     = request.POST.get('password_nueva2', '')

        if not all([actual, nueva, nueva2]):
            messages.error(request, 'Completa todos los campos.')
            return redirect('usuarios:perfil')
        if nueva != nueva2:
            messages.error(request, 'Las contraseñas nuevas no coinciden.')
            return redirect('usuarios:perfil')
        pw_errs = _validar_password(nueva)
        for err in pw_errs:
            messages.error(request, err)
        if pw_errs:
            return redirect('usuarios:perfil')

        try:
            with DB() as db:
                usuario = db.usuarios.find_one({'_id': usuario_id})
                if not usuario or usuario.get('passwordUsuario') != _hash(actual):
                    messages.error(request, 'La contraseña actual es incorrecta.')
                    return redirect('usuarios:perfil')
                db.usuarios.update_one(
                    {'_id': usuario_id},
                    {'$set': {'passwordUsuario': _hash(nueva)}}
                )
            messages.success(request, 'Contraseña cambiada correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('usuarios:perfil')


def perfil_eliminar_view(request):
    if not request.session.get('usuario_id'):
        return redirect('usuarios:login')

    if request.method == 'POST':
        usuario_id = request.session['usuario_id']
        try:
            with DB() as db:
                db.usuarios.delete_one({'_id': usuario_id})
                db.playlists.delete_many({'idUsuario': usuario_id})
                db.pagos.delete_many({'idUsuario': usuario_id})
                db.reproducciones.delete_many({'idUsuario': usuario_id})
            request.session.flush()
            messages.success(request, 'Tu cuenta ha sido eliminada.')
            return redirect('usuarios:login')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('usuarios:perfil')
