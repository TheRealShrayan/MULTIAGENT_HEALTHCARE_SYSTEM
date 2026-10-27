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
            sslmode="require",  # Required for Neon Cloud PostgreSQL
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
    def get_or_create_google_user(
        self,
        email: str,
        name: str,
        auth_provider: str,
        auth_subject: str,
    ) -> str:
        """Find or create a user using a verified Google identity."""

        if auth_provider != "google":
            raise ValueError("Unsupported authentication provider")

        email = email.strip().lower()
        name = name.strip() or email.split("@")[0]

        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (
                    id, name, email, auth_provider, auth_subject
                )
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (auth_provider, auth_subject)
                WHERE auth_provider IS NOT NULL
                  AND auth_subject IS NOT NULL
                DO UPDATE SET
                    email = EXCLUDED.email,
                    name = EXCLUDED.name
                RETURNING id
                """,
                (
                    str(uuid.uuid4()),
                    name,
                    email,
                    auth_provider,
                    auth_subject,
                ),
            )
            row = cur.fetchone()

        if not row:
            raise RuntimeError("Could not retrieve authenticated user")

        return str(row[0])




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
    # ECG Analyses
    # ==========================================================

    def save_ecg_analysis(
        self,
        session_id: str,
        predicted_class: str,
        model_score: float,
        class_scores: dict,
        model_version: str = "ecg-mobilenetv2-v1",
        user_id: str = None,
    ) -> dict:
        """
        Save one ECG prediction for an existing session.

        If user_id is supplied, verify that the session belongs
        to that user before saving.
        """

        # Validate UUID formats.
        try:
            session_id = str(uuid.UUID(str(session_id)))

            if user_id is not None:
                user_id = str(uuid.UUID(str(user_id)))

        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Invalid session_id or user_id.") from exc

        if not predicted_class or not isinstance(predicted_class, str):
            raise ValueError("predicted_class must be a non-empty string.")

        try:
            model_score = float(model_score)
        except (TypeError, ValueError) as exc:
            raise ValueError("model_score must be numeric.") from exc

        if not 0.0 <= model_score <= 1.0:
            raise ValueError("model_score must be between 0 and 1.")

        if not isinstance(class_scores, dict) or not class_scores:
            raise ValueError("class_scores must be a non-empty dictionary.")

        try:
            normalized_scores = {
                str(name): float(score)
                for name, score in class_scores.items()
            }
        except (TypeError, ValueError) as exc:
            raise ValueError("All class scores must be numeric.") from exc

        import math

        if any(
            not math.isfinite(score) or not 0.0 <= score <= 1.0
            for score in normalized_scores.values()
        ):
            raise ValueError("Each class score must be finite and between 0 and 1.")

        # Verify the session exists and, if supplied, belongs to this user.
        with self.conn.cursor() as cur:
            if user_id is not None:
                cur.execute(
                    """
                    SELECT id
                    FROM sessions
                    WHERE id = %s AND user_id = %s
                    """,
                    (session_id, user_id),
                )
            else:
                cur.execute(
                    """
                    SELECT id
                    FROM sessions
                    WHERE id = %s
                    """,
                    (session_id,),
                )

            if cur.fetchone() is None:
                raise ValueError(
                    "Session not found or the user does not own this session."
                )

            cur.execute(
                """
                INSERT INTO ecg_analyses (
                    session_id,
                    predicted_class,
                    model_score,
                    class_scores,
                    model_version
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING
                    id,
                    session_id,
                    predicted_class,
                    model_score,
                    class_scores,
                    model_version,
                    created_at
                """,
                (
                    session_id,
                    predicted_class,
                    model_score,
                    json.dumps(normalized_scores),
                    model_version,
                ),
            )

            row = cur.fetchone()

        return {
            "id": str(row[0]),
            "session_id": str(row[1]),
            "predicted_class": row[2],
            "model_score": float(row[3]),
            "class_scores": row[4],
            "model_version": row[5],
            "created_at": row[6].isoformat() if row[6] else None,
        }

    def get_latest_ecg_analysis(
        self,
        session_id: str,
        user_id: str = None,
    ):
        """
        Retrieve the latest ECG analysis for a session.

        When user_id is supplied, also verify session ownership.
        Returns None when no matching analysis exists.
        """

        try:
            session_id = str(uuid.UUID(str(session_id)))

            if user_id is not None:
                user_id = str(uuid.UUID(str(user_id)))

        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Invalid session_id or user_id.") from exc

        with self.conn.cursor() as cur:
            if user_id is not None:
                cur.execute(
                    """
                    SELECT
                        ea.id,
                        ea.session_id,
                        ea.predicted_class,
                        ea.model_score,
                        ea.class_scores,
                        ea.model_version,
                        ea.created_at
                    FROM ecg_analyses ea
                    JOIN sessions s ON s.id = ea.session_id
                    WHERE ea.session_id = %s
                      AND s.user_id = %s
                    ORDER BY ea.created_at DESC, ea.id DESC
                    LIMIT 1
                    """,
                    (session_id, user_id),
                )
            else:
                cur.execute(
                    """
                    SELECT
                        id,
                        session_id,
                        predicted_class,
                        model_score,
                        class_scores,
                        model_version,
                        created_at
                    FROM ecg_analyses
                    WHERE session_id = %s
                    ORDER BY created_at DESC, id DESC
                    LIMIT 1
                    """,
                    (session_id,),
                )

            row = cur.fetchone()

        if row is None:
            return None

        return {
            "id": str(row[0]),
            "session_id": str(row[1]),
            "predicted_class": row[2],
            "model_score": float(row[3]),
            "class_scores": row[4],
            "model_version": row[5],
            "created_at": row[6].isoformat() if row[6] else None,
        }

    def get_ecg_analyses(
        self,
        session_id: str,
        user_id: str = None,
    ) -> list:
        """
        Retrieve ECG analysis history for a session, newest first.
        """

        try:
            session_id = str(uuid.UUID(str(session_id)))

            if user_id is not None:
                user_id = str(uuid.UUID(str(user_id)))

        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Invalid session_id or user_id.") from exc

        with self.conn.cursor() as cur:
            if user_id is not None:
                cur.execute(
                    """
                    SELECT
                        ea.id,
                        ea.session_id,
                        ea.predicted_class,
                        ea.model_score,
                        ea.class_scores,
                        ea.model_version,
                        ea.created_at
                    FROM ecg_analyses ea
                    JOIN sessions s ON s.id = ea.session_id
                    WHERE ea.session_id = %s
                      AND s.user_id = %s
                    ORDER BY ea.created_at DESC, ea.id DESC
                    """,
                    (session_id, user_id),
                )
            else:
                cur.execute(
                    """
                    SELECT
                        id,
                        session_id,
                        predicted_class,
                        model_score,
                        class_scores,
                        model_version,
                        created_at
                    FROM ecg_analyses
                    WHERE session_id = %s
                    ORDER BY created_at DESC, id DESC
                    """,
                    (session_id,),
                )

            rows = cur.fetchall()

        return [
            {
                "id": str(row[0]),
                "session_id": str(row[1]),
                "predicted_class": row[2],
                "model_score": float(row[3]),
                "class_scores": row[4],
                "model_version": row[5],
                "created_at": row[6].isoformat() if row[6] else None,
            }
            for row in rows
        ]
    # ==========================================================
    # Close Connection
    # ==========================================================

    def close(self):
        self.conn.close()