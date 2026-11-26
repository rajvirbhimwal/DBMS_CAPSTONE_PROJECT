import numpy as np
from sklearn.ensemble import RandomForestClassifier

class StudentPerformanceAI:
    def __init__(self):
        self.model = RandomForestClassifier(n_estimators=100, random_state=42)
        self._train_initial_model()

    def _train_initial_model(self):
        # Features: [avg_score_pct, attendance_pct, lms_weekly_hours, late_submissions]
        X_train = np.array([
            [88, 95, 14.0, 0],
            [92, 98, 16.5, 0],
            [76, 85, 10.0, 1],
            [81, 90, 11.5, 0],
            [64, 78, 7.0, 2],
            [58, 72, 5.5, 3],
            [45, 62, 3.0, 5],
            [38, 55, 2.0, 6],
            [52, 68, 4.0, 4],
            [70, 82, 8.5, 1],
            [41, 60, 2.5, 5],
            [85, 92, 13.0, 0]
        ])
        # Labels: 0 = Low Risk, 1 = Moderate Risk, 2 = High Risk
        y_train = np.array([0, 0, 0, 0, 1, 1, 2, 2, 2, 0, 2, 0])
        self.model.fit(X_train, y_train)

    def analyze_student(self, sql_profile: dict, mongo_logs: list) -> dict:
        courses = sql_profile.get("courses", [])
        if not courses:
            avg_score = 0.0
            avg_attendance = 100.0
        else:
            avg_score = float(np.mean([float(c["avg_score_pct"]) for c in courses]))
            avg_attendance = float(np.mean([float(c["attendance_pct"]) for c in courses]))

        # Extract behavioral metrics from MongoDB logs
        lms_hours = 8.0
        late_submissions = 0
        for log in mongo_logs:
            meta = log.get("metadata", {})
            if "study_hours" in meta:
                lms_hours = float(meta["study_hours"])
            if meta.get("submitted_late"):
                late_submissions += 1

        features = np.array([[avg_score, avg_attendance, lms_hours, late_submissions]])
        risk_class = int(self.model.predict(features)[0])
        probabilities = self.model.predict_proba(features)[0]
        risk_score = round(float(probabilities[1] * 0.5 + probabilities[2] * 1.0), 3)

        risk_labels = {0: "Low", 1: "Moderate", 2: "High"}
        risk_category = risk_labels[risk_class]

        # Identify weak courses (< 65%)
        weak_courses = [
            {
                "course_code": c["course_code"],
                "course_name": c["course_name"],
                "score": float(c["avg_score_pct"]),
                "attendance": float(c["attendance_pct"])
            }
            for c in courses if float(c["avg_score_pct"]) < 65.0
        ]

        # Build personalized structured study plan
        study_plan = []
        if avg_attendance < 75.0:
            study_plan.append({
                "priority": "Critical",
                "area": "Attendance Recovery",
                "action": f"Current attendance is {avg_attendance:.1f}%. Attend the next 8 consecutive lectures to cross the 75% university threshold."
            })

        for wc in weak_courses:
            study_plan.append({
                "priority": "High",
                "area": f"{wc['course_code']} - {wc['course_name']}",
                "action": f"Score is {wc['score']}%. Dedicate 4 hours/week to core problem sets and review past midterm solutions."
            })

        if not study_plan:
            study_plan.append({
                "priority": "Growth",
                "area": "Advanced Specialization",
                "action": "Performance is strong across all subjects. Focus on competitive coding, research papers, and hackathon projects."
            })

        return {
            "metrics_snapshot": {
                "overall_avg_score": round(avg_score, 2),
                "overall_attendance_pct": round(avg_attendance, 2),
                "lms_weekly_hours": lms_hours,
                "late_submissions": late_submissions
            },
            "risk_score": risk_score,
            "risk_category": risk_category,
            "weak_courses": weak_courses,
            "ai_study_plan": study_plan
        }

ai_engine = StudentPerformanceAI()