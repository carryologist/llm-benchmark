import sqlite3
from datetime import datetime
from os import system, name

class Todo:
    def __init__(self, id, title, created_at, completed=False):
        self.id = id
        self.title = title
        self.created_at = created_at
        self.completed = completed

    @classmethod
    def from_dict(cls, data):
        return cls(
            id=data['id'],
            title=data['title'],
            created_at=data['created_at'],
            completed=bool(data['completed'])
        )

class TodoDb:
    def __init__(self):
        self.conn = sqlite3.connect('todo.db')
        self.cursor = self.conn.cursor()
        self._setup_database()

    def _setup_database(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                created_at TIMESTAMP,
                completed BOOLEAN DEFAULT FALSE
            )
        ''')
        self.conn.commit()

    def add(self, todo):
        self.cursor.execute('''
            INSERT INTO todos (title, created_at, completed)
            VALUES (?, ?, ?)
        ''', (todo.title, todo.created_at, todo.completed))
        self.conn.commit()
        return Todo(id=self.cursor.lastrowid, **vars(todo)[1:])

    def get_all(self):
        self.cursor.execute('SELECT * FROM todos ORDER BY created_at DESC')
        rows = self.cursor.fetchall()
        todos = [Todo.from_dict({'id': row[0], 'title': row[1], 'created_at': row[2], 'completed': row[3]}) for row in rows]
        return todos

    def complete(self, todo_id):
        self.cursor.execute('''
            UPDATE todos
            SET completed = 1
            WHERE id = ?
        ''', (todo_id,))
        self.conn.commit()

    def delete(self, todo_id):
        self.cursor.execute('DELETE FROM todos WHERE id = ?', (todo_id,))
        self.conn.commit()
        
def print_todos(todos):
    for todo in todos:
        status = '✓' if todo.completed else ' '
        date_str = todo.created_at.strftime('%Y-%m-%d %H:%M')
        title_length = 50
        formatted_title = f" {status}{' ' if not todo.completed else ''}{todo.title.ljust(title_length)}"
        print(f"[{todo.id}] {formatted_title.strip()}")
    
def clear_screen():
    if name == 'nt':
        _ = system('cls')
    else:
        _ = system('clear')

def add_command(db):
    title = input("Enter todo title: ")
    if not title:
        print("Error: Title cannot be empty.")
        return
    todo = db.add(Todo(id=None, title=title, created_at=datetime.now(), completed=False))
    print(f"Todo added with ID {todo.id}")

def list_command(db):
    todos = db.get_all()
    clear_screen()
    if not todos:
        print("No todos found.")
        return
    print("\n       Todos:")
    print("----------------")
    print_todos(todos)
    
def complete_command(db, todo_id):
    num_rows = db.cursor.execute('UPDATE todos SET completed = 1 WHERE id = ?', (todo_id,)).rowcount
    if num_rows > 0:
        print("Todo marked as completed.")
    else:
        print(f"Error: No such todo found with ID {todo_id}")

def delete_command(db, todo_id):
    num_rows = db.cursor.execute('DELETE FROM todos WHERE id = ?', (todo_id,)).rowcount
    if num_rows > 0:
        print("Todo deleted successfully.")
    else:
        print(f"Error: No such todo found with ID {todo_id}")
    
def main():
    db = TodoDb()
    while True:
        clear_screen()
        print("\nTodo App Menu:")
        print("               ---")
        print("add - Add a new todo      ")
        print("list - List all todos     ")
        print("complete [id] - Complete a todo")
        print("delete [id] - Delete a todo")
        print("exit - Exit the application")
        print("\n")
        
        cmd = input("Enter command: ").strip().lower()
        parts = cmd.split()
        
        if not parts:
            continue
        elif parts[0] == 'add':
            add_command(db)
        elif parts[0] == 'list':
            list_command(db)
        elif parts[0] == 'complete':
            if len(parts) != 2:
                print("Error: Invalid command format. Use 'complete [id]'")
                continue
            try:
                todo_id = int(parts[1])
                complete_command(db, todo_id)
            except ValueError:
                print(f"Error: ID must be a number")
        elif parts[0] == 'delete':
            if len(parts) != 2:
                print("Error: Invalid command format. Use 'delete [id]'")
                continue
            try:
                todo_id = int(parts[1])
                delete_command(db, todo_id)
            except ValueError:
                print(f"Error: ID must be a number")
        elif parts[0] == 'exit':
            break
        else:
            print("Invalid command. Type 'help' for valid commands.")

if __name__ == '__main__':
    main()
