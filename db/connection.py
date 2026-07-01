import json
from pathlib import Path
from pymongo import MongoClient
from pymongo.errors import PyMongoError

_cfg = json.loads((Path(__file__).parent.parent / 'config.json').read_text())['database']

_client = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(_cfg['uri'])
    return _client


def get_db():
    return get_client()[_cfg['name']]


class DB:
    """
    Context manager para acceder a las colecciones de MongoDB.

    Ejemplo:
        with DB() as db:
            artistas = list(db.artistas.find())
            db.canciones.insert_one({...})
    """

    def __enter__(self):
        self._db = get_db()
        return self._db

    def __exit__(self, exc_type, *_):
        return False


def mongo_error_msg(error: PyMongoError) -> str:
    msg = str(error)
    if 'duplicate key' in msg.lower():
        return 'Ya existe un registro con ese valor único (ej. correo duplicado).'
    return 'Error de base de datos. Intenta de nuevo.'
