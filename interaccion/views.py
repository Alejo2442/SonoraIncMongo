from datetime import date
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


def _next_id(db, collection: str) -> int:
    doc = db[collection].find_one(sort=[('_id', -1)])
    return (doc['_id'] + 1) if doc else 1


# ── PLAYLISTS ──────────────────────────────────────────────────────────────

@login_required
def playlists_lista(request):
    usuario_id = request.session['usuario_id']
    try:
        with DB() as db:
            playlists = list(db.playlists.find({'idUsuario': usuario_id}))
            for p in playlists:
                p['idPlaylist'] = p['_id']
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        playlists = []

    return render(request, 'interaccion/playlists.html', {'playlists': playlists})


@login_required
def playlist_nueva(request):
    if request.method == 'POST':
        usuario_id  = request.session['usuario_id']
        nombre      = request.POST.get('nombre', '').strip()
        privacidad  = request.POST.get('privacidad', 'Publica').strip()
        descripcion = request.POST.get('descripcion', '').strip() or None
        fecha       = request.POST.get('fecha', '').strip() or str(date.today())

        if not nombre:
            messages.error(request, 'El nombre es obligatorio.')
            return redirect('interaccion:playlists')

        try:
            with DB() as db:
                nuevo_id = _next_id(db, 'playlists')
                db.playlists.insert_one({
                    '_id':                  nuevo_id,
                    'nombrePlaylist':        nombre,
                    'fechaCreacionPlaylist': fecha,
                    'privacidadPlaylist':    privacidad,
                    'descripcionPlaylist':   descripcion,
                    'idUsuario':             usuario_id,
                    'idCancion':             [],
                })
            messages.success(request, f'Playlist "{nombre}" creada correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('interaccion:playlists')


@login_required
def playlist_editar(request, id):
    if request.method == 'POST':
        nombre      = request.POST.get('nombre', '').strip()
        privacidad  = request.POST.get('privacidad', 'Publica').strip()
        descripcion = request.POST.get('descripcion', '').strip() or None

        if not nombre:
            messages.error(request, 'El nombre es obligatorio.')
            return redirect('interaccion:playlists')

        try:
            with DB() as db:
                db.playlists.update_one(
                    {'_id': id},
                    {'$set': {
                        'nombrePlaylist':      nombre,
                        'privacidadPlaylist':  privacidad,
                        'descripcionPlaylist': descripcion,
                    }}
                )
            messages.success(request, 'Playlist actualizada correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('interaccion:playlists')


@login_required
def playlist_eliminar(request, id):
    if request.method == 'POST':
        try:
            with DB() as db:
                db.playlists.delete_one({'_id': id})
            messages.success(request, 'Playlist eliminada correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
    return redirect('interaccion:playlists')


# ── CANCIONES EN PLAYLIST ──────────────────────────────────────────────────

def _enrich(canciones, albums_map, artistas_map):
    for c in canciones:
        c['idCancion']    = c['_id']
        c['nombreGenero'] = c.get('Genero', {}).get('nombreGenero', '—')
        c['tituloAlbum']  = albums_map.get(c.get('idAlbum'), '—')
        ids_a = c.get('idArtista', [])
        c['nombreArtista'] = artistas_map.get(ids_a[0], '—') if ids_a else '—'


@login_required
def playlist_canciones(request, id):
    try:
        with DB() as db:
            playlist        = db.playlists.find_one({'_id': id})
            ids_en_playlist = playlist.get('idCancion', []) if playlist else []
            canciones       = list(db.canciones.find({'_id': {'$in': ids_en_playlist}}))
            todas_canciones = list(db.canciones.find())
            playlists       = list(db.playlists.find({'idUsuario': request.session['usuario_id']}))

            albumes      = list(db.albums.find())
            artistas_raw = list(db.artistas.find({}, {'_id': 1, 'nombreArtista': 1}))
            albums_map   = {a['_id']: a['tituloAlbum'] for a in albumes}
            artistas_map = {a['_id']: a['nombreArtista'] for a in artistas_raw}

            _enrich(canciones, albums_map, artistas_map)
            _enrich(todas_canciones, albums_map, artistas_map)
            if playlist:
                playlist['idPlaylist'] = playlist['_id']
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        canciones       = []
        todas_canciones = []
        playlists       = []
        playlist        = None

    return render(request, 'interaccion/playlist_canciones.html', {
        'canciones':       canciones,
        'todas_canciones': todas_canciones,
        'playlist_id':     id,
        'playlist':        playlist,
    })


@login_required
def playlist_agregar_cancion(request, id):
    if request.method == 'POST':
        id_cancion = request.POST.get('id_cancion', '').strip()
        next_url   = request.POST.get('next', '').strip()

        if not id_cancion:
            messages.error(request, 'Selecciona una cancion.')
        else:
            try:
                with DB() as db:
                    db.playlists.update_one(
                        {'_id': id},
                        {'$addToSet': {'idCancion': int(id_cancion)}}
                    )
                messages.success(request, 'Canción agregada a la playlist.')
            except PyMongoError as e:
                messages.error(request, mongo_error_msg(e))

        if next_url:
            return redirect(next_url)

    return redirect('interaccion:playlist_canciones', id=id)


@login_required
def playlist_eliminar_cancion(request, id_playlist, id_cancion):
    if request.method == 'POST':
        try:
            with DB() as db:
                db.playlists.update_one(
                    {'_id': id_playlist},
                    {'$pull': {'idCancion': id_cancion}}
                )
            messages.success(request, 'Canción eliminada de la playlist.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
    return redirect('interaccion:playlist_canciones', id=id_playlist)


# ── LIKES ──────────────────────────────────────────────────────────────────

@login_required
def likes_lista(request):
    usuario_id = request.session['usuario_id']
    try:
        with DB() as db:
            usuario   = db.usuarios.find_one({'_id': usuario_id}, {'idCancion': 1})
            liked_ids = usuario.get('idCancion', []) if usuario else []
            likes     = list(db.canciones.find({'_id': {'$in': liked_ids}}))
            canciones = list(db.canciones.find())

            albumes      = list(db.albums.find())
            artistas_raw = list(db.artistas.find({}, {'_id': 1, 'nombreArtista': 1}))
            albums_map   = {a['_id']: a['tituloAlbum'] for a in albumes}
            artistas_map = {a['_id']: a['nombreArtista'] for a in artistas_raw}

            _enrich(likes, albums_map, artistas_map)
            _enrich(canciones, albums_map, artistas_map)
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        likes     = []
        canciones = []

    return render(request, 'interaccion/likes.html', {
        'likes':     likes,
        'canciones': canciones,
    })


@login_required
def like_toggle(request, id_cancion):
    if request.method == 'POST':
        usuario_id = request.session['usuario_id']
        accion     = request.POST.get('accion', 'dar')

        try:
            with DB() as db:
                usuario   = db.usuarios.find_one({'_id': usuario_id}, {'idCancion': 1})
                liked_ids = set(usuario.get('idCancion', []) if usuario else [])

                if accion == 'quitar' or id_cancion in liked_ids:
                    db.usuarios.update_one({'_id': usuario_id}, {'$pull':      {'idCancion': id_cancion}})
                    messages.success(request, 'Me gusta quitado.')
                else:
                    db.usuarios.update_one({'_id': usuario_id}, {'$addToSet':  {'idCancion': id_cancion}})
                    messages.success(request, 'Me gusta registrado.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

        next_url = request.POST.get('next', '').strip()
        if next_url:
            return redirect(next_url)

    return redirect('interaccion:likes')


# ── ARTISTAS SEGUIDOS ──────────────────────────────────────────────────────

@login_required
def artistas_seguidos(request):
    usuario_id = request.session['usuario_id']
    busqueda   = request.GET.get('q', '').strip()
    try:
        with DB() as db:
            artistas = list(db.artistas.find())
            usuario  = db.usuarios.find_one({'_id': usuario_id}, {'idArtista': 1})
            seguidos_ids = set(usuario.get('idArtista', []) if usuario else [])

            for a in artistas:
                a['idArtista'] = a['_id']

            if busqueda:
                ql = busqueda.lower()
                artistas = [a for a in artistas if ql in a.get('nombreArtista', '').lower()]

            artistas.sort(key=lambda a: (0 if a['_id'] in seguidos_ids else 1, a.get('nombreArtista', '')))
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        artistas     = []
        seguidos_ids = set()

    return render(request, 'interaccion/artistas_seguidos.html', {
        'artistas':     artistas,
        'busqueda':     busqueda,
        'seguidos_ids': seguidos_ids,
    })


@login_required
def artista_seguir(request, id):
    if request.method == 'POST':
        usuario_id = request.session['usuario_id']

        try:
            with DB() as db:
                usuario      = db.usuarios.find_one({'_id': usuario_id}, {'idArtista': 1})
                seguidos_ids = set(usuario.get('idArtista', []) if usuario else [])

                if id in seguidos_ids:
                    db.usuarios.update_one({'_id': usuario_id}, {'$pull':     {'idArtista': id}})
                    messages.success(request, 'Dejaste de seguir a este artista.')
                else:
                    db.usuarios.update_one({'_id': usuario_id}, {'$addToSet': {'idArtista': id}})
                    messages.success(request, 'Ahora sigues a este artista.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

        next_url = request.POST.get('next', '').strip()
        if next_url:
            return redirect(next_url)

    return redirect('interaccion:artistas_seguidos')


# ── REPRODUCCIONES ────────────────────────────────────────────────────────

@login_required
def reproduccion_registrar(request):
    if request.method == 'POST':
        usuario_id = request.session['usuario_id']
        id_cancion = request.POST.get('id_cancion', '').strip()
        duracion   = request.POST.get('duracion', '').strip()
        fecha      = request.POST.get('fecha', '').strip() or str(date.today())

        if not all([id_cancion, duracion]):
            messages.error(request, 'Canción y duración son obligatorios.')
            return redirect('interaccion:likes')

        try:
            with DB() as db:
                nuevo_id = _next_id(db, 'reproducciones')
                db.reproducciones.insert_one({
                    '_id':                  nuevo_id,
                    'fechaReproduccion':    fecha,
                    'duracionReproduccion': float(duracion),
                    'idUsuario':            usuario_id,
                    'idCancion':            int(id_cancion),
                })
            messages.success(request, 'Reproducción registrada correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('interaccion:likes')
