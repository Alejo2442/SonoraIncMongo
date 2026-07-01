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


@login_required
def dashboard(request):
    ctx = {
        'canciones_rep':   [],
        'actividad':       [],
        'canciones_likes': [],
        'artistas_top':    [],
        'ingresos':        [],
        'regalias':        [],
        'por_genero':      [],
    }

    try:
        with DB() as db:
            ctx['canciones_rep']   = list(db.vw_top_canciones_reproducciones.find({}, {'_id': 0}).sort('totalReproducciones', -1).limit(10))
            ctx['actividad']       = list(db.vw_actividad_usuarios.find({},           {'_id': 0}).sort('totalReproducciones', -1).limit(10))
            ctx['canciones_likes'] = list(db.vw_top_canciones_likes.find({},          {'_id': 0}).sort('totalLikes',          -1).limit(10))
            ctx['artistas_top']    = list(db.vw_artistas_mas_seguidos.find({},        {'_id': 0}).sort('totalSeguidores',     -1).limit(10))
            ctx['ingresos']        = list(db.vw_pagos_por_usuario.find({},            {'_id': 0}).sort('totalPagado',         -1).limit(10))
            ctx['regalias']        = list(db.vw_regalias_detalle.find({},             {'_id': 0}).sort('montoGenerado',       -1).limit(10))
            ctx['por_genero']      = list(db.vw_distribucion_genero.find({},          {'_id': 0}).sort('totalCanciones',      -1).limit(10))
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))

    return render(request, 'reportes/dashboard.html', ctx)
