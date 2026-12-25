# Database Schema — Krikbuzz Live

Managed via **SQLAlchemy 2.0 ORM** and **Alembic migrations** (`backend/migrations/versions/0001_initial_schema.py`). Works with PostgreSQL 16 (production) and SQLite 3 (WAL mode, zero-dependency local fallback).

## Tables

### `users`
| Column | Type | Constraints |
|---|---|---|
| id | Integer | PK, autoincrement, indexed |
| name | String(100) | NOT NULL |
| email | String(255) | UNIQUE, NOT NULL, indexed |
| password_hash | String(255) | NOT NULL (bcrypt) |
| role | String(20) | NOT NULL, default `'fan'`, indexed |
| created_at | DateTime(tz) | NOT NULL |

### `matches`
| Column | Type | Constraints |
|---|---|---|
| id | String(64) | PK, indexed (e.g., `'demo'`) |
| team_a / team_b | String(100) | NOT NULL |
| team_a_short / team_b_short | String(8) | NOT NULL |
| status | String(32) | NOT NULL, default `'live'`, indexed |
| current_innings | Integer | NOT NULL, default `1` |
| current_cycle | Integer | NOT NULL, default `1` (supports continuous looping while keeping `seq` monotonic) |
| overs_limit | Integer | NOT NULL, default `20` |
| venue | String(150) | NOT NULL |
| created_at | DateTime(tz) | NOT NULL |

### `balls`
| Column | Type | Constraints |
|---|---|---|
| id | Integer | PK, autoincrement |
| match_id | String(64) | FK `matches.id` ON DELETE CASCADE, indexed |
| cycle | Integer | NOT NULL, default `1` |
| seq | Integer | NOT NULL, indexed |
| innings | Integer | NOT NULL |
| over_number | Integer | NOT NULL (0-based) |
| ball_number | Integer | NOT NULL (1..6 for legal balls) |
| runs / extras / total_runs | Integer | NOT NULL |
| wicket | Boolean | NOT NULL, default `false` |
| delivery_type | String(24) | `legal`, `wide`, `no_ball`, `bye`, `leg_bye` |
| striker / non_striker / bowler | String(100) | NOT NULL |
| batsman_out / wicket_type | String | NULLABLE |
| commentary | Text | NOT NULL |
| timestamp | DateTime(tz) | NOT NULL |

Unique constraint: `(match_id, seq)` (`uq_balls_match_seq`).
Indexes: `ix_balls_match_seq`, `ix_balls_match_cycle_innings_over`.

### `predictions`
| Column | Type | Constraints |
|---|---|---|
| id | Integer | PK, autoincrement |
| user_id | Integer | FK `users.id` ON DELETE CASCADE, indexed |
| match_id | String(64) | FK `matches.id` ON DELETE CASCADE, indexed |
| cycle | Integer | NOT NULL, default `1` |
| innings | Integer | NOT NULL |
| over_number | Integer | NOT NULL |
| bucket | String(16) | `'0-5'`, `'6-10'`, `'11+'` |
| points | Integer | NULLABLE (`0`, `3`, or `10`) |
| actual_runs | Integer | NULLABLE |
| actual_bucket | String(16) | NULLABLE |
| status | String(20) | `'pending'`, `'locked'`, `'settled'` |
| created_at | DateTime(tz) | NOT NULL |

Unique constraint: `(user_id, match_id, cycle, innings, over_number)` (`uq_predictions_user_match_cycle_over`).
*(Note: Including `cycle` allows the continuously looping demo match to accept predictions in fresh match cycles while strictly enforcing one prediction per user per match per innings per over within every cycle.)*

### `chat_messages`
| Column | Type | Constraints |
|---|---|---|
| id | Integer | PK, autoincrement |
| user_id | Integer | FK `users.id` ON DELETE CASCADE, indexed |
| match_id | String(64) | FK `matches.id` ON DELETE CASCADE, indexed |
| text | Text | NOT NULL |
| moderation_status | String(24) | NOT NULL, default `'approved'`, indexed |
| created_at | DateTime(tz) | NOT NULL |

Index: `ix_chat_match_created`.
*(Rejected messages are never saved to `chat_messages` and never broadcast.)*
