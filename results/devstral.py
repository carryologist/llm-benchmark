import sqlite3
from datetime import datetime
import argparse
import sys

DATABASE = 'todos.db'

def init_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed BOOLEAN NOT NULL CHECK (completed IN (0, 1))
              )''')
    conn.commit()
    conn.close()

def add_todo(title):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("INSERT INTO todos (title, completed) VALUES (?, ?)", (title, False))
    conn.commit()
    conn.close()

def list_todos():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("SELECT id, title, created_at, completed FROM todos ORDER BY completed, created_at")
    rows = c.fetchall()
    conn.close()

    for row in rows:
        status = "[x]" if row[3] else "[ ]"
        print(f"{row[0]:<3} {status} {row[1]} (created at: {row[2]})")

def complete_todo(id):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("UPDATE todos SET completed = 1 WHERE id = ?", (id,))
    rows_affected = c.rowcount
    conn.commit()
    conn.close()

    if rows_affected == 0:
        raise ValueError(f"Todo with ID {id} not found.")

def delete_todo(id):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("DELETE FROM todos WHERE id = ?", (id,))
    rows_affected = c.rowcount
    conn.commit()
    conn.close()

    if rows_affected == 0:
        raise ValueError(f"Todo with ID {id} not found.")

def main():
    parser = argparse.ArgumentParser(description='CLI todo application')
    subparsers = parser.add_subparsers(dest='command')

    # Add command
    add_parser = subparsers.add_parser('add', help='Add a new todo')
    add_parser.add_argument('title', type=str, help='Todo title')

    # List command
    list_parser = subparsers.add_parser('list', help='List all todos')

    # Complete command
    complete_parser = subparsers.add_parser('complete', help='Mark a todo as completed')
    complete_parser.add_argument('id', type=int, help='TODO ID to mark as completed')

    # Delete command
    delete_parser = subparsers.add_parser('delete', help='Delete a todo')
    delete_parser.add_argument('id', type=int, help='TODO ID to delete')

    args = parser.parse_args()

    init_db()

    try:
        if args.command == 'add':
            add_todo(args.title)
        elif args.command == 'list':
            list_todos()
        elif args.command == 'complete':
            complete_todo(args.id)
        elif args.command == 'delete':
            delete_todo(args.id)
        else:
            parser.print_help()
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
