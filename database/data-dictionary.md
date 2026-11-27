# 数据字典 结构版本001

自动从实际ORM元数据生成；业务含义、第三范式和约束分工见docs/lab03-database-design.md。

## announcements

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | AUTO_INCREMENT |
| title | VARCHAR(160) | False | False | 调用方赋值 |
| content | TEXT | False | False | 调用方赋值 |
| published | BOOL | False | False | 1 |
| created_at | DATETIME(6) | False | False | utc_now |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| PrimaryKeyConstraint | 数据库自动命名 | id |
| Index | ix_announcements_created_at | created_at |

## schema_versions

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| version | INTEGER | False | True | AUTO_INCREMENT |
| applied_at | DATETIME(6) | False | False | utc_now |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| PrimaryKeyConstraint | 数据库自动命名 | version |

## service_categories

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | AUTO_INCREMENT |
| name | VARCHAR(80) | False | False | 调用方赋值 |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| PrimaryKeyConstraint | 数据库自动命名 | id |
| UniqueConstraint | 数据库自动命名 | name |

## users

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | AUTO_INCREMENT |
| username | VARCHAR(20) | False | False | 调用方赋值 |
| email | VARCHAR(254) | False | False | 调用方赋值 |
| phone | VARCHAR(11) | False | False | 调用方赋值 |
| password_hash | VARCHAR(255) | False | False | 调用方赋值 |
| role | VARCHAR(16) | False | False | user |
| active | BOOL | False | False | 1 |
| created_at | DATETIME(6) | False | False | utc_now |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| CheckConstraint | ck_user_role | role IN ('user','admin') |
| PrimaryKeyConstraint | 数据库自动命名 | id |
| UniqueConstraint | 数据库自动命名 | email |
| UniqueConstraint | 数据库自动命名 | phone |
| UniqueConstraint | 数据库自动命名 | username |

## service_items

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | AUTO_INCREMENT |
| category_id | INTEGER | False | False | service_categories.id |
| name | VARCHAR(100) | False | False | 调用方赋值 |
| description | TEXT | False | False | 空字符串 |
| active | BOOL | False | False | 1 |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| ForeignKeyConstraint | 数据库自动命名 | category_id |
| PrimaryKeyConstraint | 数据库自动命名 | id |
| Index | ix_service_items_category_id | category_id |

## booking_slots

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | AUTO_INCREMENT |
| service_id | INTEGER | False | False | service_items.id |
| starts_at | DATETIME(6) | False | False | 调用方赋值 |
| ends_at | DATETIME(6) | False | False | 调用方赋值 |
| capacity | INTEGER | False | False | 调用方赋值 |
| active | BOOL | False | False | 1 |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| CheckConstraint | ck_slot_capacity | capacity >= 0 |
| CheckConstraint | ck_slot_time_range | starts_at < ends_at |
| ForeignKeyConstraint | 数据库自动命名 | service_id |
| PrimaryKeyConstraint | 数据库自动命名 | id |
| UniqueConstraint | uq_service_slot_time | service_id, starts_at, ends_at |
| Index | ix_slot_service_start | service_id, starts_at |

## booking_records

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | AUTO_INCREMENT |
| user_id | INTEGER | False | False | users.id |
| slot_id | INTEGER | False | False | booking_slots.id |
| status | VARCHAR(16) | False | False | pending |
| contact_name | VARCHAR(255) | False | False | 调用方赋值 |
| contact_phone | VARCHAR(11) | False | False | 调用方赋值 |
| notes | VARCHAR(500) | False | False | 空字符串 |
| request_key | VARCHAR(64) COLLATE ascii_bin | False | False | 调用方赋值 |
| request_hash | VARCHAR(64) COLLATE ascii_bin | False | False | 调用方赋值 |
| active_user_id | INTEGER | True | False | CASE WHEN status IN ('pending','confirmed','completed') THEN user_id ELSE NULL END |
| created_at | DATETIME(6) | False | False | utc_now |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| CheckConstraint | ck_booking_status | status IN ('pending','confirmed','completed','cancelled','rejected') |
| CheckConstraint | ck_request_key_length | CHAR_LENGTH(request_key) BETWEEN 8 AND 64 |
| ForeignKeyConstraint | 数据库自动命名 | user_id |
| ForeignKeyConstraint | 数据库自动命名 | slot_id |
| PrimaryKeyConstraint | 数据库自动命名 | id |
| UniqueConstraint | uq_active_user_slot | slot_id, active_user_id |
| UniqueConstraint | uq_user_request | user_id, request_key |
| Index | ix_booking_slot_status | slot_id, status |
| Index | ix_booking_user_created | user_id, created_at |

## review_invitations

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | AUTO_INCREMENT |
| booking_id | INTEGER | False | False | booking_records.id |
| created_at | DATETIME(6) | False | False | utc_now |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| ForeignKeyConstraint | 数据库自动命名 | booking_id |
| PrimaryKeyConstraint | 数据库自动命名 | id |
| UniqueConstraint | 数据库自动命名 | booking_id |

## reviews

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | AUTO_INCREMENT |
| invitation_id | INTEGER | False | False | review_invitations.id |
| score | INTEGER | False | False | 调用方赋值 |
| content | VARCHAR(500) | False | False | 空字符串 |
| created_at | DATETIME(6) | False | False | utc_now |

| 约束/索引类型 | 名称 | 字段或条件 |
| --- | --- | --- |
| CheckConstraint | ck_review_score | score BETWEEN 1 AND 5 |
| ForeignKeyConstraint | 数据库自动命名 | invitation_id |
| PrimaryKeyConstraint | 数据库自动命名 | id |
| UniqueConstraint | 数据库自动命名 | invitation_id |
