from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from db_mysql import (
    fetch_all_students,
    fetch_student_full_sql_profile,
    insert_assessment_record,
    get_mysql_conn
)
from db_mongo import (
    get_student_mongo_data,
    upsert_ai_profile,
    log_learning_activity,
    get_batch_weak_topics_aggregation
)
from ml_engine import ai_engine

app = FastAPI(title="AI-Powered Student Performance Analyzer (MySQL + MongoDB)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class NewStudentRequest(BaseModel):
    roll_no: str
    full_name: str
    email: str
    semester: int
    department: str = "CSE-AIML"

class AssessmentCreateRequest(BaseModel):
    student_id: int
    course_id: int
    assessment_type: str
    marks_obtained: float
    max_marks: float
    assessment_date: str

class ActivityLogRequest(BaseModel):
    student_id: int
    event_type: str
    metadata: dict

@app.get("/api/students")
def list_students():
    return {"students": fetch_all_students()}

@app.post("/api/students")
def create_student_polyglot(payload: NewStudentRequest):
    """Polyglot Transaction: Inserts structured student in MySQL AND initializes AI profile in MongoDB."""
    conn = get_mysql_conn()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO students (roll_no, full_name, email, semester, department) VALUES (%s, %s, %s, %s, %s)",
            (payload.roll_no, payload.full_name, payload.email, payload.semester, payload.department)
        )
        conn.commit()
        new_id = cursor.lastrowid

        # Initialize document in MongoDB
        upsert_ai_profile(new_id, {
            "risk_score": 0.0,
            "risk_category": "Low",
            "weak_courses": [],
            "ai_study_plan": []
        })
        return {"message": "Student created in MySQL and initialized in MongoDB", "student_id": new_id}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@app.get("/api/students/{student_id}/dashboard")
def get_combined_dashboard(student_id: int):
    sql_data = fetch_student_full_sql_profile(student_id)
    if not sql_data:
        raise HTTPException(status_code=404, detail="Student not found in MySQL")

    mongo_data = get_student_mongo_data(student_id)

    # Run AI analysis if profile hasn't been generated yet
    if not mongo_data["ai_profile"]:
        analysis = ai_engine.analyze_student(sql_data, mongo_data["recent_activity_logs"])
        mongo_data["ai_profile"] = upsert_ai_profile(student_id, analysis)

    return {
        "mysql_relational_data": sql_data,
        "mongodb_document_data": mongo_data
    }

@app.post("/api/students/{student_id}/analyze")
def run_ai_analysis(student_id: int):
    sql_data = fetch_student_full_sql_profile(student_id)
    if not sql_data:
        raise HTTPException(status_code=404, detail="Student not found")

    mongo_data = get_student_mongo_data(student_id)
    analysis = ai_engine.analyze_student(sql_data, mongo_data["recent_activity_logs"])
    saved_profile = upsert_ai_profile(student_id, analysis)
    return {"message": "AI analysis updated in MongoDB", "ai_profile": saved_profile}

@app.post("/api/assessments")
def add_assessment(payload: AssessmentCreateRequest):
    """Inserts marks into MySQL (fires trg_check_low_marks if < 40%)."""
    conn = get_mysql_conn()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT enrollment_id FROM enrollments WHERE student_id = %s AND course_id = %s",
            (payload.student_id, payload.course_id),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Enrollment not found")

        enrollment_id = row["enrollment_id"]

        cursor.execute(
            """INSERT INTO assessments
               (enrollment_id, assessment_type, marks_obtained, max_marks, assessment_date)
               VALUES (%s, %s, %s, %s, %s)""",
            (
                enrollment_id,
                payload.assessment_type,
                payload.marks_obtained,
                payload.max_marks,
                payload.assessment_date,
            ),
        )
        conn.commit()
        return {"message": "Assessment added to MySQL", "assessment_id": cursor.lastrowid}
    except Exception as e:
        conn.rollback()
        print("ASSESSMENT INSERT ERROR:", e)
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@app.post("/api/activity-logs")
def add_activity_log(payload: ActivityLogRequest):
    """Inserts unstructured behavioral log into MongoDB."""
    log_learning_activity(payload.student_id, payload.event_type, payload.metadata)
    return {"message": "Activity log recorded in MongoDB"}

@app.get("/api/analytics/batch-weak-topics")
def batch_weak_topics():
    """Runs MongoDB Aggregation Pipeline across all student AI profiles."""
    return {"weak_topics_summary": get_batch_weak_topics_aggregation()}