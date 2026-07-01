from django.shortcuts import render, redirect
from django.contrib import messages
from pymongo.errors import PyMongoError
from db.connection import DB, mongo_error_msg


def login_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.session.get('usuario_id'):
            return redirect('usuarios:login')
        return view_func(request, *args, **kwargs)
    return wrapper


def admin_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.session.get('usuario_id'):
            return redirect('usuarios:login')
        if not request.session.get('is_admin'):
            messages.error(request, 'No tienes permisos para realizar esta accion.')
            return redirect('usuarios:perfil')
        return view_func(request, *args, **kwargs)
    return wrapper


def _next_id(db, collection: str) -> int:
    doc = db[collection].find_one(sort=[('_id', -1)])
    return (doc['_id'] + 1) if doc else 1


# ── CANCIONES ──────────────────────────────────────────────────────────────

@login_required
def canciones_lista(request):
    busqueda = request.GET.get('q', '').strip()
    try:
        with DB() as db:
            canciones = list(db.canciones.find())
            generos   = sorted(db.canciones.distinct('Genero.nombreGenero'))
            albumes   = list(db.albums.find())
            artistas  = list(db.artistas.find())

            albums_map   = {a['_id']: a['tituloAlbum'] for a in albumes}
            artistas_map = {ar['_id']: ar['nombreArtista'] for ar in artistas}

            for al in albumes:
                al['idAlbum'] = al['_id']
            for ar in artistas:
                ar['idArtista'] = ar['_id']
            for c in canciones:
                c['idCancion']    = c['_id']
                c['idAlbum']      = c.get('idAlbum')
                c['nombreGenero'] = c.get('Genero', {}).get('nombreGenero', '—')
                c['tituloAlbum']  = albums_map.get(c.get('idAlbum'), '—')
                ids_artista       = c.get('idArtista', [])
                c['nombreArtista']  = artistas_map.get(ids_artista[0], '—') if ids_artista else '—'
                c['primerArtista'] = ids_artista[0] if ids_artista else ''

        if busqueda:
            ql = busqueda.lower()
            canciones = [c for c in canciones if ql in c.get('tituloCancion', '').lower()]

        generos = [{'nombreGenero': g} for g in generos]
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        canciones = []
        generos   = []
        albumes   = []
        artistas  = []

    return render(request, 'catalogo/canciones.html', {
        'canciones': canciones,
        'generos':   generos,
        'albumes':   albumes,
        'artistas':  artistas,
        'busqueda':  busqueda,
    })


@admin_required
def cancion_nueva(request):
    if request.method == 'POST':
        titulo     = request.POST.get('titulo', '').strip()
        duracion   = request.POST.get('duracion', '').strip()
        genero     = request.POST.get('id_genero', '').strip()
        id_album   = request.POST.get('id_album', '').strip()
        id_artista = request.POST.get('id_artista', '').strip()

        if not all([titulo, duracion, genero]):
            messages.error(request, 'Título, duración y género son obligatorios.')
            return redirect('catalogo:canciones')

        artistas_ids = [int(id_artista)] if id_artista else []

        try:
            with DB() as db:
                nuevo_id = _next_id(db, 'canciones')
                db.canciones.insert_one({
                    '_id':            nuevo_id,
                    'tituloCancion':  titulo,
                    'duracionCancion':float(duracion),
                    'idiomaCancion':  'Espanol',
                    'Genero':         {'nombreGenero': genero},
                    'idAlbum':        int(id_album) if id_album else None,
                    'idArtista':      artistas_ids,
                })
            messages.success(request, f'Canción "{titulo}" creada correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('catalogo:canciones')


@admin_required
def cancion_editar(request, id):
    if request.method == 'POST':
        titulo     = request.POST.get('titulo', '').strip()
        duracion   = request.POST.get('duracion', '').strip()
        genero     = request.POST.get('id_genero', '').strip()
        id_album   = request.POST.get('id_album', '').strip()
        id_artista = request.POST.get('id_artista', '').strip()

        if not all([titulo, duracion, genero]):
            messages.error(request, 'Título, duración y género son obligatorios.')
            return redirect('catalogo:canciones')

        artistas_ids = [int(id_artista)] if id_artista else []

        try:
            with DB() as db:
                db.canciones.update_one(
                    {'_id': id},
                    {'$set': {
                        'tituloCancion':  titulo,
                        'duracionCancion':float(duracion),
                        'Genero':         {'nombreGenero': genero},
                        'idAlbum':        int(id_album) if id_album else None,
                        'idArtista':      artistas_ids,
                    }}
                )
            messages.success(request, 'Canción actualizada correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('catalogo:canciones')


@admin_required
def cancion_eliminar(request, id):
    if request.method == 'POST':
        try:
            with DB() as db:
                db.canciones.delete_one({'_id': id})
                db.playlists.update_many({}, {'$pull': {'idCancion': id}})
                db.usuarios.update_many({}, {'$pull': {'idCancion': id}})
                db.reproducciones.delete_many({'idCancion': id})
                db.regalias.delete_many({'idCancion': id})
            messages.success(request, 'Canción eliminada correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
    return redirect('catalogo:canciones')


# ── ARTISTAS ───────────────────────────────────────────────────────────────

@login_required
def artistas_lista(request):
    busqueda = request.GET.get('q', '').strip()
    try:
        with DB() as db:
            artistas    = list(db.artistas.find())
            productoras_raw = db.artistas.distinct('Productora.nombreProductora')
            productoras = [{'_id': i+1, 'nombreProductora': n} for i, n in enumerate(productoras_raw)]

        if busqueda:
            ql = busqueda.lower()
            artistas = [a for a in artistas if ql in a.get('nombreArtista', '').lower()]

        for a in artistas:
            a['idArtista']      = a['_id']
            a['nombreProductora'] = a.get('Productora', {}).get('nombreProductora', '—')
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        artistas    = []
        productoras = []

    return render(request, 'catalogo/artistas.html', {
        'artistas':    artistas,
        'productoras': productoras,
        'busqueda':    busqueda,
    })


@admin_required
def artista_nuevo(request):
    if request.method == 'POST':
        nombre      = request.POST.get('nombre', '').strip()
        pais        = request.POST.get('pais', '').strip()
        descripcion = request.POST.get('descripcion', '').strip() or None
        productora  = request.POST.get('id_productora', '').strip()

        if not all([nombre, pais, productora]):
            messages.error(request, 'Nombre, país y productora son obligatorios.')
            return redirect('catalogo:artistas')

        try:
            with DB() as db:
                nuevo_id = _next_id(db, 'artistas')
                db.artistas.insert_one({
                    '_id':               nuevo_id,
                    'nombreArtista':     nombre,
                    'paisOrigenArtista': pais,
                    'descripcionArtista':descripcion,
                    'Productora': {
                        'nombreProductora': productora,
                        'correoProductora': '',
                        'paisProductora':   '',
                    },
                })
            messages.success(request, f'Artista "{nombre}" creado correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('catalogo:artistas')


@admin_required
def artista_editar(request, id):
    if request.method == 'POST':
        nombre      = request.POST.get('nombre', '').strip()
        pais        = request.POST.get('pais', '').strip()
        descripcion = request.POST.get('descripcion', '').strip() or None
        productora  = request.POST.get('id_productora', '').strip()

        try:
            with DB() as db:
                db.artistas.update_one(
                    {'_id': id},
                    {'$set': {
                        'nombreArtista':      nombre,
                        'paisOrigenArtista':  pais,
                        'descripcionArtista': descripcion,
                        'Productora.nombreProductora': productora,
                    }}
                )
            messages.success(request, 'Artista actualizado correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('catalogo:artistas')


@admin_required
def artista_eliminar(request, id):
    if request.method == 'POST':
        try:
            with DB() as db:
                db.artistas.delete_one({'_id': id})
                db.canciones.update_many({}, {'$pull': {'idArtista': id}})
                db.usuarios.update_many({}, {'$pull': {'idArtista': id}})
            messages.success(request, 'Artista eliminado correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
    return redirect('catalogo:artistas')


# ── ÁLBUMES ────────────────────────────────────────────────────────────────

@login_required
def albumes_lista(request):
    try:
        with DB() as db:
            albumes  = list(db.albums.find())
            artistas = list(db.artistas.find())

            artistas_map = {ar['_id']: ar['nombreArtista'] for ar in artistas}
            for a in albumes:
                a['idAlbum']      = a['_id']
                a['nombreArtista'] = artistas_map.get(a.get('idArtista'), '—')
            for ar in artistas:
                ar['idArtista'] = ar['_id']
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        albumes  = []
        artistas = []

    return render(request, 'catalogo/albumes.html', {
        'albumes':  albumes,
        'artistas': artistas,
    })


@admin_required
def album_nuevo(request):
    if request.method == 'POST':
        titulo     = request.POST.get('titulo', '').strip()
        fecha      = request.POST.get('fecha', '').strip()
        id_artista = request.POST.get('id_artista', '').strip()

        if not all([titulo, fecha]):
            messages.error(request, 'Título y fecha son obligatorios.')
            return redirect('catalogo:albumes')

        try:
            with DB() as db:
                nuevo_id = _next_id(db, 'albums')
                db.albums.insert_one({
                    '_id':                  nuevo_id,
                    'tituloAlbum':          titulo,
                    'fechaLanzamientoAlbum':fecha,
                    'idArtista':            int(id_artista) if id_artista else None,
                })
            messages.success(request, f'Álbum "{titulo}" creado correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('catalogo:albumes')


@admin_required
def album_editar(request, id):
    if request.method == 'POST':
        titulo     = request.POST.get('titulo', '').strip()
        fecha      = request.POST.get('fecha', '').strip()
        id_artista = request.POST.get('id_artista', '').strip()

        if not all([titulo, fecha]):
            messages.error(request, 'Título y fecha son obligatorios.')
            return redirect('catalogo:albumes')

        try:
            nuevo_artista = int(id_artista) if id_artista else None
            with DB() as db:
                db.albums.update_one(
                    {'_id': id},
                    {'$set': {
                        'tituloAlbum':          titulo,
                        'fechaLanzamientoAlbum':fecha,
                        'idArtista':            nuevo_artista,
                    }}
                )
                artistas_ids = [nuevo_artista] if nuevo_artista else []
                db.canciones.update_many(
                    {'idAlbum': id},
                    {'$set': {'idArtista': artistas_ids}}
                )
            messages.success(request, 'Álbum actualizado. Canciones del álbum reasignadas al nuevo artista.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('catalogo:albumes')


@admin_required
def album_eliminar(request, id):
    if request.method == 'POST':
        try:
            with DB() as db:
                db.albums.delete_one({'_id': id})
                db.canciones.delete_many({'idAlbum': id})
            messages.success(request, 'Álbum eliminado correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
    return redirect('catalogo:albumes')


# ── GÉNEROS ────────────────────────────────────────────────────────────────

@login_required
def generos_lista(request):
    try:
        with DB() as db:
            nombres = db.canciones.distinct('Genero.nombreGenero')
            generos = [{'_id': i+1, 'nombreGenero': n} for i, n in enumerate(sorted(nombres))]
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        generos = []

    return render(request, 'catalogo/generos.html', {'generos': generos})


# ── PANEL ADMIN ────────────────────────────────────────────────────────────

@admin_required
def panel(request):
    try:
        with DB() as db:
            panel_items = [
                {'label': 'Canciones',   'total': db.canciones.count_documents({}),  'url': '/catalogo/canciones/'},
                {'label': 'Artistas',    'total': db.artistas.count_documents({}),   'url': '/catalogo/artistas/'},
                {'label': 'Albumes',     'total': db.albums.count_documents({}),     'url': '/catalogo/albumes/'},
                {'label': 'Productoras', 'total': len(db.artistas.distinct('Productora.nombreProductora')), 'url': '/catalogo/productoras/'},
                {'label': 'Playlists',   'total': db.playlists.count_documents({}),  'url': '/catalogo/playlists/'},
            ]
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        panel_items = []

    return render(request, 'catalogo/panel.html', {'panel_items': panel_items})


# ── PRODUCTORAS ────────────────────────────────────────────────────────────

@admin_required
def productoras_lista(request):
    try:
        with DB() as db:
            pipeline = [
                {'$group': {
                    '_id':              '$Productora.nombreProductora',
                    'correoProductora': {'$first': '$Productora.correoProductora'},
                    'paisProductora':   {'$first': '$Productora.paisProductora'},
                    'totalArtistas':    {'$sum': 1},
                }},
                {'$sort': {'_id': 1}},
            ]
            raw = list(db.artistas.aggregate(pipeline))
            productoras = [
                {
                    'idProductora':     i + 1,
                    'nombreProductora': p['_id'],
                    'correoProductora': p.get('correoProductora', ''),
                    'paisProductora':   p.get('paisProductora', ''),
                    'totalArtistas':    p.get('totalArtistas', 0),
                }
                for i, p in enumerate(raw)
            ]
            artistas = list(db.artistas.find({}, {'_id': 1, 'nombreArtista': 1, 'Productora': 1}))
            for ar in artistas:
                ar['idArtista']            = ar['_id']
                ar['nombreProductoraActual'] = ar.get('Productora', {}).get('nombreProductora', '')
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        productoras = []
        artistas    = []

    return render(request, 'catalogo/productoras.html', {
        'productoras': productoras,
        'artistas':    artistas,
    })


@admin_required
def productora_nueva(request):
    if request.method == 'POST':
        nombre       = request.POST.get('nombre', '').strip()
        pais         = request.POST.get('pais', '').strip()
        correo       = request.POST.get('correo', '').strip()
        artistas_ids = request.POST.getlist('artistas_ids')

        if not all([nombre, pais, correo]):
            messages.error(request, 'Todos los campos son obligatorios.')
            return redirect('catalogo:productoras')

        if not artistas_ids:
            messages.error(request, 'Debes asignar al menos un artista a la productora.')
            return redirect('catalogo:productoras')

        try:
            with DB() as db:
                ids_int = [int(a) for a in artistas_ids]
                db.artistas.update_many(
                    {'_id': {'$in': ids_int}},
                    {'$set': {'Productora': {
                        'nombreProductora': nombre,
                        'correoProductora': correo,
                        'paisProductora':   pais,
                    }}}
                )
            messages.success(request, f'Productora "{nombre}" creada y asignada a {len(artistas_ids)} artista(s).')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('catalogo:productoras')


@admin_required
def productora_editar(request, id):
    if request.method == 'POST':
        nombre_original = request.POST.get('nombre_original', '').strip()
        nombre          = request.POST.get('nombre', '').strip()
        pais            = request.POST.get('pais', '').strip()
        correo          = request.POST.get('correo', '').strip()

        if not all([nombre, pais, correo]):
            messages.error(request, 'Todos los campos son obligatorios.')
            return redirect('catalogo:productoras')

        try:
            with DB() as db:
                db.artistas.update_many(
                    {'Productora.nombreProductora': nombre_original},
                    {'$set': {
                        'Productora.nombreProductora': nombre,
                        'Productora.correoProductora': correo,
                        'Productora.paisProductora':   pais,
                    }}
                )
            messages.success(request, f'Productora "{nombre}" actualizada en todos sus artistas.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('catalogo:productoras')


@admin_required
def productora_eliminar(request, id):
    if request.method == 'POST':
        nombre = request.POST.get('nombre_productora', '').strip()
        if nombre:
            try:
                with DB() as db:
                    db.artistas.update_many(
                        {'Productora.nombreProductora': nombre},
                        {'$set': {'Productora': {}}}
                    )
                messages.success(request, f'Productora "{nombre}" eliminada. Artistas sin productora asignada.')
            except PyMongoError as e:
                messages.error(request, mongo_error_msg(e))
    return redirect('catalogo:productoras')


# ── PLAYLISTS ADMIN ────────────────────────────────────────────────────────

@admin_required
def playlists_admin(request):
    try:
        with DB() as db:
            playlists = list(db.playlists.find())
            for p in playlists:
                p['idPlaylist'] = p['_id']
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        playlists = []

    return render(request, 'catalogo/playlists_admin.html', {'playlists': playlists})
