import sqlite3
import argparse
import datetime
from typing import List, Tuple

class TodoApp:
    def __init__(self, db_path: str = "todos.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the SQLite database and create the todos table if it doesn't exist."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()
    
    def add_todo(self, title: str):
        """Add a new todo item."""
        if not title.strip():
            print("❌ Error: Todo title cannot be empty")
            return
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        created_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            "INSERT INTO todos (title, created_at, completed) VALUES (?, ?, 0)",
            (title.strip(), created_at)
        )
        conn.commit()
        todo_id = cursor.lastrowid
        conn.close()
        print(f"✅ Added todo #{todo_id}: {title.strip()}")
    
    def list_todos(self):
        """List all todo items."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, created_at, completed FROM todos ORDER BY id")
        todos = cursor.fetchall()
        conn.close()
        
        if not todos:
            print("📝 No todos found. Add some with: python todo.py add \"Your task\"")
            return
        
        print("\n📋 Your Todos:")
        print("-" * 60)
        for todo_id, title, created_at, completed in todos:
            status = "✓" if completed else "○"
            status_text = "DONE" if completed else "TODO"
            print(f"{status} #{todo_id:<3} [{status_text}] {title}")
            print(f"    📅 Created: {created_at}")
        print("-" * 60)
        print(f"Total: {len(todos)} todos")
    
    def complete_todo(self, todo_id: int):
        """Mark a todo as completed."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Check if todo exists
        cursor.execute("SELECT id, title, completed FROM todos WHERE id = ?", (todo_id,))
        todo = cursor.fetchone()
        
        if not todo:
            print(f"❌ Error: Todo #{todo_id} not found")
            conn.close()
            return
        
        if todo[2]:  # already completed
            print(f"ℹ️  Todo #{todo_id} is already completed")
            conn.close()
            return
        
        # Mark as completed
        cursor.execute("UPDATE todos SET completed = 1 WHERE id = ?", (todo_id,))
        conn.commit()
        conn.close()
        print(f"✅ Completed todo #{todo_id}: {todo[1]}")
    
    def delete_todo(self, todo_id: int):
        """Delete a todo item."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Check if todo exists
        cursor.execute("SELECT id, title FROM todos WHERE id = ?", (todo_id,))
        todo = cursor.fetchone()
        
        if not todo:
            print(f"❌ Error: Todo #{todo_id} not found")
            conn.close()
            return
        
        # Delete the todo
        cursor.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        conn.commit()
        conn.close()
        print(f"🗑️  Deleted todo #{todo_id}: {todo[1]}")

def main():
    app = TodoApp()
    
    parser = argparse.ArgumentParser(description="A simple command-line todo application")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Add command
    add_parser = subparsers.add_parser("add", help="Add a new todo")
    add_parser.add_argument("title", help="Todo title")
    
    # List command
    list_parser = subparsers.add_parser("list", help="List all todos")
    
    # Complete command
    complete_parser = subparsers.add_parser("complete", help="Mark a todo as completed")
    complete_parser.add_argument("id", type=int, help="Todo ID to complete")
    
    # Delete command
    delete_parser = subparsers.add_parser("delete", help="Delete a todo")
    delete_parser.add_argument("id", type=int, help="Todo ID to delete")
    
    args = parser.parse_args()
    
    try:
        if args.command == "add":
            app.add_todo(args.title)
        elif args.command == "list":
            app.list_todos()
        elif args.command == "complete":
            app.complete_todo(args.id)
        elif args.command == "delete":
            app.delete_todo(args.id)
        else:
            parser.print_help()
    except Exception as e:
        print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    main()
