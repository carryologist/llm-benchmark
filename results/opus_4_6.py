import sqlite3
import sys
from datetime import datetime
from typing import List, Tuple

class TodoApp:
    def __init__(self, db_path: str = "todos.db"):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.create_table()
    
    def create_table(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL,
                completed BOOLEAN NOT NULL DEFAULT 0
            )
        """)
        self.conn.commit()
    
    def add(self, title: str) -> None:
        if not title.strip():
            print("Error: Todo title cannot be empty")
            return
        
        try:
            self.conn.execute(
                "INSERT INTO todos (title, created_at) VALUES (?, ?)",
                (title, datetime.now())
            )
            self.conn.commit()
            print(f"✓ Added todo: '{title}'")
        except Exception as e:
            print(f"Error: Failed to add todo - {e}")
    
    def list(self) -> None:
        try:
            cursor = self.conn.execute(
                "SELECT * FROM todos ORDER BY created_at DESC"
            )
            todos = cursor.fetchall()
            
            if not todos:
                print("No todos found. Add one with 'add <title>'")
                return
            
            print("\n" + "="*60)
            print("TODO LIST")
            print("="*60)
            
            for todo in todos:
                status = "✓" if todo["completed"] else "○"
                created = datetime.fromisoformat(todo["created_at"]).strftime("%Y-%m-%d %H:%M")
                print(f"{status} [{todo['id']}] {todo['title']}")
                print(f"   Created: {created}")
                print("-"*60)
        except Exception as e:
            print(f"Error: Failed to list todos - {e}")
    
    def complete(self, todo_id: str) -> None:
        try:
            todo_id = int(todo_id)
        except ValueError:
            print("Error: Invalid todo ID. Must be a number.")
            return
        
        try:
            cursor = self.conn.execute(
                "UPDATE todos SET completed = 1 WHERE id = ?",
                (todo_id,)
            )
            
            if cursor.rowcount == 0:
                print(f"Error: Todo with ID {todo_id} not found")
            else:
                self.conn.commit()
                print(f"✓ Completed todo {todo_id}")
        except Exception as e:
            print(f"Error: Failed to complete todo - {e}")
    
    def delete(self, todo_id: str) -> None:
        try:
            todo_id = int(todo_id)
        except ValueError:
            print("Error: Invalid todo ID. Must be a number.")
            return
        
        try:
            cursor = self.conn.execute(
                "DELETE FROM todos WHERE id = ?",
                (todo_id,)
            )
            
            if cursor.rowcount == 0:
                print(f"Error: Todo with ID {todo_id} not found")
            else:
                self.conn.commit()
                print(f"✓ Deleted todo {todo_id}")
        except Exception as e:
            print(f"Error: Failed to delete todo - {e}")
    
    def close(self):
        self.conn.close()

def print_usage():
    print("""
Usage:
    python todo.py add <title>      - Add a new todo
    python todo.py list             - List all todos
    python todo.py complete <id>    - Mark a todo as completed
    python todo.py delete <id>      - Delete a todo
    """)

if __name__ == "__main__":
    app = TodoApp()
    
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)
    
    command = sys.argv[1].lower()
    
    try:
        if command == "add":
            if len(sys.argv) < 3:
                print("Error: Please provide a todo title")
                print("Usage: python todo.py add <title>")
            else:
                title = " ".join(sys.argv[2:])
                app.add(title)
        
        elif command == "list":
            app.list()
        
        elif command == "complete":
            if len(sys.argv) < 3:
                print("Error: Please provide a todo ID")
                print("Usage: python todo.py complete <id>")
            else:
                app.complete(sys.argv[2])
        
        elif command == "delete":
            if len(sys.argv) < 3:
                print("Error: Please provide a todo ID")
                print("Usage: python todo.py delete <id>")
            else:
                app.delete(sys.argv[2])
        
        else:
            print(f"Error: Unknown command '{command}'")
            print_usage()
            sys.exit(1)
    
    finally:
        app.close()
