CREATE DATABASE IF NOT EXISTS emp_attendance_db;
USE emp_attendance_db;

-- 1. Departments Table
CREATE TABLE Departments (
    dept_id INT AUTO_INCREMENT PRIMARY KEY,
    dept_name VARCHAR(100) NOT NULL UNIQUE
);

-- 2. Employees Table
CREATE TABLE Employees (
    emp_id INT AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    role VARCHAR(50) NOT NULL,
    dept_id INT,
    join_date DATE NOT NULL,
    status ENUM('Active', 'Inactive') DEFAULT 'Active',
    FOREIGN KEY (dept_id) REFERENCES Departments(dept_id) ON DELETE SET NULL
);

-- 3. Attendance Table
CREATE TABLE Attendance (
    attendance_id INT AUTO_INCREMENT PRIMARY KEY,
    emp_id INT NOT NULL,
    att_date DATE NOT NULL,
    check_in TIME,
    check_out TIME,
    status ENUM('Present', 'Absent', 'Late', 'Half-Day', 'On Leave') NOT NULL,
    UNIQUE KEY unique_emp_date (emp_id, att_date),
    CHECK (check_out IS NULL OR check_in IS NULL OR check_out > check_in),
    FOREIGN KEY (emp_id) REFERENCES Employees(emp_id) ON DELETE CASCADE
);

-- 4. Leave Types Table
CREATE TABLE Leave_Types (
    leave_type_id INT AUTO_INCREMENT PRIMARY KEY,
    type_name VARCHAR(50) NOT NULL UNIQUE,
    max_days_per_year INT NOT NULL CHECK (max_days_per_year > 0)
);

-- 5. Leave Balances Table
CREATE TABLE Leave_Balances (
    emp_id INT NOT NULL,
    leave_type_id INT NOT NULL,
    year INT NOT NULL,
    total_allocated INT NOT NULL,
    days_used INT DEFAULT 0,
    days_remaining INT GENERATED ALWAYS AS (total_allocated - days_used) STORED,
    PRIMARY KEY (emp_id, leave_type_id, year),
    FOREIGN KEY (emp_id) REFERENCES Employees(emp_id) ON DELETE CASCADE,
    FOREIGN KEY (leave_type_id) REFERENCES Leave_Types(leave_type_id) ON DELETE CASCADE
);

-- 6. Leave Requests Table
CREATE TABLE Leave_Requests (
    request_id INT AUTO_INCREMENT PRIMARY KEY,
    emp_id INT NOT NULL,
    leave_type_id INT NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    reason VARCHAR(255) NOT NULL,
    status ENUM('Pending', 'Approved', 'Rejected') DEFAULT 'Pending',
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date >= start_date),
    FOREIGN KEY (emp_id) REFERENCES Employees(emp_id) ON DELETE CASCADE,
    FOREIGN KEY (leave_type_id) REFERENCES Leave_Types(leave_type_id) ON DELETE CASCADE
);

-- TRIGGER: Automatically deduct leave balance when a request is Approved
DELIMITER //
CREATE TRIGGER after_leave_approved
AFTER UPDATE ON Leave_Requests
FOR EACH ROW
BEGIN
    DECLARE num_days INT;
    IF OLD.status = 'Pending' AND NEW.status = 'Approved' THEN
        SET num_days = DATEDIFF(NEW.end_date, NEW.start_date) + 1;
        UPDATE Leave_Balances
        SET days_used = days_used + num_days
        WHERE emp_id = NEW.emp_id
          AND leave_type_id = NEW.leave_type_id
          AND year = YEAR(NEW.start_date);
    END IF;
END;
//
DELIMITER ;

-- VIEW: Monthly Attendance Summary
CREATE OR REPLACE VIEW Monthly_Attendance_Summary AS
SELECT 
    e.emp_id,
    CONCAT(e.first_name, ' ', e.last_name) AS employee_name,
    d.dept_name,
    DATE_FORMAT(a.att_date, '%Y-%m') AS month_year,
    SUM(CASE WHEN a.status = 'Present' THEN 1 ELSE 0 END) AS present_days,
    SUM(CASE WHEN a.status = 'Late' THEN 1 ELSE 0 END) AS late_days,
    SUM(CASE WHEN a.status = 'Absent' THEN 1 ELSE 0 END) AS absent_days,
    SUM(CASE WHEN a.status = 'On Leave' THEN 1 ELSE 0 END) AS leave_days
FROM Employees e
LEFT JOIN Departments d ON e.dept_id = d.dept_id
LEFT JOIN Attendance a ON e.emp_id = a.emp_id
GROUP BY e.emp_id, month_year;

-- ==========================================
-- SEED DATA FOR DEMO
-- ==========================================
INSERT INTO Departments (dept_name) VALUES ('Engineering'), ('Human Resources'), ('Sales'), ('Finance');

INSERT INTO Employees (first_name, last_name, email, role, dept_id, join_date) VALUES
('Aarav', 'Sharma', 'aarav.sharma@company.in', 'Software Engineer', 1, '2024-01-15'),
('Priya', 'Patel', 'priya.patel@company.in', 'HR Manager', 2, '2023-06-10'),
('Rohan', 'Verma', 'rohan.verma@company.in', 'Sales Executive', 3, '2024-03-01'),
('Sneha', 'Nair', 'sneha.nair@company.in', 'Financial Analyst', 4, '2023-11-20');

INSERT INTO Leave_Types (type_name, max_days_per_year) VALUES
('Casual Leave', 12),
('Sick Leave', 10),
('Earned Leave', 15);

-- Allocate 2026 Leave Balances for all seeded employees
INSERT INTO Leave_Balances (emp_id, leave_type_id, year, total_allocated, days_used) VALUES
(1, 1, 2026, 12, 2), (1, 2, 2026, 10, 0), (1, 3, 2026, 15, 0),
(2, 1, 2026, 12, 1), (2, 2, 2026, 10, 1), (2, 3, 2026, 15, 0),
(3, 1, 2026, 12, 0), (3, 2, 2026, 10, 0), (3, 3, 2026, 15, 3),
(4, 1, 2026, 12, 0), (4, 2, 2026, 10, 2), (4, 3, 2026, 15, 0);

INSERT INTO Attendance (emp_id, att_date, check_in, check_out, status) VALUES
(1, CURDATE(), '09:10:00', '18:00:00', 'Present'),
(2, CURDATE(), '09:45:00', '18:15:00', 'Late'),
(3, CURDATE(), NULL, NULL, 'Absent'),
(4, CURDATE(), '09:05:00', '17:50:00', 'Present');

INSERT INTO Leave_Requests (emp_id, leave_type_id, start_date, end_date, reason, status) VALUES
(1, 1, DATE_ADD(CURDATE(), INTERVAL 2 DAY), DATE_ADD(CURDATE(), INTERVAL 3 DAY), 'Family function', 'Pending'),
(3, 2, DATE_ADD(CURDATE(), INTERVAL 1 DAY), DATE_ADD(CURDATE(), INTERVAL 1 DAY), 'Medical checkup', 'Pending');