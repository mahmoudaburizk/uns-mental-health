| Endpoint | n | Mean (ms) | p95 (ms) | Max (ms) |
|---|---|---|---|---|
| `GET /api/auth/me` | 50 | 2 | 2 | 2 |
| `GET /api/exercises` | 50 | 2 | 2 | 3 |
| `GET /api/me/exercises` | 50 | 2 | 3 | 3 |
| `GET /api/mood?days=30` | 50 | 2 | 3 | 4 |
| `GET /api/progress?days=30` | 50 | 3 | 3 | 5 |
| `GET /api/posts` | 50 | 2 | 4 | 5 |
| `GET /api/sessions` | 50 | 2 | 2 | 2 |
| `GET /api/users/me/flags` | 50 | 2 | 2 | 4 |

Worst p95: 4 ms -> PASS (target <= 2000 ms)
