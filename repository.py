import sqlite3

def init_db():
    connection = sqlite3.connect("tasks.db")
    connection.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY,
            title TEXT,
            done INTEGER
        )
    """)
    cursor = connection.execute("SELECT COUNT(*) FROM tasks")
    row = cursor.fetchone()
    count = row[0]
    if count == 0:
        connection.execute("""
            INSERT INTO tasks (title, done) VALUES
            ('Sample Task', 1),
            ('Sample Task 2', 0),
            ('Sample Task 3', 1);
            """)
    connection.commit()
    connection.close()

def get_task(task_id):
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    connection.close()
    if row is None:
        return None
    return {
            "id": row[0],
            "title": row[1],
            "done": bool(row[2])
        }

def get_all_tasks():
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("SELECT * FROM tasks")
    rows = cursor.fetchall()
    result = []
    for row in rows:
        result.append({
            "id": row[0],
            "title": row[1],
            "done": bool(row[2])
            })
    connection.close()
    return result

def create_task(title):
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("INSERT INTO tasks (title, done) values (?, ?)",
                                (title, 0))
    new_id = cursor.lastrowid
    connection.commit()
    connection.close()
    return {
            "id": new_id,
            "title": title,
            "done": False
        }

def update_task(task_id, title, done):
    connection = sqlite3.connect("tasks.db")
    connection.execute("UPDATE tasks SET title = ?, done = ? WHERE id = ?", (title, done, task_id))
    connection.commit()
    connection.close()
    return {
        "id": task_id,
        "title": title,
        "done": bool(done)
    }

def delete_task(task_id):
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    connection.commit()
    connection.close()
    if cursor.rowcount == 0:
        return False
    return True