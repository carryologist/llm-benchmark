import sqlite3
import argparse
import sys

DB_FILE = 'todos.db'

def init_db():
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed INTEGER DEFAULT 0
            )
        ''')
        conn.commit()
        conn.close()
    except sqlite3.Error as e:
        print(f"Database error: {e}", file=sys.stderr)
        sys.exit(1)

def add_todo(title):
    if not title.strip():
        print("Error: Title cannot be empty.")
        return
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('INSERT INTO todos (title) VALUES (?)', (title,))
        conn.commit()
        new_id = cursor.lastrowid
        conn.close()
        print(f"Todo added with ID: {new_id}")
    except sqlite3.Error as e:
        print(f"Database error: {e}", file=sys.stderr)

def list_todos():
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('SELECT id, title, created_at, completed FROM todos ORDER BY id')
        rows = cursor.fetchall()
        conn.close()
        
        if not rows:
            print("No todos found.")
            return

        print(f"\n{'ID':<5} {'Status':<8} {'Title':<40} {'Created At'}")
        print('-' * 70)
        for row in rows:
            id_, title, created_at, completed = row
            status = "[X]" if completed else "[ ]"
            print(f"{
