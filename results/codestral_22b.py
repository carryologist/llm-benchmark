import sqlite3
from datetime import datetime

def create_connection():
    conn = sqlite3.connect('todo.db')
    return conn

def create_table(conn):
    cursor = conn.cursor()
    cursor.execute("""CREATE TABLE IF NOT EXISTS todos (
                        id INTEGER PRIMARY KEY,
                        title TEXT NOT NULL,
                        created_at TIMESTAMP,
                        completed BOOLEAN DEFAULT FALSE)""")

def add_todo(conn, todo):
    cursor = conn.cursor()
    cursor.execute("INSERT INTO todos (title, created_at) VALUES (?, ?)", (todo, datetime.now()))
    conn.commit()

def list_todos(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM todos")
    rows = cursor.fetchall()
    for row in rows:
        status = '✓' if row[3] else '✗'
        print(f"{row[0]} [{status}] {row[1]} (Created at: {row[2]})")

def complete_todo(conn, todo_id):
    cursor = conn.cursor()
    cursor.execute("UPDATE todos SET completed = TRUE WHERE id = ?", (todo_id,))
    conn.commit()

def delete_todo(conn, todo_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    conn.commit()

if __name__ == '__main__':
    connection = create_connection()
    create_table(connection)

    while True:
        action = input("Enter a command (add, list, complete, delete): ")

        if action == "add":
            todo = input("Enter the title of your todo: ")
            add_todo(connection, todo)
        elif action == "list":
            list_todos(connection)
        elif action == "complete":
            todo_id = input("Enter the ID of the todo to mark as completed: ")
            try:
                complete_todo(connection, int(todo_id))
            except ValueError:
                print("Invalid input. Please enter a number.")
        elif action == "delete":
            todo_id = input("Enter the ID of the todo to delete: ")
            try:
                delete_todo(connection, int(todo_id))
            except ValueError:
                print("Invalid input. Please enter a number.")
        else:
            print("Invalid command. Try again.")
