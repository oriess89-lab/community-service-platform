-- Schema v001 generated from ORM metadata. Run only in an explicitly selected existing database.

-- No DROP, CREATE DATABASE, account changes, or global settings.

CREATE TABLE announcements (
	id INTEGER NOT NULL AUTO_INCREMENT,
	title VARCHAR(160) NOT NULL,
	content TEXT NOT NULL,
	published BOOL NOT NULL DEFAULT 1,
	created_at DATETIME(6) NOT NULL,
	PRIMARY KEY (id)
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE INDEX ix_announcements_created_at ON announcements (created_at);

CREATE TABLE schema_versions (
	version INTEGER NOT NULL AUTO_INCREMENT,
	applied_at DATETIME(6) NOT NULL,
	PRIMARY KEY (version)
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE service_categories (
	id INTEGER NOT NULL AUTO_INCREMENT,
	name VARCHAR(80) NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (name)
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT,
	username VARCHAR(20) NOT NULL,
	email VARCHAR(254) NOT NULL,
	phone VARCHAR(11) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	`role` VARCHAR(16) NOT NULL DEFAULT 'user',
	active BOOL NOT NULL DEFAULT 1,
	created_at DATETIME(6) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT ck_user_role CHECK (role IN ('user','admin')),
	UNIQUE (username),
	UNIQUE (email),
	UNIQUE (phone)
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE service_items (
	id INTEGER NOT NULL AUTO_INCREMENT,
	category_id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	description TEXT NOT NULL,
	active BOOL NOT NULL DEFAULT 1,
	PRIMARY KEY (id),
	FOREIGN KEY(category_id) REFERENCES service_categories (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE INDEX ix_service_items_category_id ON service_items (category_id);

CREATE TABLE booking_slots (
	id INTEGER NOT NULL AUTO_INCREMENT,
	service_id INTEGER NOT NULL,
	starts_at DATETIME(6) NOT NULL,
	ends_at DATETIME(6) NOT NULL,
	capacity INTEGER NOT NULL,
	active BOOL NOT NULL DEFAULT 1,
	PRIMARY KEY (id),
	CONSTRAINT ck_slot_capacity CHECK (capacity >= 0),
	CONSTRAINT ck_slot_time_range CHECK (starts_at < ends_at),
	CONSTRAINT uq_service_slot_time UNIQUE (service_id, starts_at, ends_at),
	FOREIGN KEY(service_id) REFERENCES service_items (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE INDEX ix_slot_service_start ON booking_slots (service_id, starts_at);

CREATE TABLE booking_records (
	id INTEGER NOT NULL AUTO_INCREMENT,
	user_id INTEGER NOT NULL,
	slot_id INTEGER NOT NULL,
	status VARCHAR(16) NOT NULL DEFAULT 'pending',
	contact_name VARCHAR(255) NOT NULL,
	contact_phone VARCHAR(11) NOT NULL,
	notes VARCHAR(500) NOT NULL DEFAULT '',
	request_key VARCHAR(64) COLLATE ascii_bin NOT NULL,
	request_hash VARCHAR(64) COLLATE ascii_bin NOT NULL,
	active_user_id INTEGER GENERATED ALWAYS AS (CASE WHEN status IN ('pending','confirmed','completed') THEN user_id ELSE NULL END) STORED,
	created_at DATETIME(6) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT ck_booking_status CHECK (status IN ('pending','confirmed','completed','cancelled','rejected')),
	CONSTRAINT ck_request_key_length CHECK (CHAR_LENGTH(request_key) BETWEEN 8 AND 64),
	CONSTRAINT uq_user_request UNIQUE (user_id, request_key),
	CONSTRAINT uq_active_user_slot UNIQUE (slot_id, active_user_id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE RESTRICT,
	FOREIGN KEY(slot_id) REFERENCES booking_slots (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE INDEX ix_booking_slot_status ON booking_records (slot_id, status);

CREATE INDEX ix_booking_user_created ON booking_records (user_id, created_at);

CREATE TABLE review_invitations (
	id INTEGER NOT NULL AUTO_INCREMENT,
	booking_id INTEGER NOT NULL,
	created_at DATETIME(6) NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (booking_id),
	FOREIGN KEY(booking_id) REFERENCES booking_records (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE reviews (
	id INTEGER NOT NULL AUTO_INCREMENT,
	invitation_id INTEGER NOT NULL,
	score INTEGER NOT NULL,
	content VARCHAR(500) NOT NULL DEFAULT '',
	created_at DATETIME(6) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT ck_review_score CHECK (score BETWEEN 1 AND 5),
	UNIQUE (invitation_id),
	FOREIGN KEY(invitation_id) REFERENCES review_invitations (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

INSERT INTO schema_versions (version, applied_at) VALUES (1, UTC_TIMESTAMP(6));
