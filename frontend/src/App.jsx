import { useState, useEffect } from "react";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000/api";

function App() {
  const [students, setStudents] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [dashboard, setDashboard] = useState(null);
  const [weakTopics, setWeakTopics] = useState([]);
  const [activeTab, setActiveTab] = useState("student");
  const [loading, setLoading] = useState(false);

  // Live Marks Entry Form State
  const [courseId, setCourseId] = useState("");
  const [assessmentType, setAssessmentType] = useState("Quiz");
  const [marksObtained, setMarksObtained] = useState("");
  const [maxMarks, setMaxMarks] = useState("20");
  const [statusMsg, setStatusMsg] = useState("");

  // Load all students + batch MongoDB aggregation on startup
  const fetchInitialData = () => {
    fetch(`${API_BASE}/students`)
      .then((res) => res.json())
      .then((data) => {
        setStudents(data.students);
        if (data.students.length > 0 && !selectedId) {
          setSelectedId(data.students[0].student_id);
        }
      });

    fetch(`${API_BASE}/analytics/batch-weak-topics`)
      .then((res) => res.json())
      .then((data) => setWeakTopics(data.weak_topics_summary || []));
  };

  useEffect(() => {
    fetchInitialData();
  }, []);

  // Load selected student's combined MySQL + MongoDB data
  const loadDashboard = (id) => {
    if (!id) return;
    setLoading(true);
    fetch(`${API_BASE}/students/${id}/dashboard`)
      .then((res) => res.json())
      .then((data) => {
        setDashboard(data);
        const courses = data?.mysql_relational_data?.courses || [];
        if (courses.length > 0) {
          setCourseId(courses[0].course_id);
        }
        setLoading(false);
      });
  };

  useEffect(() => {
    loadDashboard(selectedId);
  }, [selectedId]);

  const handleReanalyze = async () => {
    if (!selectedId) return;
    setLoading(true);
    await fetch(`${API_BASE}/students/${selectedId}/analyze`, { method: "POST" });
    loadDashboard(selectedId);
  };

  // Submit new marks to MySQL -> Triggers SQL Alert -> Updates MongoDB AI Profile
  const handleAddMarks = async (e) => {
    e.preventDefault();
    if (!courseId || marksObtained === "") return;

    setStatusMsg("Inserting into MySQL & updating MongoDB AI profile...");
    const today = new Date().toISOString().split("T")[0];

    const res = await fetch(`${API_BASE}/assessments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        student_id: Number(selectedId),
        course_id: Number(courseId),
        assessment_type: assessmentType,
        marks_obtained: Number(marksObtained),
        max_marks: Number(maxMarks),
        assessment_date: today,
      }),
    });

    if (res.ok) {
      await fetch(`${API_BASE}/students/${selectedId}/analyze`, { method: "POST" });
      setMarksObtained("");
      setStatusMsg("Saved! MySQL Trigger & MongoDB AI Profile refreshed.");
      loadDashboard(selectedId);
      fetchInitialData();
      setTimeout(() => setStatusMsg(""), 4000);
    } else {
      setStatusMsg("Error adding marks. Check backend terminal.");
    }
  };

  const sqlData = dashboard?.mysql_relational_data;
  const mongoData = dashboard?.mongodb_document_data;

  return (
    <div className="app-container">
      {/* Header */}
      <div className="navbar">
        <div>
          <h1>AI-Powered Student Performance Analyzer</h1>
          <p>DBMS Capstone Project • MySQL 8.0 + MongoDB + FastAPI + React</p>
        </div>

        <div className="controls">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
          >
            {students.map((s) => (
              <option key={s.student_id} value={s.student_id}>
                {s.roll_no} - {s.full_name} ({s.overall_avg}%)
              </option>
            ))}
          </select>
          <button onClick={handleReanalyze}>Re-Run AI Model</button>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="tabs">
        <button
          className={`tab-btn ${activeTab === "student" ? "active" : ""}`}
          onClick={() => setActiveTab("student")}
        >
          Student Polyglot View (MySQL + MongoDB)
        </button>
        <button
          className={`tab-btn ${activeTab === "batch" ? "active" : ""}`}
          onClick={() => setActiveTab("batch")}
        >
          Batch Weak Topics (MongoDB Aggregation)
        </button>
      </div>

      {loading && <p>Loading database records...</p>}

      {/* TAB 1: Individual Student Dual-Database View */}
      {!loading && activeTab === "student" && sqlData && mongoData && (
        <>
          <div className="dashboard-grid">
            {/* LEFT CARD: MYSQL */}
            <div className="card">
              <span className="badge badge-mysql">MySQL Relational Engine</span>
              <h2>
                {sqlData.student.full_name} ({sqlData.student.roll_no})
              </h2>
              <p>
                {sqlData.student.department} | Semester {sqlData.student.semester} |{" "}
                {sqlData.student.email}
              </p>

              <h3>Course Marks & Class Rank (SQL View + Window Function)</h3>
              <table>
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Subject</th>
                    <th>Avg %</th>
                    <th>Attendance</th>
                    <th>Rank</th>
                  </tr>
                </thead>
                <tbody>
                  {sqlData.courses.map((c) => (
                    <tr key={c.course_id}>
                      <td>{c.course_code}</td>
                      <td>{c.course_name}</td>
                      <td>{c.avg_score_pct}%</td>
                      <td>{c.attendance_pct}%</td>
                      <td>#{c.class_rank}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <h3>Automated SQL Trigger Alerts</h3>
              {sqlData.alerts.length === 0 ? (
                <p>No SQL trigger alerts fired for this student.</p>
              ) : (
                sqlData.alerts.map((a) => (
                  <div key={a.alert_id} className="alert-item">
                    <strong>[{a.alert_type}]</strong> {a.course_code}: {a.message}
                  </div>
                ))
              )}
            </div>

            {/* RIGHT CARD: MONGODB */}
            <div className="card">
              <span className="badge badge-mongo">MongoDB Document Store</span>
              <h2>AI Risk Prediction & Study Plan</h2>
              <p>
                <strong>Risk Level:</strong>{" "}
                <span className={`risk-${mongoData.ai_profile.risk_category}`}>
                  {mongoData.ai_profile.risk_category}
                </span>{" "}
                | <strong>Risk Score:</strong> {mongoData.ai_profile.risk_score}
              </p>

              <h3>Personalized Study Roadmap (Nested JSON)</h3>
              {mongoData.ai_profile.ai_study_plan.map((item, idx) => (
                <div key={idx} className="plan-item">
                  <strong>
                    [{item.priority}] {item.area}:
                  </strong>{" "}
                  {item.action}
                </div>
              ))}

              <h3>Recent Behavioral Logs (TTL Collection)</h3>
              <pre className="json-box">
                {JSON.stringify(mongoData.recent_activity_logs, null, 2)}
              </pre>
            </div>
          </div>

          {/* LIVE DEMO TRIGGER CARD */}
          <div className="card" style={{ marginTop: "24px" }}>
            <span className="badge badge-mysql">Live Polyglot Transaction Demo</span>
            <h2>Add New Assessment Marks (Fires MySQL Trigger + Updates MongoDB AI)</h2>
            <p>
              Tip for viva demo: Enter marks below 40% (e.g., <strong>5</strong> out of{" "}
              <strong>20</strong>) to see MySQL&apos;s <code>trg_check_low_marks</code>{" "}
              trigger fire an alert and MongoDB&apos;s AI study plan update live.
            </p>

            <form
              onSubmit={handleAddMarks}
              style={{
                display: "flex",
                gap: "12px",
                flexWrap: "wrap",
                alignItems: "center",
                marginTop: "12px",
              }}
            >
              <select
                value={courseId}
                onChange={(e) => setCourseId(e.target.value)}
                style={{ background: "#1e293b", color: "#fff" }}
              >
                {sqlData.courses.map((c) => (
                  <option key={c.course_id} value={c.course_id}>
                    {c.course_code} - {c.course_name}
                  </option>
                ))}
              </select>

              <select
                value={assessmentType}
                onChange={(e) => setAssessmentType(e.target.value)}
                style={{ background: "#1e293b", color: "#fff" }}
              >
                <option value="Quiz">Quiz</option>
                <option value="Assignment">Assignment</option>
                <option value="Midterm">Midterm</option>
              </select>

              <input
                type="number"
                step="0.5"
                placeholder="Marks Obtained (e.g. 5)"
                value={marksObtained}
                onChange={(e) => setMarksObtained(e.target.value)}
                required
                style={{
                  padding: "10px 14px",
                  borderRadius: "10px",
                  border: "1px solid #cbd5e1",
                  fontSize: "14px",
                  width: "190px",
                }}
              />

              <input
                type="number"
                placeholder="Max Marks"
                value={maxMarks}
                onChange={(e) => setMaxMarks(e.target.value)}
                required
                style={{
                  padding: "10px 14px",
                  borderRadius: "10px",
                  border: "1px solid #cbd5e1",
                  fontSize: "14px",
                  width: "120px",
                }}
              />

              <button type="submit">Submit Marks &amp; Sync Databases</button>
            </form>

            {statusMsg && (
              <p style={{ marginTop: "10px", color: "#047857", fontWeight: "700" }}>
                {statusMsg}
              </p>
            )}
          </div>
        </>
      )}

      {/* TAB 2: MongoDB Aggregation Pipeline Demo */}
      {!loading && activeTab === "batch" && (
        <div className="card" style={{ marginTop: "24px" }}>
          <span className="badge badge-mongo">
            MongoDB $unwind + $group Aggregation Pipeline
          </span>
          <h2>Top Struggling Subjects Across the Batch</h2>
          <p>
            Calculated directly inside MongoDB by unwinding nested{" "}
            <code>weak_courses</code> arrays across all student AI profiles.
          </p>
          <table>
            <thead>
              <tr>
                <th>Course Code</th>
                <th>Course Name</th>
                <th>Students Below 65%</th>
                <th>Avg Score in Weak Group</th>
              </tr>
            </thead>
            <tbody>
              {weakTopics.map((t) => (
                <tr key={t._id}>
                  <td>{t._id}</td>
                  <td>{t.course_name}</td>
                  <td>{t.struggling_students_count}</td>
                  <td>{Number(t.avg_score_in_weak_group).toFixed(2)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default App;