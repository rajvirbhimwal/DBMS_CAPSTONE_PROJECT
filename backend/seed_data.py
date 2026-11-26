import random
from datetime import date, timedelta
from faker import Faker
from db_mysql import get_mysql_conn, fetch_student_full_sql_profile
from db_mongo import ai_profiles_col, activity_logs_col, log_learning_activity, upsert_ai_profile
from ml_engine import ai_engine

fake = Faker("en_IN")

COURSES = [
    ("CS201", "Database Management Systems", 4),
    ("CS202", "Design & Analysis of Algorithms", 4),
    ("AI203", "Machine Learning Foundations", 4),
    ("CS204", "Operating Systems", 3),
    ("MA205", "Probability & Statistics for AI", 3),
]

def seed():
    conn = get_mysql_conn()
    cursor = conn.cursor()

    # Clear existing data cleanly
    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
    for tbl in ["academic_alerts", "attendance", "assessments", "enrollments", "courses", "students"]:
        cursor.execute(f"TRUNCATE TABLE {tbl}")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
    ai_profiles_col.delete_many({})
    activity_logs_col.delete_many({})

    # 1. Insert Courses
    course_ids = []
    for code, name, credits in COURSES:
        cursor.execute("INSERT INTO courses (course_code, course_name, credits) VALUES (%s, %s, %s)", (code, name, credits))
        course_ids.append(cursor.lastrowid)

    # 2. Insert 25 Students
    student_ids = []
    for i in range(1, 26):
        roll = f"24CSE{100 + i}"
        name = fake.name()
        email = f"{roll.lower()}@university.edu.in"
        cursor.execute(
            "INSERT INTO students (roll_no, full_name, email, semester, department) VALUES (%s, %s, %s, %s, %s)",
            (roll, name, email, 4, "CSE-AIML")
        )
        student_ids.append(cursor.lastrowid)

    # 3. Enrollments, Assessments & Attendance
    base_date = date(2026, 8, 10)
    for idx, sid in enumerate(student_ids):
        archetype = "high" if idx % 3 == 0 else ("avg" if idx % 3 == 1 else "risk")

        for cid in course_ids:
            cursor.execute(
                "INSERT INTO enrollments (student_id, course_id, academic_year) VALUES (%s, %s, %s)",
                (sid, cid, "2026-27")
            )
            eid = cursor.lastrowid

            # Insert 3 assessments per course
            assessments_spec = [("Quiz", 20), ("Assignment", 30), ("Midterm", 50)]
            for a_idx, (a_type, max_m) in enumerate(assessments_spec):
                if archetype == "high":
                    ratio = random.uniform(0.78, 0.98)
                elif archetype == "avg":
                    ratio = random.uniform(0.55, 0.78)
                else:
                    ratio = random.uniform(0.25, 0.58)  # Fires <40% trigger!

                marks = round(max_m * ratio, 1)
                a_date = base_date + timedelta(days=(a_idx + 1) * 18)
                cursor.execute(
                    "INSERT INTO assessments (enrollment_id, assessment_type, marks_obtained, max_marks, assessment_date) VALUES (%s, %s, %s, %s, %s)",
                    (eid, a_type, marks, max_m, a_date)
                )

            # Insert 10 attendance records per course
            for day in range(10):
                att_date = base_date + timedelta(days=day * 3)
                present_prob = 0.95 if archetype == "high" else (0.80 if archetype == "avg" else 0.60)
                status = "Present" if random.random() < present_prob else "Absent"
                cursor.execute(
                    "INSERT INTO attendance (enrollment_id, class_date, status) VALUES (%s, %s, %s)",
                    (eid, att_date, status)
                )

        conn.commit()

        # 4. Seed MongoDB Activity Logs & Run AI Engine
        study_hours = round(random.uniform(11, 16), 1) if archetype == "high" else (
            round(random.uniform(6, 10), 1) if archetype == "avg" else round(random.uniform(1.5, 4.5), 1)
        )
        log_learning_activity(sid, "WEEKLY_LMS_SUMMARY", {
            "study_hours": study_hours,
            "videos_watched": random.randint(2, 15),
            "submitted_late": archetype == "risk"
        })

        sql_profile = fetch_student_full_sql_profile(sid)
        analysis = ai_engine.analyze_student(sql_profile, [{"metadata": {"study_hours": study_hours, "submitted_late": archetype == "risk"}}])
        upsert_ai_profile(sid, analysis)

    cursor.close()
    conn.close()
    print("Successfully seeded 25 students across MySQL and MongoDB!")

if __name__ == "__main__":
    seed()