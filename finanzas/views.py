from datetime import date, timedelta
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


def _next_sub_id(usuario: dict) -> int:
    subs = usuario.get('Suscripcion', [])
    return (max(s['idSuscripcion'] for s in subs) + 1) if subs else 1


def _next_pago_id(db) -> int:
    doc = db.pagos.find_one(sort=[('_id', -1)])
    return (doc['_id'] + 1) if doc else 1


def _actualizar_vencidas(db, usuario_id=None):
    hoy = str(date.today())
    filtro = {'_id': usuario_id} if usuario_id else {}
    usuarios = list(db.usuarios.find(filtro, {'_id': 1, 'Suscripcion': 1}))
    for u in usuarios:
        nuevas = []
        cambio = False
        for s in u.get('Suscripcion', []):
            if s.get('estadoSuscripcion') == 'Activa' and (s.get('fechaFinSuscripcion') or '9999') < hoy:
                s['estadoSuscripcion'] = 'Vencida'
                cambio = True
            nuevas.append(s)
        if cambio:
            db.usuarios.update_one({'_id': u['_id']}, {'$set': {'Suscripcion': nuevas}})


_DURACION_PLAN = {'Gratis': 30, 'Premium': 30}


@login_required
def suscripciones(request):
    usuario_id = request.session['usuario_id']
    is_admin   = request.session.get('is_admin', False)
    try:
        with DB() as db:
            _actualizar_vencidas(db)
            if is_admin:
                todos    = list(db.usuarios.find({}, {'_id': 1, 'nombreUsuario': 1, 'Suscripcion': 1}))
                lista    = []
                usuarios = [{'idUsuario': u['_id'], 'nombreUsuario': u['nombreUsuario']} for u in todos]
                for u in todos:
                    for s in u.get('Suscripcion', []):
                        s['idUsuario']     = u['_id']
                        s['nombreUsuario'] = u['nombreUsuario']
                        lista.append(s)
                activa = None
            else:
                usuario = db.usuarios.find_one({'_id': usuario_id}, {'Suscripcion': 1})
                lista   = usuario.get('Suscripcion', []) if usuario else []
                activa  = next((s for s in lista if s.get('estadoSuscripcion') == 'Activa'), None)
                usuarios = []
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        lista    = []
        activa   = None
        usuarios = []

    return render(request, 'finanzas/suscripciones.html', {
        'suscripciones': lista,
        'activa':        activa,
        'is_admin':      is_admin,
        'usuarios':      usuarios,
    })


@login_required
def suscripcion_nueva(request):
    if request.method == 'POST':
        is_admin  = request.session.get('is_admin', False)
        tipo_plan = request.POST.get('tipo_plan', 'Gratis').strip()
        hoy       = date.today()
        fecha_ini = str(hoy)
        fecha_fin = str(hoy + timedelta(days=_DURACION_PLAN.get(tipo_plan, 30)))

        if is_admin:
            uid = request.POST.get('usuario_id', '').strip()
            if not uid:
                messages.error(request, 'Selecciona un usuario.')
                return redirect('finanzas:suscripciones')
            usuario_id = int(uid)
        else:
            usuario_id = request.session['usuario_id']

        try:
            with DB() as db:
                usuario  = db.usuarios.find_one({'_id': usuario_id}, {'Suscripcion': 1})
                nueva_id = _next_sub_id(usuario) if usuario else 1
                db.usuarios.update_one(
                    {'_id': usuario_id},
                    {'$push': {'Suscripcion': {
                        'idSuscripcion':         nueva_id,
                        'tipoPlanSuscripcion':   tipo_plan,
                        'fechaInicioSuscripcion':fecha_ini,
                        'fechaFinSuscripcion':   fecha_fin,
                        'estadoSuscripcion':     'Activa',
                    }}}
                )
            messages.success(request, f'Suscripcion {tipo_plan} activada hasta {fecha_fin}.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('finanzas:suscripciones')


@login_required
def suscripcion_cancelar(request, sub_id):
    if request.method == 'POST':
        usuario_id = request.session['usuario_id']
        try:
            with DB() as db:
                db.usuarios.update_one(
                    {'_id': usuario_id, 'Suscripcion.idSuscripcion': sub_id},
                    {'$set': {'Suscripcion.$.estadoSuscripcion': 'Cancelada'}}
                )
                messages.success(request, 'Suscripción cancelada.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
    return redirect('finanzas:suscripciones')


@login_required
def suscripcion_eliminar(request, sub_id):
    if request.method == 'POST':
        usuario_id = request.session['usuario_id']
        try:
            with DB() as db:
                db.usuarios.update_one(
                    {'_id': usuario_id},
                    {'$pull': {'Suscripcion': {'idSuscripcion': sub_id}}}
                )
                db.pagos.delete_many({'idSuscripcion': sub_id})
            messages.success(request, 'Suscripción eliminada.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
    return redirect('finanzas:suscripciones')


# ── PAGOS ─────────────────────────────────────────────────────────────────

@login_required
def pagos(request):
    usuario_id = request.session['usuario_id']
    try:
        with DB() as db:
            usuario      = db.usuarios.find_one({'_id': usuario_id}, {'Suscripcion': 1})
            subs_lista   = usuario.get('Suscripcion', []) if usuario else []
            sub_ids      = [s['idSuscripcion'] for s in subs_lista]
            sub_map      = {s['idSuscripcion']: s.get('tipoPlanSuscripcion', '—') for s in subs_lista}
            pagos_raw    = list(db.pagos.find({'idSuscripcion': {'$in': sub_ids}}))
            pagos_lista  = []
            for p in pagos_raw:
                p['_tipoPlan']      = sub_map.get(p.get('idSuscripcion'), '—')
                p['_idSuscripcion'] = p.get('idSuscripcion')
                p['idPago']         = p['_id']
                pagos_lista.append(p)
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        subs_lista  = []
        pagos_lista = []

    return render(request, 'finanzas/pagos.html', {
        'pagos':         pagos_lista,
        'suscripciones': subs_lista,
    })


@login_required
def pago_nuevo(request):
    if request.method == 'POST':
        usuario_id     = request.session['usuario_id']
        id_suscripcion = request.POST.get('id_suscripcion', '').strip()
        fecha          = request.POST.get('fecha', '').strip() or str(date.today())
        monto          = request.POST.get('monto', '').strip()

        if not all([id_suscripcion, monto]):
            messages.error(request, 'Suscripción y monto son obligatorios.')
            return redirect('finanzas:pagos')

        try:
            with DB() as db:
                nuevo_id = _next_pago_id(db)
                db.pagos.insert_one({
                    '_id':          nuevo_id,
                    'idUsuario':    usuario_id,
                    'idSuscripcion':int(id_suscripcion),
                    'fechaPago':    fecha,
                    'montoPago':    float(monto),
                })
            messages.success(request, f'Pago de ${monto} registrado correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('finanzas:pagos')


@login_required
def pago_eliminar(request, pago_id):
    if request.method == 'POST':
        try:
            with DB() as db:
                db.pagos.delete_one({'_id': pago_id})
            messages.success(request, 'Pago eliminado correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))
    return redirect('finanzas:pagos')


# ── REGALÍAS ──────────────────────────────────────────────────────────────

@login_required
def regalias(request):
    try:
        with DB() as db:
            regalias_lista = list(db.vw_regalias_detalle.find({}, {'_id': 0}))
            for r in regalias_lista:
                # mapear campos al nombre que espera el template
                r['monto']               = r.get('montoGenerado')
                r['fechaCalculoRegalia'] = r.get('fechaCalculo')
    except PyMongoError as e:
        messages.error(request, mongo_error_msg(e))
        regalias_lista = []

    return render(request, 'finanzas/regalias.html', {
        'regalias': regalias_lista,
        'hoy':      str(date.today()),
    })


@login_required
def regalias_calcular(request):
    if request.method == 'POST':
        valor_rep  = request.POST.get('valor_rep', '').strip()
        fecha_calc = request.POST.get('fecha_calc', '').strip() or str(date.today())

        if not valor_rep:
            messages.error(request, 'El valor por reproducción es obligatorio.')
            return redirect('finanzas:regalias')

        valor = float(valor_rep)
        try:
            with DB() as db:
                pipeline = [
                    {'$group': {'_id': '$idCancion', 'total': {'$sum': 1}}},
                ]
                conteos = {r['_id']: r['total'] for r in db.reproducciones.aggregate(pipeline)}

                for id_cancion, total in conteos.items():
                    monto = round(total * valor, 2)
                    db.regalias.update_one(
                        {'idCancion': id_cancion},
                        {'$set': {
                            'idCancion':                      id_cancion,
                            'fechaCalculoRegalia':            fecha_calc,
                            'cantidadReproduccionesRegalia':  total,
                            'montoGeneradoRegalia':           monto,
                        }},
                        upsert=True,
                    )
            messages.success(request, 'Regalias calculadas y actualizadas correctamente.')
        except PyMongoError as e:
            messages.error(request, mongo_error_msg(e))

    return redirect('finanzas:regalias')
