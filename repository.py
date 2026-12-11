import os
import psycopg
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL is None:
    raise RuntimeError("DATABASE_URL is not set. " \
    "Copy .env.example to .env and fill it in.")

def init_db():
    connection = psycopg.connect(DATABASE_URL)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            title TEXT,
            done BOOLEAN
        )
    """)
    cursor = connection.execute("SELECT COUNT(*) FROM tasks")
    row = cursor.fetchone()
    count = row[0]
    if count == 0:
        connection.execute("""
            INSERT INTO tasks (title, done) VALUES
            ('Sample Task', TRUE),
            ('Sample Task 2', FALSE),
            ('Sample Task 3', TRUE);
            """)
    connection.commit()
    connection.close()

def get_task(task_id):
    connection = psycopg.connect(DATABASE_URL)
    cursor = connection.execute("SELECT * FROM tasks WHERE id = %s", (task_id,))
    row = cursor.fetchone()
    connection.close()
    if row is None:
        return None
    return {
            "id": row[0],
            "title": row[1],
            "done": row[2]
        }

def get_all_tasks():
    connection = psycopg.connect(DATABASE_URL)
    cursor = connection.execute("SELECT * FROM tasks")
    rows = cursor.fetchall()
    result = []
    for row in rows:
        result.append({
            "id": row[0],
            "title": row[1],
            "done": row[2]
            })
    connection.close()
    return result

def create_task(title):
    connection = psycopg.connect(DATABASE_URL)
    cursor = connection.execute("INSERT INTO tasks (title, done) values (%s, %s) RETURNING *", (title, False))
    row = cursor.fetchone()
    connection.commit()
    connection.close()
    return {
            "id": row[0],
            "title": row[1],
            "done": row[2]
        }

def update_task(task_id, title, done):
    connection = psycopg.connect(DATABASE_URL)
    connection.execute("UPDATE tasks SET title = %s, done = %s WHERE id = %s", (title, done, task_id))
    connection.commit()
    connection.close()
    return {
        "id": task_id,
        "title": title,
        "done": done
    }

def delete_task(task_id):
    connection = psycopg.connect(DATABASE_URL)
    cursor = connection.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
    connection.commit()
    connection.close()
    if cursor.rowcount == 0:
        return False
    return True