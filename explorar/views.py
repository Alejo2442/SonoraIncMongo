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


def _set_playlist_ids(playlists):
    for p in playlists:
        p['idPlaylist'] = p['_id']


def _enrich_canciones(canciones, albums_map):
    for c in canciones:
        c['idCancion']   = c['_id']
        c['nombreGenero'] = c.get('Genero', {}).get('nombreGenero', '—')
        c['tituloAlbum']  = albums_map.get(c.get('idAlbum'), '—')


def _build_albums_map(db, canciones):
    ids = list({c.get('idAlbum') for c in canciones if c.get('idAlbum')})
    return {a['_id']: a['tituloAlbum'] for a in db.albums.find({'_id': {'$in': ids}})}


@login_required
def home(request):
    usuario_id = request.session['usuario_id']
    try:
        with DB() as db:
            artistas  = list(db.artistas.find())
            albumes   = list(db.albums.find())
            playlists = list(db.playlists.find({'idUsuario': usuario_id}))

            for ar in artistas:
                ar['idArtista'] = ar['_id']
            for al in albumes:
                al['idAlbum'] = al['_id']
            _set_playlist_ids(playlists)
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        artistas  = []
        albumes   = []
        playlists = []

    return render(request, 'explorar/home.html', {
        'artistas':  artistas,
        'albumes':   albumes,
        'playlists': playlists,
    })


@login_required
def buscar(request):
    q          = request.GET.get('q', '').strip()
    usuario_id = request.session['usuario_id']
    artistas   = []
    albumes    = []
    canciones  = []
    playlists  = []
    liked_ids  = set()

    try:
        with DB() as db:
            playlists = list(db.playlists.find({'idUsuario': usuario_id}))
            _set_playlist_ids(playlists)
            usuario   = db.usuarios.find_one({'_id': usuario_id}, {'idCancion': 1})
            liked_ids = set(usuario.get('idCancion', []) if usuario else [])

            if q:
                ql = q.lower()
                artistas  = [a for a in db.artistas.find() if ql in a.get('nombreArtista', '').lower()]
                albumes   = [a for a in db.albums.find()   if ql in a.get('tituloAlbum', '').lower()]
                canciones = [c for c in db.canciones.find() if ql in c.get('tituloCancion', '').lower()]

                albums_map = _build_albums_map(db, canciones)
                _enrich_canciones(canciones, albums_map)
                for al in albumes:
                    al['idAlbum'] = al['_id']
                for ar in artistas:
                    ar['idArtista'] = ar['_id']
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))

    return render(request, 'explorar/buscar.html', {
        'q':         q,
        'artistas':  artistas,
        'albumes':   albumes,
        'canciones': canciones,
        'playlists': playlists,
        'liked_ids': liked_ids,
    })


@login_required
def artista_detail(request, artista_id):
    usuario_id = request.session['usuario_id']
    try:
        with DB() as db:
            artista         = db.artistas.find_one({'_id': artista_id})
            canciones       = list(db.canciones.find({'idArtista': artista_id}))
            albumes_artista = list(db.albums.find({'idArtista': artista_id}))
            playlists       = list(db.playlists.find({'idUsuario': usuario_id}))
            usuario         = db.usuarios.find_one({'_id': usuario_id}, {'idCancion': 1, 'idArtista': 1})

            liked_ids    = set(usuario.get('idCancion', []) if usuario else [])
            seguidos_ids = set(usuario.get('idArtista', []) if usuario else [])

            albums_map = _build_albums_map(db, canciones)
            _enrich_canciones(canciones, albums_map)

            for al in albumes_artista:
                al['idAlbum'] = al['_id']
            _set_playlist_ids(playlists)
            if artista:
                artista['idArtista'] = artista['_id']
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        artista         = None
        canciones       = []
        albumes_artista = []
        playlists       = []
        liked_ids       = set()
        seguidos_ids    = set()

    return render(request, 'explorar/artista.html', {
        'artista':         artista,
        'canciones':       canciones,
        'albumes_artista': albumes_artista,
        'playlists':       playlists,
        'liked_ids':       liked_ids,
        'seguidos_ids':    seguidos_ids,
    })


@login_required
def album_detail(request, album_id):
    usuario_id = request.session['usuario_id']
    try:
        with DB() as db:
            album     = db.albums.find_one({'_id': album_id})
            canciones = list(db.canciones.find({'idAlbum': album_id}))
            playlists = list(db.playlists.find({'idUsuario': usuario_id}))
            usuario   = db.usuarios.find_one({'_id': usuario_id}, {'idCancion': 1})

            liked_ids  = set(usuario.get('idCancion', []) if usuario else [])
            albums_map = {album_id: album['tituloAlbum']} if album else {}
            _enrich_canciones(canciones, albums_map)
            _set_playlist_ids(playlists)
            if album:
                album['idAlbum'] = album['_id']
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        album     = None
        canciones = []
        playlists = []
        liked_ids = set()

    return render(request, 'explorar/album.html', {
        'album':      album,
        'canciones':  canciones,
        'playlists':  playlists,
        'liked_ids':  liked_ids,
    })
