# 数据字典 结构版本001

自动从实际ORM元数据生成；业务含义、第三范式和约束分工见docs/lab03-database-design.md。

## announcements

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| title | VARCHAR(160) | False | False | 应用赋值 |
| content | TEXT | False | False | 应用赋值 |
| published | BOOL | False | False | 1 |
| created_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"], "expression": null}, {"name": "ix_announcements_created_at", "columns": ["created_at"], "unique": false}]`

## schema_versions

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| version | INTEGER | False | True | 应用赋值 |
| applied_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "PrimaryKeyConstraint", "name": null, "columns": ["version"], "expression": null}]`

## service_categories

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| name | VARCHAR(80) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"], "expression": null}, {"type": "UniqueConstraint", "name": null, "columns": ["name"], "expression": null}]`

## users

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| username | VARCHAR(20) | False | False | 应用赋值 |
| email | VARCHAR(254) | False | False | 应用赋值 |
| phone | VARCHAR(11) | False | False | 应用赋值 |
| password_hash | VARCHAR(255) | False | False | 应用赋值 |
| role | VARCHAR(16) | False | False | user |
| active | BOOL | False | False | 1 |
| created_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "CheckConstraint", "name": "ck_user_role", "columns": [], "expression": "role IN ('user','admin')"}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"], "expression": null}, {"type": "UniqueConstraint", "name": null, "columns": ["email"], "expression": null}, {"type": "UniqueConstraint", "name": null, "columns": ["phone"], "expression": null}, {"type": "UniqueConstraint", "name": null, "columns": ["username"], "expression": null}]`

## service_items

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| category_id | INTEGER | False | False | service_categories.id |
| name | VARCHAR(100) | False | False | 应用赋值 |
| description | TEXT | False | False | 应用赋值 |
| active | BOOL | False | False | 1 |

唯一/主外键约束及索引：`[{"type": "ForeignKeyConstraint", "name": null, "columns": ["category_id"], "expression": null}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"], "expression": null}, {"name": "ix_service_items_category_id", "columns": ["category_id"], "unique": false}]`

## booking_slots

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| service_id | INTEGER | False | False | service_items.id |
| starts_at | DATETIME(6) | False | False | 应用赋值 |
| ends_at | DATETIME(6) | False | False | 应用赋值 |
| capacity | INTEGER | False | False | 应用赋值 |
| active | BOOL | False | False | 1 |

唯一/主外键约束及索引：`[{"type": "CheckConstraint", "name": "ck_slot_capacity", "columns": [], "expression": "capacity >= 0"}, {"type": "CheckConstraint", "name": "ck_slot_time_range", "columns": [], "expression": "starts_at < ends_at"}, {"type": "ForeignKeyConstraint", "name": null, "columns": ["service_id"], "expression": null}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"], "expression": null}, {"type": "UniqueConstraint", "name": "uq_service_slot_time", "columns": ["service_id", "starts_at", "ends_at"], "expression": null}, {"name": "ix_slot_service_start", "columns": ["service_id", "starts_at"], "unique": false}]`

## booking_records

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| user_id | INTEGER | False | False | users.id |
| slot_id | INTEGER | False | False | booking_slots.id |
| status | VARCHAR(16) | False | False | pending |
| contact_name | VARCHAR(255) | False | False | 应用赋值 |
| contact_phone | VARCHAR(11) | False | False | 应用赋值 |
| notes | VARCHAR(500) | False | False | 应用赋值 |
| request_key | VARCHAR(64) COLLATE ascii_bin | False | False | 应用赋值 |
| request_hash | VARCHAR(64) COLLATE ascii_bin | False | False | 应用赋值 |
| active_user_id | INTEGER | True | False | CASE WHEN status IN ('pending','confirmed','completed') THEN user_id ELSE NULL END |
| created_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "CheckConstraint", "name": "ck_booking_status", "columns": [], "expression": "status IN ('pending','confirmed','completed','cancelled','rejected')"}, {"type": "CheckConstraint", "name": "ck_request_key_length", "columns": [], "expression": "CHAR_LENGTH(request_key) BETWEEN 8 AND 64"}, {"type": "ForeignKeyConstraint", "name": null, "columns": ["slot_id"], "expression": null}, {"type": "ForeignKeyConstraint", "name": null, "columns": ["user_id"], "expression": null}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"], "expression": null}, {"type": "UniqueConstraint", "name": "uq_active_user_slot", "columns": ["slot_id", "active_user_id"], "expression": null}, {"type": "UniqueConstraint", "name": "uq_user_request", "columns": ["user_id", "request_key"], "expression": null}, {"name": "ix_booking_user_created", "columns": ["user_id", "created_at"], "unique": false}, {"name": "ix_booking_slot_status", "columns": ["slot_id", "status"], "unique": false}]`

## review_invitations

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| booking_id | INTEGER | False | False | booking_records.id |
| created_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "ForeignKeyConstraint", "name": null, "columns": ["booking_id"], "expression": null}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"], "expression": null}, {"type": "UniqueConstraint", "name": null, "columns": ["booking_id"], "expression": null}]`

## reviews

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| invitation_id | INTEGER | False | False | review_invitations.id |
| score | INTEGER | False | False | 应用赋值 |
| content | VARCHAR(500) | False | False | 应用赋值 |
| created_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "CheckConstraint", "name": "ck_review_score", "columns": [], "expression": "score BETWEEN 1 AND 5"}, {"type": "ForeignKeyConstraint", "name": null, "columns": ["invitation_id"], "expression": null}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"], "expression": null}, {"type": "UniqueConstraint", "name": null, "columns": ["invitation_id"], "expression": null}]`
