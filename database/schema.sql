-- LIFEKEY schema (DDL). PostgreSQL-compatible types are used by the app; this dump is from SQLite for reference.
-- Authoritative schema: run `alembic upgrade head`.

CREATE INDEX ix_abdm_consents_patient_id ON abdm_consents (patient_id)

CREATE INDEX ix_access_tokens_patient_id ON access_tokens (patient_id)

CREATE UNIQUE INDEX ix_access_tokens_token ON access_tokens (token)

CREATE INDEX ix_ai_conversations_patient_id ON ai_conversations (patient_id)

CREATE INDEX ix_ai_messages_conversation_id ON ai_messages (conversation_id)

CREATE INDEX ix_allergies_patient_id ON allergies (patient_id)

CREATE INDEX ix_appointments_patient_id ON appointments (patient_id)

CREATE INDEX ix_audit_events_action ON audit_events (action)

CREATE INDEX ix_audit_events_actor_user_id ON audit_events (actor_user_id)

CREATE INDEX ix_audit_events_created_at ON audit_events (created_at)

CREATE INDEX ix_audit_events_patient_id ON audit_events (patient_id)

CREATE INDEX ix_audit_patient_time ON audit_events (patient_id, created_at)

CREATE INDEX ix_care_tasks_patient_id ON care_tasks (patient_id)

CREATE INDEX ix_caregiver_relationships_patient_id ON caregiver_relationships (patient_id)

CREATE INDEX ix_conflict_resolutions_conflict_id ON conflict_resolutions (conflict_id)

CREATE INDEX ix_conflicts_patient_id ON conflicts (patient_id)

CREATE INDEX ix_consent_records_patient_id ON consent_records (patient_id)

CREATE INDEX ix_consultation_summaries_consultation_id ON consultation_summaries (consultation_id)

CREATE INDEX ix_consultation_summaries_patient_id ON consultation_summaries (patient_id)

CREATE INDEX ix_consultation_transcripts_consultation_id ON consultation_transcripts (consultation_id)

CREATE INDEX ix_consultations_consultation_date ON consultations (consultation_date)

CREATE INDEX ix_consultations_patient_id ON consultations (patient_id)

CREATE INDEX ix_context_briefs_patient_id ON context_briefs (patient_id)

CREATE INDEX ix_emergency_access_sessions_patient_id ON emergency_access_sessions (patient_id)

CREATE UNIQUE INDEX ix_emergency_access_sessions_token ON emergency_access_sessions (token)

CREATE INDEX ix_extracted_facts_document_id ON extracted_facts (document_id)

CREATE INDEX ix_extracted_facts_patient_id ON extracted_facts (patient_id)

CREATE INDEX ix_family_relationships_patient_id ON family_relationships (patient_id)

CREATE INDEX ix_kg_lookup ON knowledge_graph_edges (patient_id, source_type, source_id)

CREATE INDEX ix_knowledge_graph_edges_patient_id ON knowledge_graph_edges (patient_id)

CREATE INDEX ix_laboratory_results_patient_id ON laboratory_results (patient_id)

CREATE INDEX ix_laboratory_results_result_date ON laboratory_results (result_date)

CREATE INDEX ix_laboratory_tests_patient_id ON laboratory_tests (patient_id)

CREATE INDEX ix_medical_conditions_patient_id ON medical_conditions (patient_id)

CREATE INDEX ix_medical_documents_patient_id ON medical_documents (patient_id)

CREATE INDEX ix_medical_documents_sha256 ON medical_documents (sha256)

CREATE INDEX ix_medical_episodes_patient_id ON medical_episodes (patient_id)

CREATE INDEX ix_medical_events_event_date ON medical_events (event_date)

CREATE INDEX ix_medical_events_event_type ON medical_events (event_type)

CREATE INDEX ix_medical_events_patient_id ON medical_events (patient_id)

CREATE INDEX ix_medications_patient_id ON medications (patient_id)

CREATE INDEX ix_notifications_user_id ON notifications (user_id)

CREATE UNIQUE INDEX ix_patient_profiles_patient_code ON patient_profiles (patient_code)

CREATE INDEX ix_permissions_consent_id ON permissions (consent_id)

CREATE INDEX ix_prescriptions_patient_id ON prescriptions (patient_id)

CREATE INDEX ix_provenance_patient_id ON provenance (patient_id)

CREATE INDEX ix_qr_identities_patient_id ON qr_identities (patient_id)

CREATE UNIQUE INDEX ix_qr_identities_token ON qr_identities (token)

CREATE INDEX ix_refresh_tokens_token_hash ON refresh_tokens (token_hash)

CREATE INDEX ix_refresh_tokens_user_id ON refresh_tokens (user_id)

CREATE INDEX ix_translations_transcript_id ON translations (transcript_id)

CREATE UNIQUE INDEX ix_users_email ON users (email)

CREATE INDEX ix_users_role ON users (role)

CREATE TABLE abdm_consents (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	abha_id VARCHAR(64) NOT NULL, 
	consent_id VARCHAR(128) NOT NULL, 
	purpose VARCHAR(255) NOT NULL, 
	hi_types JSON NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	expires_at DATETIME, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE access_tokens (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	token VARCHAR(128) NOT NULL, 
	kind VARCHAR(32) NOT NULL, 
	scope JSON NOT NULL, 
	record_ids JSON NOT NULL, 
	purpose VARCHAR(255) NOT NULL, 
	created_by VARCHAR(32), 
	expires_at DATETIME, 
	revoked BOOLEAN NOT NULL, 
	revoked_at DATETIME, 
	use_count INTEGER NOT NULL, 
	max_uses INTEGER, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE ai_conversations (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	user_id VARCHAR(32) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

CREATE TABLE ai_messages (
	id VARCHAR(32) NOT NULL, 
	conversation_id VARCHAR(32) NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	content TEXT NOT NULL, 
	citations JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(conversation_id) REFERENCES ai_conversations (id)
)

CREATE TABLE allergies (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	allergen VARCHAR(255) NOT NULL, 
	reaction VARCHAR(255) NOT NULL, 
	severity VARCHAR(32) NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	source_document_id VARCHAR(32), 
	provenance_id VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(source_document_id) REFERENCES medical_documents (id)
)

CREATE TABLE appointments (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	appointment_date DATETIME, 
	location VARCHAR(255) NOT NULL, 
	provider VARCHAR(255) NOT NULL, 
	notes TEXT NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	created_by VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE audit_events (
	id VARCHAR(32) NOT NULL, 
	actor_user_id VARCHAR(32), 
	actor_role VARCHAR(32) NOT NULL, 
	actor_name VARCHAR(255) NOT NULL, 
	action VARCHAR(64) NOT NULL, 
	resource_type VARCHAR(64) NOT NULL, 
	resource_id VARCHAR(32), 
	patient_id VARCHAR(32), 
	ip_address VARCHAR(64) NOT NULL, 
	user_agent VARCHAR(255) NOT NULL, 
	success BOOLEAN NOT NULL, 
	event_metadata JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
)

CREATE TABLE care_tasks (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	description TEXT DEFAULT '' NOT NULL, 
	due_date DATE, 
	status VARCHAR(16) DEFAULT 'open' NOT NULL, 
	created_by VARCHAR(32), 
	assigned_to VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(assigned_to) REFERENCES users (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE caregiver_relationships (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	member_user_id VARCHAR(32), 
	invited_email VARCHAR(255) NOT NULL, 
	relationship_type VARCHAR(64) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	consent_id VARCHAR(32), 
	invited_at DATETIME NOT NULL, 
	accepted_at DATETIME, 
	revoked_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(consent_id) REFERENCES consent_records (id), 
	FOREIGN KEY(member_user_id) REFERENCES users (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE conflict_resolutions (
	id VARCHAR(32) NOT NULL, 
	conflict_id VARCHAR(32) NOT NULL, 
	resolution_type VARCHAR(32) NOT NULL, 
	resolution_note TEXT NOT NULL, 
	chosen_value JSON, 
	preserved_original JSON, 
	resolved_by VARCHAR(32), 
	resolved_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(conflict_id) REFERENCES conflicts (id), 
	FOREIGN KEY(resolved_by) REFERENCES users (id)
)

CREATE TABLE conflicts (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	conflict_type VARCHAR(48) NOT NULL, 
	description TEXT NOT NULL, 
	severity VARCHAR(16) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	source_a_type VARCHAR(64) NOT NULL, 
	source_a_id VARCHAR(32), 
	source_a_snapshot JSON NOT NULL, 
	source_a_document_id VARCHAR(32), 
	source_a_date DATE, 
	source_a_confidence FLOAT, 
	source_b_type VARCHAR(64) NOT NULL, 
	source_b_id VARCHAR(32), 
	source_b_snapshot JSON NOT NULL, 
	source_b_document_id VARCHAR(32), 
	source_b_date DATE, 
	source_b_confidence FLOAT, 
	detected_at DATETIME NOT NULL, 
	detected_by VARCHAR(32) NOT NULL, 
	requires_review BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE consent_records (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	grantee_user_id VARCHAR(32), 
	grantee_role VARCHAR(32) NOT NULL, 
	scope JSON NOT NULL, 
	record_ids JSON NOT NULL, 
	purpose VARCHAR(255) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	granted_at DATETIME NOT NULL, 
	expires_at DATETIME, 
	revoked_at DATETIME, 
	created_by VARCHAR(32), 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(grantee_user_id) REFERENCES users (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE consultation_summaries (
	id VARCHAR(32) NOT NULL, 
	consultation_id VARCHAR(32), 
	patient_id VARCHAR(32) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	structured JSON NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	generated_by VARCHAR(32) NOT NULL, 
	reviewed_by VARCHAR(32), 
	confirmed_at DATETIME, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(consultation_id) REFERENCES consultations (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(reviewed_by) REFERENCES users (id)
)

CREATE TABLE consultation_transcripts (
	id VARCHAR(32) NOT NULL, 
	consultation_id VARCHAR(32) NOT NULL, 
	turn_index INTEGER NOT NULL, 
	speaker VARCHAR(32) NOT NULL, 
	original_language VARCHAR(16) NOT NULL, 
	original_text TEXT NOT NULL, 
	timestamp DATETIME NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(consultation_id) REFERENCES consultations (id)
)

CREATE TABLE "consultations" (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	doctor_id VARCHAR(32), 
	doctor_name VARCHAR(255) NOT NULL, 
	hospital VARCHAR(255) NOT NULL, 
	consultation_date DATE, 
	reason TEXT NOT NULL, 
	notes TEXT NOT NULL, 
	language VARCHAR(16) NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	created_by VARCHAR(32), 
	provenance_id VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	location_id VARCHAR(32), 
	PRIMARY KEY (id), 
	CONSTRAINT fk_consultations_location FOREIGN KEY(location_id) REFERENCES locations (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(doctor_id) REFERENCES users (id)
)

CREATE TABLE context_briefs (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	created_by VARCHAR(32), 
	title VARCHAR(255) NOT NULL, 
	content JSON NOT NULL, 
	share_selection JSON NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE doctor_profiles (
	id VARCHAR(32) NOT NULL, 
	user_id VARCHAR(32) NOT NULL, 
	license_number VARCHAR(128) NOT NULL, 
	specialization VARCHAR(128) NOT NULL, 
	hospital VARCHAR(255) NOT NULL, 
	department VARCHAR(128) NOT NULL, 
	verified BOOLEAN NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	UNIQUE (user_id)
)

CREATE TABLE emergency_access_sessions (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	qr_identity_id VARCHAR(32), 
	professional_user_id VARCHAR(32), 
	professional_name VARCHAR(255) NOT NULL, 
	token VARCHAR(128) NOT NULL, 
	reason TEXT NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	scope JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	expires_at DATETIME NOT NULL, 
	revoked_at DATETIME, 
	notified_patient BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(professional_user_id) REFERENCES users (id), 
	FOREIGN KEY(qr_identity_id) REFERENCES qr_identities (id)
)

CREATE TABLE extracted_facts (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	document_id VARCHAR(32) NOT NULL, 
	fact_type VARCHAR(64) NOT NULL, 
	field_name VARCHAR(128) NOT NULL, 
	value JSON NOT NULL, 
	raw_value TEXT NOT NULL, 
	confidence FLOAT NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	evidence_location VARCHAR(255) NOT NULL, 
	page INTEGER, 
	original_text TEXT NOT NULL, 
	verified_by VARCHAR(32), 
	verified_at DATETIME, 
	correction JSON, 
	provenance_id VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(document_id) REFERENCES medical_documents (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(verified_by) REFERENCES users (id)
)

CREATE TABLE family_relationships (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	member_user_id VARCHAR(32), 
	invited_email VARCHAR(255) NOT NULL, 
	relationship_type VARCHAR(64) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	consent_id VARCHAR(32), 
	invited_at DATETIME NOT NULL, 
	accepted_at DATETIME, 
	revoked_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(consent_id) REFERENCES consent_records (id), 
	FOREIGN KEY(member_user_id) REFERENCES users (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE integration_configs (
	id VARCHAR(32) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	provider VARCHAR(64) NOT NULL, 
	enabled BOOLEAN NOT NULL, 
	sandbox BOOLEAN NOT NULL, 
	config JSON NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

CREATE TABLE knowledge_graph_edges (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	source_type VARCHAR(64) NOT NULL, 
	source_id VARCHAR(32) NOT NULL, 
	target_type VARCHAR(64) NOT NULL, 
	target_id VARCHAR(32) NOT NULL, 
	relationship VARCHAR(64) NOT NULL, 
	evidence TEXT NOT NULL, 
	confidence FLOAT NOT NULL, 
	ai_inferred BOOLEAN NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	source_date DATE, 
	source_document_id VARCHAR(32), 
	provenance_id VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE "laboratory_results" (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	test_id VARCHAR(32), 
	test_name VARCHAR(255) NOT NULL, 
	value VARCHAR(128) NOT NULL, 
	value_numeric FLOAT, 
	unit VARCHAR(64) NOT NULL, 
	reference_range_low FLOAT, 
	reference_range_high FLOAT, 
	reference_range_text VARCHAR(128) NOT NULL, 
	flag VARCHAR(16) NOT NULL, 
	result_date DATE, 
	verification_status VARCHAR(32) NOT NULL, 
	source_document_id VARCHAR(32), 
	provenance_id VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	location_id VARCHAR(32), 
	PRIMARY KEY (id), 
	CONSTRAINT fk_laboratory_results_location FOREIGN KEY(location_id) REFERENCES locations (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(source_document_id) REFERENCES medical_documents (id), 
	FOREIGN KEY(test_id) REFERENCES laboratory_tests (id)
)

CREATE TABLE laboratory_tests (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	category VARCHAR(128) NOT NULL, 
	source_document_id VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(source_document_id) REFERENCES medical_documents (id)
)

CREATE TABLE locations (
	id VARCHAR(32) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	type VARCHAR(32) DEFAULT 'hospital' NOT NULL, 
	address VARCHAR(512) DEFAULT '' NOT NULL, 
	city VARCHAR(128) DEFAULT '' NOT NULL, 
	country VARCHAR(128) DEFAULT '' NOT NULL, 
	phone VARCHAR(32) DEFAULT '' NOT NULL, 
	geo_lat FLOAT, 
	geo_lon FLOAT, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
)

CREATE TABLE medical_conditions (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	onset_date DATE, 
	resolved_date DATE, 
	verification_status VARCHAR(32) NOT NULL, 
	source_document_id VARCHAR(32), 
	provenance_id VARCHAR(32), 
	notes TEXT NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(source_document_id) REFERENCES medical_documents (id)
)

CREATE TABLE medical_documents (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	uploaded_by VARCHAR(32), 
	title VARCHAR(512) NOT NULL, 
	doc_type VARCHAR(32) NOT NULL, 
	original_filename VARCHAR(512) NOT NULL, 
	stored_path VARCHAR(1024) NOT NULL, 
	mime_type VARCHAR(128) NOT NULL, 
	size_bytes INTEGER NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	source VARCHAR(64) NOT NULL, 
	source_label VARCHAR(255) NOT NULL, 
	document_date DATE, 
	page_count INTEGER NOT NULL, 
	ocr_status VARCHAR(32) NOT NULL, 
	ocr_engine VARCHAR(32) NOT NULL, 
	ocr_text TEXT NOT NULL, 
	ocr_confidence FLOAT NOT NULL, 
	classification_confidence FLOAT NOT NULL, 
	extraction_confidence FLOAT NOT NULL, 
	processing_status VARCHAR(32) NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	is_duplicate BOOLEAN NOT NULL, 
	duplicate_of_id VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(uploaded_by) REFERENCES users (id)
)

CREATE TABLE medical_episodes (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	description TEXT NOT NULL, 
	start_date DATE, 
	end_date DATE, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE "medical_events" (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	event_type VARCHAR(32) NOT NULL, 
	title VARCHAR(512) NOT NULL, 
	description TEXT NOT NULL, 
	event_date DATE, 
	end_date DATE, 
	provider VARCHAR(255) NOT NULL, 
	hospital VARCHAR(255) NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	source_type VARCHAR(32) NOT NULL, 
	source_document_id VARCHAR(32), 
	created_by VARCHAR(32), 
	provenance_id VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	location_id VARCHAR(32), 
	PRIMARY KEY (id), 
	CONSTRAINT fk_medical_events_location FOREIGN KEY(location_id) REFERENCES locations (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(source_document_id) REFERENCES medical_documents (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE medical_identities (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	identity_code VARCHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	UNIQUE (identity_code), 
	UNIQUE (patient_id)
)

CREATE TABLE medications (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	generic_name VARCHAR(255) NOT NULL, 
	dosage VARCHAR(128) NOT NULL, 
	frequency VARCHAR(128) NOT NULL, 
	route VARCHAR(64) NOT NULL, 
	start_date DATE, 
	end_date DATE, 
	status VARCHAR(32) NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	source_document_id VARCHAR(32), 
	provenance_id VARCHAR(32), 
	notes TEXT NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(source_document_id) REFERENCES medical_documents (id)
)

CREATE TABLE notifications (
	id VARCHAR(32) NOT NULL, 
	user_id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32), 
	type VARCHAR(48) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	body TEXT NOT NULL, 
	link VARCHAR(512) NOT NULL, 
	is_read BOOLEAN NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

CREATE TABLE patient_profiles (
	id VARCHAR(32) NOT NULL, 
	user_id VARCHAR(32) NOT NULL, 
	patient_code VARCHAR(32) NOT NULL, 
	first_name VARCHAR(128) NOT NULL, 
	last_name VARCHAR(128) NOT NULL, 
	date_of_birth DATE, 
	gender VARCHAR(32) NOT NULL, 
	blood_group VARCHAR(8) NOT NULL, 
	blood_group_verified BOOLEAN NOT NULL, 
	phone VARCHAR(32) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	address VARCHAR(512) NOT NULL, 
	city VARCHAR(128) NOT NULL, 
	country VARCHAR(128) NOT NULL, 
	emergency_contact_name VARCHAR(255) NOT NULL, 
	emergency_contact_phone VARCHAR(32) NOT NULL, 
	emergency_contact_relation VARCHAR(64) NOT NULL, 
	preferred_language VARCHAR(16) NOT NULL, 
	preferences JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	UNIQUE (user_id)
)

CREATE TABLE permissions (
	id VARCHAR(32) NOT NULL, 
	consent_id VARCHAR(32) NOT NULL, 
	resource_type VARCHAR(64) NOT NULL, 
	resource_id VARCHAR(32), 
	permission VARCHAR(32) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(consent_id) REFERENCES consent_records (id)
)

CREATE TABLE prescriptions (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	medication_id VARCHAR(32), 
	doctor_id VARCHAR(32), 
	doctor_name VARCHAR(255) NOT NULL, 
	hospital VARCHAR(255) NOT NULL, 
	prescribed_date DATE, 
	medication_name VARCHAR(255) NOT NULL, 
	dosage VARCHAR(128) NOT NULL, 
	frequency VARCHAR(128) NOT NULL, 
	duration VARCHAR(128) NOT NULL, 
	instructions TEXT NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	source_document_id VARCHAR(32), 
	provenance_id VARCHAR(32), 
	created_by VARCHAR(32), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(doctor_id) REFERENCES users (id), 
	FOREIGN KEY(medication_id) REFERENCES medications (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(source_document_id) REFERENCES medical_documents (id)
)

CREATE TABLE provenance (
	id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	source_type VARCHAR(64) NOT NULL, 
	source_name VARCHAR(512) NOT NULL, 
	source_document_id VARCHAR(32), 
	source_date DATE, 
	extracted_at DATETIME, 
	added_at DATETIME NOT NULL, 
	supplied_by VARCHAR(32), 
	supplied_by_label VARCHAR(255) NOT NULL, 
	verified_by VARCHAR(32), 
	verification_status VARCHAR(32) NOT NULL, 
	confidence FLOAT NOT NULL, 
	evidence_location VARCHAR(255) NOT NULL, 
	original_text TEXT NOT NULL, 
	label VARCHAR(48) NOT NULL, 
	related_event_ids JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id), 
	FOREIGN KEY(source_document_id) REFERENCES medical_documents (id), 
	FOREIGN KEY(supplied_by) REFERENCES users (id), 
	FOREIGN KEY(verified_by) REFERENCES users (id)
)

CREATE TABLE qr_identities (
	id VARCHAR(32) NOT NULL, 
	identity_id VARCHAR(32) NOT NULL, 
	patient_id VARCHAR(32) NOT NULL, 
	token VARCHAR(128) NOT NULL, 
	kind VARCHAR(32) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	created_at DATETIME NOT NULL, 
	expires_at DATETIME, 
	revoked_at DATETIME, 
	regenerated_from_id VARCHAR(32), 
	PRIMARY KEY (id), 
	FOREIGN KEY(identity_id) REFERENCES medical_identities (id), 
	FOREIGN KEY(patient_id) REFERENCES patient_profiles (id)
)

CREATE TABLE refresh_tokens (
	id VARCHAR(32) NOT NULL, 
	user_id VARCHAR(32) NOT NULL, 
	token_hash VARCHAR(128) NOT NULL, 
	issued_at DATETIME NOT NULL, 
	expires_at DATETIME NOT NULL, 
	revoked_at DATETIME, 
	replaced_by_id VARCHAR(32), 
	ip_address VARCHAR(64) DEFAULT '' NOT NULL, 
	user_agent VARCHAR(255) DEFAULT '' NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	UNIQUE (token_hash)
)

CREATE TABLE roles (
	id VARCHAR(32) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	description TEXT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

CREATE TABLE translations (
	id VARCHAR(32) NOT NULL, 
	transcript_id VARCHAR(32) NOT NULL, 
	target_language VARCHAR(16) NOT NULL, 
	translated_text TEXT NOT NULL, 
	provider VARCHAR(32) NOT NULL, 
	confidence FLOAT NOT NULL, 
	uncertain BOOLEAN NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(transcript_id) REFERENCES consultation_transcripts (id)
)

CREATE TABLE users (
	id VARCHAR(32) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	hashed_password VARCHAR(255) NOT NULL, 
	full_name VARCHAR(255) NOT NULL, 
	role VARCHAR(32) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	preferred_language VARCHAR(16) NOT NULL, 
	timezone VARCHAR(64) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
)
