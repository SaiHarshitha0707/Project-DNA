-- Project DNA — Normalized MySQL 8 Schema
-- You can run this manually in MySQL Workbench or use `alembic upgrade head`.

CREATE DATABASE IF NOT EXISTS project_dna CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE project_dna;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    member_code VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'student',
    department VARCHAR(120) NOT NULL DEFAULT 'General Engineering',
    year_of_study VARCHAR(40) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Active',
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    INDEX ix_users_role (role)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(80) NOT NULL UNIQUE,
    description TEXT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS components (
    id INT AUTO_INCREMENT PRIMARY KEY,
    component_name VARCHAR(160) NOT NULL,
    category_id INT NOT NULL,
    description TEXT NOT NULL,
    typical_project VARCHAR(160) NOT NULL DEFAULT '',
    `condition` VARCHAR(40) NOT NULL DEFAULT 'Good',
    image_url VARCHAR(500) NOT NULL DEFAULT '',
    total_quantity INT NOT NULL DEFAULT 1,
    available_quantity INT NOT NULL DEFAULT 1,
    location VARCHAR(160) NOT NULL DEFAULT 'Central Lab · Shelf A',
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT ck_components_total_qty_nonneg CHECK (total_quantity >= 0),
    CONSTRAINT ck_components_avail_qty_nonneg CHECK (available_quantity >= 0),
    CONSTRAINT fk_components_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    INDEX ix_components_name (component_name),
    INDEX ix_components_category_id (category_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS borrow_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    component_id INT NOT NULL,
    admin_id INT NULL,
    quantity INT NOT NULL DEFAULT 1,
    project VARCHAR(160) NOT NULL DEFAULT 'Student project',
    purpose VARCHAR(255) NOT NULL DEFAULT 'Project development',
    request_status VARCHAR(20) NOT NULL DEFAULT 'Pending',
    requested_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    due_date DATE NULL,
    approved_at DATETIME(6) NULL,
    returned_at DATETIME(6) NULL,
    CONSTRAINT ck_borrow_requests_qty_positive CHECK (quantity >= 1),
    CONSTRAINT fk_borrow_student FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_borrow_component FOREIGN KEY (component_id) REFERENCES components(id) ON DELETE CASCADE,
    CONSTRAINT fk_borrow_admin FOREIGN KEY (admin_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX ix_borrow_requests_status (request_status),
    INDEX ix_borrow_requests_student (student_id),
    INDEX ix_borrow_requests_component (component_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS usage_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    component_id INT NOT NULL,
    borrow_request_id INT NOT NULL UNIQUE,
    borrowed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    returned_at DATETIME(6) NULL,
    CONSTRAINT fk_history_student FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_history_component FOREIGN KEY (component_id) REFERENCES components(id) ON DELETE CASCADE,
    CONSTRAINT fk_history_request FOREIGN KEY (borrow_request_id) REFERENCES borrow_requests(id) ON DELETE CASCADE,
    INDEX ix_usage_history_student (student_id),
    INDEX ix_usage_history_component (component_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(160) NOT NULL,
    detail TEXT NOT NULL,
    unread TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX ix_notifications_user (user_id)
) ENGINE=InnoDB;