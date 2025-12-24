import sqlite3
import os

#класс для удобного управления базой данных
class DBManager:
    def __init__(self, db_path='gallery.db'):
        self.db_path = db_path
        #если базы еще нет, создаем ее из sql файла
        if not os.path.exists(self.db_path):
            self.init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        #позволяет обращаться к полям по именам, а не по индексам
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        #читаем скрипт создания таблиц
        with open('database.sql', 'r', encoding='utf-8') as f:
            sql_script = f.read()
        with self._get_conn() as conn:
            conn.executescript(sql_script)
            conn.commit()

    def execute(self, query, args=()):
        #выполняем команды типа INSERT, UPDATE, DELETE
        with self._get_conn() as conn:
            cursor = conn.execute(query, args)
            conn.commit()
            return cursor

    def query(self, query, args=(), one=False):
        #выполняем SELECT запросы
        with self._get_conn() as conn:
            cursor = conn.execute(query, args)
            rv = cursor.fetchall()
            return (rv[0] if rv else None) if one else rv

db = DBManager()