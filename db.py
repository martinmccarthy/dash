#!/usr/bin/env python3
"""
HDT Dashboard — Database layer
MongoDB via pymongo.  bcrypt for password hashing.

Install:  pip install pymongo bcrypt
Run:      python dashboard.py  (db is initialised on import)
"""

import json
import os
from datetime import datetime, timezone

import bcrypt
from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError, ServerSelectionTimeoutError

# ── Config file (lives next to this script) ──────────────────────────────────

_DIR         = os.path.dirname(os.path.abspath(__file__))
_CONFIG_PATH = os.path.join(_DIR, 'config.json')
_DEFAULT_URI = 'mongodb://localhost:27017'
_DB_NAME     = 'hdt_dashboard'


def load_config() -> dict:
    if os.path.exists(_CONFIG_PATH):
        try:
            with open(_CONFIG_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def save_config(patch: dict) -> None:
    cfg = load_config()
    cfg.update(patch)
    with open(_CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2)


def _load_env() -> dict:
    """Parse KEY=VALUE pairs from a .env file next to this script."""
    env_path = os.path.join(_DIR, '.env')
    result: dict = {}
    if os.path.exists(env_path):
        try:
            with open(env_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        k, _, v = line.partition('=')
                        result[k.strip()] = v.strip()
        except OSError:
            pass
    return result


def get_uri() -> str:
    env = _load_env()
    if 'MONGOCONNECTION' in env:
        return env['MONGOCONNECTION']
    return load_config().get('mongo_uri', _DEFAULT_URI)


# ── User store ────────────────────────────────────────────────────────────────

class UserStore:
    def __init__(self, col):
        self._col = col

    def has_users(self) -> bool:
        return self._col.count_documents({}, limit=1) > 0

    def create(self, username: str, password: str) -> tuple[bool, str]:
        """Returns (success, error_message)."""
        username = username.strip()
        if not username:
            return False, 'Username cannot be empty.'
        if len(password) < 6:
            return False, 'Password must be at least 6 characters.'
        pw_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        try:
            self._col.insert_one({
                'username':      username.lower(),
                'display_name':  username,
                'password_hash': pw_hash,
                'created_at':    datetime.now(timezone.utc),
                'last_login':    None,
            })
            return True, ''
        except DuplicateKeyError:
            return False, 'Username already taken.'

    def authenticate(self, username: str, password: str) -> tuple[bool, str, dict | None]:
        """Returns (success, error_message, user_doc)."""
        user = self._col.find_one({'username': username.strip().lower()})
        if user is None:
            return False, 'Invalid username or password.', None
        if not bcrypt.checkpw(password.encode('utf-8'), user['password_hash']):
            return False, 'Invalid username or password.', None
        self._col.update_one(
            {'_id': user['_id']},
            {'$set': {'last_login': datetime.now(timezone.utc)}},
        )
        return True, '', user


# ── Generic per-user document store ──────────────────────────────────────────

class _DocStore:
    """Upsert / list / delete for user-owned document collections."""

    def __init__(self, col, name_field: str):
        self._col  = col
        self._name = name_field   # unique key within a user's documents

    def all(self, user_id: str) -> list[dict]:
        docs = list(self._col.find({'user_id': user_id}))
        for d in docs:
            d.pop('_id', None)
            d.pop('user_id', None)
            d.pop('updated_at', None)
        return docs

    def save(self, user_id: str, data: dict) -> None:
        doc = {**data, 'user_id': user_id, 'updated_at': datetime.now(timezone.utc)}
        self._col.replace_one(
            {'user_id': user_id, self._name: data[self._name]},
            doc,
            upsert=True,
        )

    def delete(self, user_id: str, key_value: str) -> None:
        self._col.delete_one({'user_id': user_id, self._name: key_value})

    def set_active(self, user_id: str, key_value: str) -> None:
        """Mark one document active; deactivate all others for this user."""
        self._col.update_many({'user_id': user_id}, {'$set': {'active': False}})
        self._col.update_one(
            {'user_id': user_id, self._name: key_value},
            {'$set': {'active': True}},
        )


# ── Database ──────────────────────────────────────────────────────────────────

class Database:
    """Manages the MongoDB connection and exposes per-collection store accessors."""

    def __init__(self):
        self._client   = None
        self._db       = None
        self.connected = False
        self.uri       = get_uri()

    # ── Connection ───────────────────────────────────────────────────────────

    def try_connect(self, uri: str | None = None) -> tuple[bool, str]:
        """Attempt to connect (blocks up to 4 s).  Returns (ok, error_msg)."""
        target = uri or self.uri
        try:
            client = MongoClient(target, serverSelectionTimeoutMS=4000)
            client.admin.command('ping')
        except ServerSelectionTimeoutError:
            return False, (
                f'Could not reach MongoDB at:\n{target}\n\n'
                'Ensure mongod is running, or supply a MongoDB Atlas URI.'
            )
        except Exception as exc:
            return False, str(exc)

        # Success — swap in the new connection
        if self._client:
            self._client.close()
        self._client   = client
        self._db       = client[_DB_NAME]
        self.connected = True
        self.uri       = target
        self._ensure_indexes()
        if uri:                   # persist only when an explicit URI was provided
            save_config({'mongo_uri': uri})
        return True, ''

    def _ensure_indexes(self):
        self._db.users.create_index('username', unique=True)
        for col, field in [
            ('prompts',       'name'),
            ('personalities', 'name'),
            ('articles',      'title'),
            ('agents',        'name'),
        ]:
            getattr(self._db, col).create_index(
                [('user_id', ASCENDING), (field, ASCENDING)]
            )

    def close(self):
        if self._client:
            self._client.close()

    # ── Store accessors ──────────────────────────────────────────────────────

    @property
    def users(self) -> UserStore:
        return UserStore(self._db.users)

    @property
    def prompts(self) -> _DocStore:
        return _DocStore(self._db.prompts, 'name')

    @property
    def personalities(self) -> _DocStore:
        return _DocStore(self._db.personalities, 'name')

    @property
    def articles(self) -> _DocStore:
        return _DocStore(self._db.articles, 'title')

    @property
    def agents(self) -> _DocStore:
        return _DocStore(self._db.agents, 'name')


# Module-level singleton — `from db import db` everywhere
db = Database()
