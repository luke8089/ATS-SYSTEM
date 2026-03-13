"""
Database module for CV Analyzer
Handles all MySQL database operations
"""

import mysql.connector
from mysql.connector import Error


DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "cv_analyzer",
}


def get_connection():
    """Create and return a MySQL database connection."""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except Error as e:
        print(f"Database connection error: {e}")
        return None


def init_db():
    """Initialize the database and tables if they don't exist."""
    try:
        # First connect without specifying database to create it
        conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
        )
        cursor = conn.cursor()
        cursor.execute("CREATE DATABASE IF NOT EXISTS cv_analyzer")
        cursor.close()
        conn.close()

        # Now connect to the database and create tables
        conn = get_connection()
        if conn is None:
            return False

        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(150) NOT NULL UNIQUE,
                password VARCHAR(255) NOT NULL,
                role VARCHAR(50) DEFAULT 'recruiter',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS candidates (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(150) NOT NULL,
                email VARCHAR(150) DEFAULT NULL,
                cv_file VARCHAR(255) NOT NULL,
                extracted_skills TEXT DEFAULT NULL,
                experience_years FLOAT DEFAULT 0,
                education TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS job_descriptions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                job_title VARCHAR(200) NOT NULL,
                required_skills TEXT NOT NULL,
                description TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS candidate_scores (
                id INT AUTO_INCREMENT PRIMARY KEY,
                candidate_id INT NOT NULL,
                job_id INT NOT NULL,
                score FLOAT DEFAULT 0,
                ranking INT DEFAULT 0,
                FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
                FOREIGN KEY (job_id) REFERENCES job_descriptions(id) ON DELETE CASCADE
            )
        """)

        # Insert default admin user if not exists
        cursor.execute("SELECT COUNT(*) FROM users WHERE email = 'admin@ats.com'")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)",
                ("Admin", "admin@ats.com", "admin123", "admin"),
            )

        conn.commit()
        cursor.close()
        conn.close()
        print("Database initialized successfully.")
        return True

    except Error as e:
        print(f"Database initialization error: {e}")
        return False


# ── User Operations ──────────────────────────────────────────────────────────

def authenticate_user(email, password):
    """Authenticate a user by email and password."""
    conn = get_connection()
    if conn is None:
        return None
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM users WHERE email = %s AND password = %s",
        (email, password),
    )
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    return user


# ── Candidate Operations ─────────────────────────────────────────────────────

def insert_candidate(name, email, cv_file, extracted_skills, experience_years, education):
    """Insert a new candidate into the database."""
    conn = get_connection()
    if conn is None:
        return None
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO candidates (name, email, cv_file, extracted_skills, experience_years, education)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (name, email, cv_file, extracted_skills, experience_years, education),
    )
    conn.commit()
    candidate_id = cursor.lastrowid
    cursor.close()
    conn.close()
    return candidate_id


def get_all_candidates():
    """Get all candidates."""
    conn = get_connection()
    if conn is None:
        return []
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM candidates ORDER BY created_at DESC")
    candidates = cursor.fetchall()
    cursor.close()
    conn.close()
    return candidates


def get_candidate_by_id(candidate_id):
    """Get a single candidate by ID."""
    conn = get_connection()
    if conn is None:
        return None
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM candidates WHERE id = %s", (candidate_id,))
    candidate = cursor.fetchone()
    cursor.close()
    conn.close()
    return candidate


def get_total_candidates():
    """Get total number of candidates."""
    conn = get_connection()
    if conn is None:
        return 0
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM candidates")
    count = cursor.fetchone()[0]
    cursor.close()
    conn.close()
    return count


# ── Job Description Operations ───────────────────────────────────────────────

def insert_job(job_title, required_skills, description):
    """Insert a new job description."""
    conn = get_connection()
    if conn is None:
        return None
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO job_descriptions (job_title, required_skills, description)
           VALUES (%s, %s, %s)""",
        (job_title, required_skills, description),
    )
    conn.commit()
    job_id = cursor.lastrowid
    cursor.close()
    conn.close()
    return job_id


def get_all_jobs():
    """Get all job descriptions."""
    conn = get_connection()
    if conn is None:
        return []
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM job_descriptions ORDER BY created_at DESC")
    jobs = cursor.fetchall()
    cursor.close()
    conn.close()
    return jobs


def get_job_by_id(job_id):
    """Get a single job description by ID."""
    conn = get_connection()
    if conn is None:
        return None
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM job_descriptions WHERE id = %s", (job_id,))
    job = cursor.fetchone()
    cursor.close()
    conn.close()
    return job


def get_total_jobs():
    """Get total number of job postings."""
    conn = get_connection()
    if conn is None:
        return 0
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM job_descriptions")
    count = cursor.fetchone()[0]
    cursor.close()
    conn.close()
    return count


# ── Candidate Scores Operations ──────────────────────────────────────────────

def insert_or_update_score(candidate_id, job_id, score):
    """Insert or update a candidate's score for a job."""
    conn = get_connection()
    if conn is None:
        return
    cursor = conn.cursor()
    # Check if score already exists
    cursor.execute(
        "SELECT id FROM candidate_scores WHERE candidate_id = %s AND job_id = %s",
        (candidate_id, job_id),
    )
    existing = cursor.fetchone()
    if existing:
        cursor.execute(
            "UPDATE candidate_scores SET score = %s WHERE id = %s",
            (score, existing[0]),
        )
    else:
        cursor.execute(
            "INSERT INTO candidate_scores (candidate_id, job_id, score) VALUES (%s, %s, %s)",
            (candidate_id, job_id, score),
        )
    conn.commit()
    cursor.close()
    conn.close()


def update_rankings(job_id):
    """Recalculate and update rankings for a specific job."""
    conn = get_connection()
    if conn is None:
        return
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id FROM candidate_scores WHERE job_id = %s ORDER BY score DESC",
        (job_id,),
    )
    scores = cursor.fetchall()
    for rank, row in enumerate(scores, start=1):
        cursor.execute(
            "UPDATE candidate_scores SET ranking = %s WHERE id = %s",
            (rank, row["id"]),
        )
    conn.commit()
    cursor.close()
    conn.close()


def get_scores_for_job(job_id):
    """Get all candidate scores for a specific job, sorted by score DESC."""
    conn = get_connection()
    if conn is None:
        return []
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """SELECT cs.*, c.name AS candidate_name, c.extracted_skills,
                  c.experience_years, c.education
           FROM candidate_scores cs
           JOIN candidates c ON cs.candidate_id = c.id
           WHERE cs.job_id = %s
           ORDER BY cs.score DESC""",
        (job_id,),
    )
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return results


def get_top_candidates(limit=5):
    """Get top ranked candidates across all jobs."""
    conn = get_connection()
    if conn is None:
        return []
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """SELECT c.name AS candidate_name, c.extracted_skills,
                  cs.score, jd.job_title
           FROM candidate_scores cs
           JOIN candidates c ON cs.candidate_id = c.id
           JOIN job_descriptions jd ON cs.job_id = jd.id
           ORDER BY cs.score DESC
           LIMIT %s""",
        (limit,),
    )
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return results


def get_scores_for_candidate(candidate_id):
    """Get all scores for a specific candidate across all jobs."""
    conn = get_connection()
    if conn is None:
        return []
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """SELECT cs.*, jd.job_title, jd.required_skills
           FROM candidate_scores cs
           JOIN job_descriptions jd ON cs.job_id = jd.id
           WHERE cs.candidate_id = %s
           ORDER BY cs.score DESC""",
        (candidate_id,),
    )
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return results


def delete_candidate(candidate_id):
    """Delete a candidate by ID."""
    conn = get_connection()
    if conn is None:
        return False
    cursor = conn.cursor()
    cursor.execute("DELETE FROM candidates WHERE id = %s", (candidate_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return True


def delete_job(job_id):
    """Delete a job by ID."""
    conn = get_connection()
    if conn is None:
        return False
    cursor = conn.cursor()
    cursor.execute("DELETE FROM job_descriptions WHERE id = %s", (job_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return True
