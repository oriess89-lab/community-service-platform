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

唯一/主外键约束及索引：`[{"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"]}, {"name": "ix_announcements_created_at", "columns": ["created_at"], "unique": false}]`

## schema_versions

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| version | INTEGER | False | True | 应用赋值 |
| applied_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "PrimaryKeyConstraint", "name": null, "columns": ["version"]}]`

## service_categories

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| name | VARCHAR(80) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "UniqueConstraint", "name": null, "columns": ["name"]}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"]}]`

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

唯一/主外键约束及索引：`[{"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"]}, {"type": "UniqueConstraint", "name": null, "columns": ["email"]}, {"type": "UniqueConstraint", "name": null, "columns": ["username"]}, {"type": "UniqueConstraint", "name": null, "columns": ["phone"]}, "CheckConstraint(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFAC690>, name='ck_user_role', table=Table('users', MetaData(), Column('id', Integer(), table=<users>, primary_key=True, nullable=False), Column('username', String(length=20), table=<users>, nullable=False), Column('email', String(length=254), table=<users>, nullable=False), Column('phone', String(length=11), table=<users>, nullable=False), Column('password_hash', String(length=255), table=<users>, nullable=False), Column('role', String(length=16), table=<users>, nullable=False, default=ScalarElementColumnDefault('user'), server_default=DefaultClause('user', for_update=False)), Column('active', Boolean(), table=<users>, nullable=False, default=ScalarElementColumnDefault(True), server_default=DefaultClause(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CF7FF50>, for_update=False)), Column('created_at', DATETIME(fsp=6), table=<users>, nullable=False, default=CallableColumnDefault(<function utc_now at 0x000001EC7CF8AFC0>)), schema=None))"]`

## service_items

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| category_id | INTEGER | False | False | service_categories.id |
| name | VARCHAR(100) | False | False | 应用赋值 |
| description | TEXT | False | False | 应用赋值 |
| active | BOOL | False | False | 1 |

唯一/主外键约束及索引：`[{"type": "ForeignKeyConstraint", "name": null, "columns": ["category_id"]}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"]}, {"name": "ix_service_items_category_id", "columns": ["category_id"], "unique": false}]`

## booking_slots

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| service_id | INTEGER | False | False | service_items.id |
| starts_at | DATETIME(6) | False | False | 应用赋值 |
| ends_at | DATETIME(6) | False | False | 应用赋值 |
| capacity | INTEGER | False | False | 应用赋值 |
| active | BOOL | False | False | 1 |

唯一/主外键约束及索引：`["CheckConstraint(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFD5090>, name='ck_slot_capacity', table=Table('booking_slots', MetaData(), Column('id', Integer(), table=<booking_slots>, primary_key=True, nullable=False), Column('service_id', Integer(), ForeignKey('service_items.id'), table=<booking_slots>, nullable=False), Column('starts_at', DATETIME(fsp=6), table=<booking_slots>, nullable=False), Column('ends_at', DATETIME(fsp=6), table=<booking_slots>, nullable=False), Column('capacity', Integer(), table=<booking_slots>, nullable=False), Column('active', Boolean(), table=<booking_slots>, nullable=False, default=ScalarElementColumnDefault(True), server_default=DefaultClause(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFD4990>, for_update=False)), schema=None))", {"type": "ForeignKeyConstraint", "name": null, "columns": ["service_id"]}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"]}, {"type": "UniqueConstraint", "name": "uq_service_slot_time", "columns": ["service_id", "starts_at", "ends_at"]}, "CheckConstraint(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFD5050>, name='ck_slot_time_range', table=Table('booking_slots', MetaData(), Column('id', Integer(), table=<booking_slots>, primary_key=True, nullable=False), Column('service_id', Integer(), ForeignKey('service_items.id'), table=<booking_slots>, nullable=False), Column('starts_at', DATETIME(fsp=6), table=<booking_slots>, nullable=False), Column('ends_at', DATETIME(fsp=6), table=<booking_slots>, nullable=False), Column('capacity', Integer(), table=<booking_slots>, nullable=False), Column('active', Boolean(), table=<booking_slots>, nullable=False, default=ScalarElementColumnDefault(True), server_default=DefaultClause(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFD4990>, for_update=False)), schema=None))", {"name": "ix_slot_service_start", "columns": ["service_id", "starts_at"], "unique": false}]`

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

唯一/主外键约束及索引：`["CheckConstraint(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFE1650>, name='ck_booking_status', table=Table('booking_records', MetaData(), Column('id', Integer(), table=<booking_records>, primary_key=True, nullable=False), Column('user_id', Integer(), ForeignKey('users.id'), table=<booking_records>, nullable=False), Column('slot_id', Integer(), ForeignKey('booking_slots.id'), table=<booking_records>, nullable=False), Column('status', String(length=16), table=<booking_records>, nullable=False, default=ScalarElementColumnDefault('pending'), server_default=DefaultClause('pending', for_update=False)), Column('contact_name', String(length=255), table=<booking_records>, nullable=False), Column('contact_phone', String(length=11), table=<booking_records>, nullable=False), Column('notes', String(length=500), table=<booking_records>, nullable=False, default=ScalarElementColumnDefault(''), server_default=DefaultClause('', for_update=False)), Column('request_key', String(length=64, collation='ascii_bin'), table=<booking_records>, nullable=False), Column('request_hash', String(length=64, collation='ascii_bin'), table=<booking_records>, nullable=False), Column('active_user_id', Integer(), table=<booking_records>, server_default=Computed(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFE0890>, persisted=True)), Column('created_at', DATETIME(fsp=6), table=<booking_records>, nullable=False, default=CallableColumnDefault(<function utc_now at 0x000001EC7CFDC9A0>)), schema=None))", {"type": "UniqueConstraint", "name": "uq_active_user_slot", "columns": ["slot_id", "active_user_id"]}, {"type": "ForeignKeyConstraint", "name": null, "columns": ["user_id"]}, {"type": "ForeignKeyConstraint", "name": null, "columns": ["slot_id"]}, "CheckConstraint(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFE1490>, name='ck_request_key_length', table=Table('booking_records', MetaData(), Column('id', Integer(), table=<booking_records>, primary_key=True, nullable=False), Column('user_id', Integer(), ForeignKey('users.id'), table=<booking_records>, nullable=False), Column('slot_id', Integer(), ForeignKey('booking_slots.id'), table=<booking_records>, nullable=False), Column('status', String(length=16), table=<booking_records>, nullable=False, default=ScalarElementColumnDefault('pending'), server_default=DefaultClause('pending', for_update=False)), Column('contact_name', String(length=255), table=<booking_records>, nullable=False), Column('contact_phone', String(length=11), table=<booking_records>, nullable=False), Column('notes', String(length=500), table=<booking_records>, nullable=False, default=ScalarElementColumnDefault(''), server_default=DefaultClause('', for_update=False)), Column('request_key', String(length=64, collation='ascii_bin'), table=<booking_records>, nullable=False), Column('request_hash', String(length=64, collation='ascii_bin'), table=<booking_records>, nullable=False), Column('active_user_id', Integer(), table=<booking_records>, server_default=Computed(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7CFE0890>, persisted=True)), Column('created_at', DATETIME(fsp=6), table=<booking_records>, nullable=False, default=CallableColumnDefault(<function utc_now at 0x000001EC7CFDC9A0>)), schema=None))", {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"]}, {"type": "UniqueConstraint", "name": "uq_user_request", "columns": ["user_id", "request_key"]}, {"name": "ix_booking_slot_status", "columns": ["slot_id", "status"], "unique": false}, {"name": "ix_booking_user_created", "columns": ["user_id", "created_at"], "unique": false}]`

## review_invitations

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| booking_id | INTEGER | False | False | booking_records.id |
| created_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "UniqueConstraint", "name": null, "columns": ["booking_id"]}, {"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"]}, {"type": "ForeignKeyConstraint", "name": null, "columns": ["booking_id"]}]`

## reviews

| 字段 | MySQL类型 | 可空 | 主键 | 外键/生成表达式/默认值 |
| --- | --- | --- | --- | --- |
| id | INTEGER | False | True | 应用赋值 |
| invitation_id | INTEGER | False | False | review_invitations.id |
| score | INTEGER | False | False | 应用赋值 |
| content | VARCHAR(500) | False | False | 应用赋值 |
| created_at | DATETIME(6) | False | False | 应用赋值 |

唯一/主外键约束及索引：`[{"type": "PrimaryKeyConstraint", "name": null, "columns": ["id"]}, {"type": "ForeignKeyConstraint", "name": null, "columns": ["invitation_id"]}, {"type": "UniqueConstraint", "name": null, "columns": ["invitation_id"]}, "CheckConstraint(<sqlalchemy.sql.elements.TextClause object at 0x000001EC7D003B50>, name='ck_review_score', table=Table('reviews', MetaData(), Column('id', Integer(), table=<reviews>, primary_key=True, nullable=False), Column('invitation_id', Integer(), ForeignKey('review_invitations.id'), table=<reviews>, nullable=False), Column('score', Integer(), table=<reviews>, nullable=False), Column('content', String(length=500), table=<reviews>, nullable=False, default=ScalarElementColumnDefault(''), server_default=DefaultClause('', for_update=False)), Column('created_at', DATETIME(fsp=6), table=<reviews>, nullable=False, default=CallableColumnDefault(<function utc_now at 0x000001EC7CFDFC40>)), schema=None))"]`
