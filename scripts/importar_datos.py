"""
Importa los JSONs de MigracionNoSQL a MongoDB y hashea las contraseñas.

Uso:
    cd SonoraIncMongo
    python scripts/importar_datos.py
"""

import hashlib
import json
import sys
from pathlib import Path

# Permite importar db.connection desde la raiz del proyecto
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.connection import get_db

JSON_DIR = Path(__file__).resolve().parent.parent.parent / \
           'SonoraInc-master' / 'MigracionNoSQL' / 'Migracion' / 'JSONs'


def _hash(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest().upper()


def cargar(db, nombre_json: str, coleccion: str, transformar=None):
    ruta = JSON_DIR / nombre_json
    if not ruta.exists():
        print(f"  [OMITIDO] {ruta} no encontrado")
        return
    datos = json.loads(ruta.read_text(encoding='utf-8'))
    if transformar:
        datos = [transformar(d) for d in datos]
    col = db[coleccion]
    col.drop()
    col.insert_many(datos)
    print(f"  {coleccion}: {len(datos)} documentos")


def main():
    db = get_db()
    print("Importando datos a MongoDB...")

    def hashear_usuario(u):
        pw = u.get('passwordUsuario', '')
        # si ya tiene 64 chars en hex no se hashea de nuevo
        if len(pw) != 64 or not all(c in '0123456789abcdefABCDEF' for c in pw):
            u['passwordUsuario'] = _hash(pw)
        return u

    cargar(db, 'usuarios.json',        'usuarios',        hashear_usuario)
    cargar(db, 'artistas.json',        'artistas')
    cargar(db, 'albums.json',          'albums')
    cargar(db, 'canciones.json',       'canciones')
    cargar(db, 'playlists.json',       'playlists')
    cargar(db, 'pagos.json',           'pagos')
    cargar(db, 'regalias.json',        'regalias')
    cargar(db, 'reproducciones.json',  'reproducciones')

    print("\nImportacion completada.")
    print("Credenciales de prueba:")
    print("  Admin  -> admin@sonorainc.com   / Admin123Sonora")
    print("  Usuario-> carlos.mendoza2@hotmail.com / Sonora2")


if __name__ == '__main__':
    main()
