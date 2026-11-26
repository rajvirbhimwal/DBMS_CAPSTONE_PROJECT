import os
import mysql.connector
from mysql.connector import pooling
from dotenv import load_dotenv

load_dotenv()

mysql_pool = pooling.MySQLConnectionPool(
    pool_name="student_pool",
    pool_size=5,
    host=os.getenv("MYSQL_HOST", "localhost"),
    port=int(os.getenv("MYSQL_PORT", 3306)),
    user=os.getenv("MYSQL_USER", "root"),
    password=os.getenv("MYSQL_PASSWORD", "Password"),
    database=os.getenv("MYSQL_DATABASE", "student_performance_db")
)

def get_mysql_conn():
    return mysql_pool.get_connection()

def fetch_all_students():
    conn = get_mysql_conn()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT s.student_id, s.roll_no, s.full_name, s.email, s.semester, s.department,
                   ROUND(COALESCE(AVG(v.avg_score_pct), 0), 2) AS overall_avg,
                   ROUND(COALESCE(AVG(v.attendance_pct), 100), 2) AS overall_attendance
            FROM students s
            LEFT JOIN vw_student_course_summary v ON s.student_id = v.student_id
            GROUP BY s.student_id
            ORDER BY s.roll_no ASC
        """)
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

def fetch_student_full_sql_profile(student_id: int):
    conn = get_mysql_conn()
    cursor = conn.cursor(dictionary=True)
    try:
        # 1. Basic Student Info
        cursor.execute("SELECT * FROM students WHERE student_id = %s", (student_id,))
        student = cursor.fetchone()
        if not student:
            return None

        # 2. Course Summaries + Window Function Rank
        cursor.execute("""
            WITH RankedCourses AS (
                SELECT *,
                       RANK() OVER (PARTITION BY course_id ORDER BY avg_score_pct DESC) AS class_rank
                FROM vw_student_course_summary
            )
            SELECT * FROM RankedCourses WHERE student_id = %s
        """, (student_id,))
        courses = cursor.fetchall()

        # 3. Assessment History
        cursor.execute("""
            SELECT c.course_code, a.assessment_type, a.marks_obtained, a.max_marks,
                   ROUND((a.marks_obtained / a.max_marks) * 100, 2) AS percentage,
                   a.assessment_date
            FROM assessments a
            JOIN enrollments e ON a.enrollment_id = e.enrollment_id
            JOIN courses c ON e.course_id = c.course_id
            WHERE e.student_id = %s
            ORDER BY a.assessment_date ASC
        """, (student_id,))
        assessments = cursor.fetchall()

        # 4. Trigger-generated Academic Alerts
        cursor.execute("""
            SELECT aa.alert_id, c.course_code, aa.alert_type, aa.message, aa.created_at
            FROM academic_alerts aa
            JOIN courses c ON aa.course_id = c.course_id
            WHERE aa.student_id = %s
            ORDER BY aa.created_at DESC
        """, (student_id,))
        alerts = cursor.fetchall()

        return {
            "student": student,
            "courses": courses,
            "assessments": assessments,
            "alerts": alerts
        }
    finally:
        cursor.close()
        conn.close()

def insert_assessment_record(enrollment_id: int, assessment_type: str, marks_obtained: float, max_marks: float, assessment_date: str):
    conn = get_mysql_conn()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO assessments (enrollment_id, assessment_type, marks_obtained, max_marks, assessment_date)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (enrollment_id, assessment_type, marks_obtained, max_marks, assessment_date)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        cursor.close()
        conn.close()
def get_mysql_conn():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DB", "student_performance_db"),
        autocommit=True
    )