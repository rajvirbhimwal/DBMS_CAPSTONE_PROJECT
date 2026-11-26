DROP DATABASE IF EXISTS student_performance_db;
CREATE DATABASE student_performance_db;
USE student_performance_db;

-- 1. Students Table
CREATE TABLE students (
    student_id INT AUTO_INCREMENT PRIMARY KEY,
    roll_no VARCHAR(20) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    semester INT NOT NULL CHECK (semester BETWEEN 1 AND 8),
    department VARCHAR(50) DEFAULT 'CSE-AIML',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Courses Table
CREATE TABLE courses (
    course_id INT AUTO_INCREMENT PRIMARY KEY,
    course_code VARCHAR(15) NOT NULL UNIQUE,
    course_name VARCHAR(100) NOT NULL,
    credits INT NOT NULL CHECK (credits > 0)
);

-- 3. Enrollments (Connects Students and Courses)
CREATE TABLE enrollments (
    enrollment_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    course_id INT NOT NULL,
    academic_year VARCHAR(10) NOT NULL,
    UNIQUE KEY uq_student_course (student_id, course_id, academic_year),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE CASCADE
);

-- 4. Assessments (Marks)
CREATE TABLE assessments (
    assessment_id INT AUTO_INCREMENT PRIMARY KEY,
    enrollment_id INT NOT NULL,
    assessment_type ENUM('Quiz', 'Assignment', 'Midterm', 'Final') NOT NULL,
    marks_obtained DECIMAL(5,2) NOT NULL CHECK (marks_obtained >= 0),
    max_marks DECIMAL(5,2) NOT NULL CHECK (max_marks > 0),
    assessment_date DATE NOT NULL,
    FOREIGN KEY (enrollment_id) REFERENCES enrollments(enrollment_id) ON DELETE CASCADE
);

-- 5. Attendance
CREATE TABLE attendance (
    attendance_id INT AUTO_INCREMENT PRIMARY KEY,
    enrollment_id INT NOT NULL,
    class_date DATE NOT NULL,
    status ENUM('Present', 'Absent') NOT NULL,
    UNIQUE KEY uq_daily_attendance (enrollment_id, class_date),
    FOREIGN KEY (enrollment_id) REFERENCES enrollments(enrollment_id) ON DELETE CASCADE
);

-- 6. Academic Alerts (Filled automatically by Triggers)
CREATE TABLE academic_alerts (
    alert_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    course_id INT NOT NULL,
    alert_type ENUM('LOW_ATTENDANCE', 'POOR_PERFORMANCE') NOT NULL,
    message VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE CASCADE
);

-- Indexes for fast searching
CREATE INDEX idx_assessments_enrollment_date ON assessments(enrollment_id, assessment_date);
CREATE INDEX idx_attendance_enrollment_status ON attendance(enrollment_id, status);

-- View: Combines student, course, average marks, and attendance %
CREATE VIEW vw_student_course_summary AS
SELECT 
    s.student_id,
    s.roll_no,
    s.full_name,
    c.course_id,
    c.course_code,
    c.course_name,
    ROUND(COALESCE(AVG((a.marks_obtained / a.max_marks) * 100), 0), 2) AS avg_score_pct,
    ROUND(COALESCE(
        (SUM(CASE WHEN att.status = 'Present' THEN 1 ELSE 0 END) / NULLIF(COUNT(DISTINCT att.attendance_id), 0)) * 100, 
    100), 2) AS attendance_pct
FROM students s
JOIN enrollments e ON s.student_id = e.student_id
JOIN courses c ON e.course_id = c.course_id
LEFT JOIN assessments a ON e.enrollment_id = a.enrollment_id
LEFT JOIN attendance att ON e.enrollment_id = att.enrollment_id
GROUP BY s.student_id, s.roll_no, s.full_name, c.course_id, c.course_code, c.course_name;

-- Trigger 1: Auto-alert if a student scores below 40%
DELIMITER //
CREATE TRIGGER trg_check_low_marks
AFTER INSERT ON assessments
FOR EACH ROW
BEGIN
    DECLARE v_student_id INT;
    DECLARE v_course_id INT;
    
    IF (NEW.marks_obtained / NEW.max_marks) < 0.40 THEN
        SELECT student_id, course_id INTO v_student_id, v_course_id
        FROM enrollments WHERE enrollment_id = NEW.enrollment_id;
        
        INSERT INTO academic_alerts (student_id, course_id, alert_type, message)
        VALUES (
            v_student_id, 
            v_course_id, 
            'POOR_PERFORMANCE',
            CONCAT('Scored below 40% in ', NEW.assessment_type, ' (', NEW.marks_obtained, '/', NEW.max_marks, ')')
        );
    END IF;
END //

-- Trigger 2: Auto-alert if attendance drops below 75%
CREATE TRIGGER trg_check_low_attendance
AFTER INSERT ON attendance
FOR EACH ROW
BEGIN
    DECLARE v_total INT;
    DECLARE v_present INT;
    DECLARE v_student_id INT;
    DECLARE v_course_id INT;
    
    SELECT COUNT(*), SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END)
    INTO v_total, v_present
    FROM attendance WHERE enrollment_id = NEW.enrollment_id;
    
    IF v_total >= 4 AND (v_present / v_total) < 0.75 AND NEW.status = 'Absent' THEN
        SELECT student_id, course_id INTO v_student_id, v_course_id
        FROM enrollments WHERE enrollment_id = NEW.enrollment_id;
        
        INSERT INTO academic_alerts (student_id, course_id, alert_type, message)
        VALUES (
            v_student_id,
            v_course_id,
            'LOW_ATTENDANCE',
            CONCAT('Attendance dropped to ', ROUND((v_present / v_total) * 100, 1), '% (Below 75% threshold)')
        );
    END IF;
END //
DELIMITER ;