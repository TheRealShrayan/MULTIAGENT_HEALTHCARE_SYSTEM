from psycopg import connect
from dotenv import load_dotenv
import os
import uuid
import json

load_dotenv()


class Database:

    def __init__(self):
        self.conn = connect(
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT"),
            dbname=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
        )

        self.conn.autocommit = True
        self.init_db()

    # ==========================================================
    # Table Initialization
    # ==========================================================

    def init_db(self):
        with self.conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id UUID PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    age INT,
                    gender VARCHAR(50),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id UUID PRIMARY KEY,
                    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                    title VARCHAR(255) DEFAULT 'New Conversation',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS patient_state (
                    session_id UUID PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
                    medical_state JSONB NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id UUID PRIMARY KEY,
                    session_id UUID REFERENCES sessions(id) ON DELETE CASCADE,
                    speaker VARCHAR(50) NOT NULL,
                    agent_name VARCHAR(100),
                    message TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS health_reports (
                    id UUID PRIMARY KEY,
                    session_id UUID REFERENCES sessions(id) ON DELETE CASCADE,
                    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                    gender VARCHAR(50),
                    report_data JSONB NOT NULL,
                    report_markdown TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                ALTER TABLE users ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
                ALTER TABLE sessions ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
                ALTER TABLE messages ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
                """
            )

    # ==========================================================
    # User
    # ==========================================================

    def get_or_create_user(
        self,
        name: str,
        age: int,
        gender: str,
    ) -> str:

        with self.conn.cursor() as cur:

            # Check if user already exists
            cur.execute(
                """
                SELECT id
                FROM users
                WHERE name = %s
                """,
                (name,),
            )

            row = cur.fetchone()

            if row:
                return str(row[0])

            # Create new user
            user_id = str(uuid.uuid4())

            cur.execute(
                """
                INSERT INTO users
                (id, name, age, gender)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    user_id,
                    name,
                    age,
                    gender,
                ),
            )

            return user_id

    def get_user(self, user_id: str):
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, age, gender, created_at
                FROM users
                WHERE id = %s
                """,
                (user_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {
                "id": str(row[0]),
                "name": row[1],
                "age": row[2],
                "gender": row[3],
                "created_at": row[4],
            }

    def get_user_by_session(self, session_id: str):
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.name, u.age, u.gender
                FROM users u
                JOIN sessions s ON u.id = s.user_id
                WHERE s.id = %s
                """,
                (session_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {
                "id": str(row[0]),
                "name": row[1],
                "age": row[2],
                "gender": row[3],
            }

    # ==========================================================
    # Session
    # ==========================================================

    def create_session(
        self,
        user_id: str,
        title: str = "New Conversation",
    ) -> str:

        session_id = str(uuid.uuid4())

        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sessions
                (id, user_id, title)
                VALUES (%s, %s, %s)
                """,
                (
                    session_id,
                    user_id,
                    title,
                ),
            )

        # Create an empty patient state for this session
        self.create_patient_state(session_id)

        return session_id

    # ==========================================================
    # Patient State
    # ==========================================================

    def create_patient_state(self, session_id: str):

        initial_state = {
            "patient_info": {},
            "chief_complaint": None,
            "symptoms": [],
            "history": {},
            "risk_factors": {},
            "vitals": {},
            "current_medications": [],
            "allergies": [],
            "prediction": {},
            "notes": "",
        }

        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO patient_state
                (session_id, medical_state)
                VALUES (%s, %s)
                """,
                (
                    session_id,
                    json.dumps(initial_state),
                ),
            )

    def get_patient_state(self, session_id: str):

        with self.conn.cursor() as cur:

            cur.execute(
                """
                SELECT medical_state
                FROM patient_state
                WHERE session_id = %s
                """,
                (session_id,),
            )

            row = cur.fetchone()

            if row is None:
                return None

            return row[0]

    def update_patient_state(
        self,
        session_id: str,
        medical_state: dict,
    ):

        with self.conn.cursor() as cur:

            cur.execute(
                """
                UPDATE patient_state
                SET medical_state = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE session_id = %s
                """,
                (
                    json.dumps(medical_state),
                    session_id,
                ),
            )

    # ==========================================================
    # Messages
    # ==========================================================

    def save_message(
        self,
        session_id: str,
        speaker: str,
        message: str,
        agent_name: str = "system",
    ):

        message_id = str(uuid.uuid4())

        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO messages
                (id, session_id, speaker, agent_name, message)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    message_id,
                    session_id,
                    speaker,
                    agent_name,
                    message,
                ),
            )

    # ==========================================================
    # Read Messages
    # ==========================================================

    def get_messages(
        self,
        session_id: str,
    ):

        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT speaker, agent_name, message, created_at
                FROM messages
                WHERE session_id = %s
                ORDER BY created_at ASC
                """,
                (session_id,),
            )

            return cur.fetchall()

    # ==========================================================
    # Health Reports
    # ==========================================================

    def save_health_report(
        self,
        session_id: str,
        user_id: str,
        gender: str,
        report_data: dict,
        report_markdown: str,
    ) -> str:
        report_id = str(uuid.uuid4())

        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO health_reports
                (id, session_id, user_id, gender, report_data, report_markdown)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    report_id,
                    session_id,
                    user_id,
                    gender,
                    json.dumps(report_data),
                    report_markdown,
                ),
            )

        return report_id

    def get_health_report(self, session_id: str):
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, user_id, gender, report_data, report_markdown, created_at
                FROM health_reports
                WHERE session_id = %s
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (session_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {
                "id": str(row[0]),
                "user_id": str(row[1]),
                "gender": row[2],
                "report_data": row[3],
                "report_markdown": row[4],
                "created_at": row[5],
            }

    # ==========================================================
    # Close Connection
    # ==========================================================

    def close(self):
        self.conn.close()