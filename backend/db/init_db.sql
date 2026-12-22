-- MySQL (XAMPP) Initialization Script for Smart University Assistant
-- Execute via XAMPP Shell or MySQL CLI:
--   C:\xampp\mysql\bin\mysql.exe -u root < backend/db/init_db.sql

CREATE DATABASE IF NOT EXISTS `smart_university`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `smart_university`;

-- 1. Users Table (Students & Administrators)
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `full_name` VARCHAR(120) NOT NULL,
    `email` VARCHAR(255) NOT NULL,
    `student_id` VARCHAR(50) NULL,
    `department` VARCHAR(120) NULL,
    `semester` VARCHAR(50) NULL,
    `role` VARCHAR(20) NOT NULL DEFAULT 'student',
    `hashed_password` VARCHAR(255) NOT NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_users_email` (`email`),
    UNIQUE KEY `uq_users_student_id` (`student_id`),
    KEY `ix_users_role` (`role`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Documents Table
CREATE TABLE IF NOT EXISTS `documents` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `title` VARCHAR(255) NOT NULL,
    `filename` VARCHAR(255) NOT NULL,
    `stored_filename` VARCHAR(255) NOT NULL,
    `file_path` VARCHAR(500) NOT NULL,
    `file_type` VARCHAR(20) NOT NULL,
    `file_size` INT NOT NULL,
    `category` VARCHAR(100) NOT NULL DEFAULT 'General',
    `description` TEXT NULL,
    `page_count` INT NOT NULL DEFAULT 0,
    `chunk_count` INT NOT NULL DEFAULT 0,
    `status` VARCHAR(30) NOT NULL DEFAULT 'pending',
    `error_message` TEXT NULL,
    `uploaded_by` INT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_documents_stored_filename` (`stored_filename`),
    KEY `ix_documents_status` (`status`),
    CONSTRAINT `fk_documents_uploaded_by`
        FOREIGN KEY (`uploaded_by`) REFERENCES `users` (`id`)
        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Document Chunks Table
CREATE TABLE IF NOT EXISTS `document_chunks` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `document_id` INT NOT NULL,
    `chunk_index` INT NOT NULL,
    `vector_id` VARCHAR(120) NOT NULL,
    `page_number` INT NULL,
    `content` LONGTEXT NOT NULL,
    `char_count` INT NOT NULL,
    `embedding_model` VARCHAR(120) NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_document_chunks_vector_id` (`vector_id`),
    KEY `ix_document_chunks_document_id` (`document_id`),
    CONSTRAINT `fk_document_chunks_document_id`
        FOREIGN KEY (`document_id`) REFERENCES `documents` (`id`)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Conversations Table
CREATE TABLE IF NOT EXISTS `conversations` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `user_id` INT NOT NULL,
    `title` VARCHAR(255) NOT NULL DEFAULT 'New Conversation',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_conversations_user_id` (`user_id`),
    CONSTRAINT `fk_conversations_user_id`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Messages Table
CREATE TABLE IF NOT EXISTS `messages` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `conversation_id` INT NOT NULL,
    `role` VARCHAR(20) NOT NULL,
    `content` LONGTEXT NOT NULL,
    `sources_json` LONGTEXT NULL,
    `grounded` TINYINT(1) NOT NULL DEFAULT 1,
    `model_used` VARCHAR(100) NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_messages_conversation_id` (`conversation_id`),
    CONSTRAINT `fk_messages_conversation_id`
        FOREIGN KEY (`conversation_id`) REFERENCES `conversations` (`id`)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
