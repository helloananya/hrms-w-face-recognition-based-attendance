CREATE DATABASE IF NOT EXISTS hrms_data;
USE hrms_data;

CREATE TABLE IF NOT EXISTS admin (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL
);

CREATE TABLE IF NOT EXISTS employees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    department VARCHAR(100) DEFAULT '',
    position VARCHAR(100) DEFAULT '',
    status ENUM('Active', 'On Leave', 'Inactive') DEFAULT 'Active',
    face_embedding LONGBLOB,
    face_photo VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    date DATE NOT NULL,
    check_in TIME,
    check_out TIME,
    status ENUM('Present', 'Absent', 'Late', 'Half Day') NOT NULL,
    verified_by ENUM('face', 'manual') DEFAULT 'manual',
    FOREIGN KEY (employee_id) REFERENCES employees(id)
);

-- Sample employees (faces not enrolled yet - admin enrolls via webcam)
INSERT INTO employees (name, email, department, position, status) VALUES
('Aarav Mehta', 'aarav@company.com', 'IT', 'Backend Developer', 'Active'),
('Sara Khan', 'sara@company.com', 'Design', 'UX Designer', 'Active'),
('Rohan Patel', 'rohan@company.com', 'DevOps', 'DevOps Engineer', 'Active'),
('Priya Sharma', 'priya@company.com', 'HR', 'HR Manager', 'Active'),
('Vikram Singh', 'vikram@company.com', 'Finance', 'Financial Analyst', 'Active'),
('Anita Rao', 'anita@company.com', 'IT', 'Frontend Developer', 'Active'),
('Rahul Sharma', 'rahul@company.com', 'IT', 'Full Stack Developer', 'Active'),
('Neha Gupta', 'neha@company.com', 'Marketing', 'Marketing Lead', 'Active');
