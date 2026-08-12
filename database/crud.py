# database/crud.py
import os
import json
import psycopg2
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        sslmode="require",
    )


# --- users ---

def create_user(username: str, password_hash: str, fitness_level: str, minutes_per_day: int) -> int:
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO users (username, password_hash, fitness_level, minutes_per_day)
            VALUES (%s, %s, %s, %s)
            RETURNING id
            """,
            (username, password_hash, fitness_level, minutes_per_day),
        )
        user_id = cur.fetchone()[0]
    conn.commit()
    conn.close()
    return user_id


def fetch_user(username: str):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE username = %s", (username,))
        row = cur.fetchone()
    conn.close()
    return row


def fetch_user_by_id(user_id: int):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        row = cur.fetchone()
    conn.close()
    return row


def save_plan(user_id: int, plan_json: dict):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE users
            SET current_plan = %s, plan_updated_at = now()
            WHERE id = %s
            """,
            (json.dumps(plan_json), user_id),
        )
    conn.commit()
    conn.close()


# --- goals ---

def add_goal(user_id: int, goal: str):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO user_goals (user_id, goal) VALUES (%s, %s)",
            (user_id, goal),
        )
    conn.commit()
    conn.close()


def get_goals(user_id: int):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT goal FROM user_goals WHERE user_id = %s", (user_id,))
        rows = cur.fetchall()
    conn.close()
    return [r[0] for r in rows]


# --- injuries ---

def add_injury(user_id: int, injury: str, notes: str = None):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO user_injuries (user_id, injury, notes) VALUES (%s, %s, %s)",
            (user_id, injury, notes),
        )
    conn.commit()
    conn.close()


def get_injuries(user_id: int):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT injury, notes FROM user_injuries WHERE user_id = %s", (user_id,))
        rows = cur.fetchall()
    conn.close()
    return rows


# --- resources ---

def add_resource(user_id: int, resource: str):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO user_resources (user_id, resource) VALUES (%s, %s)",
            (user_id, resource),
        )
    conn.commit()
    conn.close()


def get_resources(user_id: int):
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT resource FROM user_resources WHERE user_id = %s", (user_id,))
        rows = cur.fetchall()
    conn.close()
    return [r[0] for r in rows]