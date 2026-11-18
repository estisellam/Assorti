# CQRS — Command Query Responsibility Segregation

Assorté organizes the FastAPI application with **MVC controllers + full CQRS**. Every business write goes through a **Command**; every business read goes through a **Query**. Controllers never call services directly.

Handlers still **delegate** to the existing Service Layer. Repositories, DTOs, routes, desktop UI, and the AI pipeline are unchanged.

---

## Structure

```text
backend/app/cqrs/
├── base.py
├── registration.py          # Registers all commands/queries on dispatchers
├── commands/
│   ├── auth.py
│   ├── category.py
│   ├── clothing.py
│   ├── outfit.py
│   ├── calendar.py
│   └── conversation.py
├── queries/
│   ├── auth.py
│   ├── category.py
│   ├── clothing.py
│   ├── outfit.py
│   ├── analytics.py
│   ├── calendar.py
│   └── conversation.py
├── handlers/                # One handler per command/query; delegates to services
└── dispatchers/
    ├── command_dispatcher.py
    └── query_dispatcher.py
```

---

## Request Flow

```mermaid
sequenceDiagram
    participant C as Controller (API Router)
    participant D as CQRS Dispatcher
    participant H as Handler
    participant S as Service
    participant R as Repository

    C->>C: Validate request (Pydantic / params)
    C->>D: execute(Command or Query)
    D->>H: route by type
    H->>S: delegate (no duplicated logic)
    S->>R: persist / load
    R-->>S: entity
    S-->>H: response DTO
    H-->>D: result
    D-->>C: result
```

---

## Commands (Write Path)

| Domain | Commands |
|--------|----------|
| Auth | `RegisterUserCommand`, `LoginUserCommand`, `ChangePasswordCommand`, `UpdateProfileCommand`, `UploadAvatarCommand`, `DeleteAvatarCommand` |
| Categories | `CreateCategoryCommand`, `UpdateCategoryCommand`, `DeleteCategoryCommand` |
| Clothing | `CreateClothingCommand`, `UpdateClothingCommand`, `DeleteClothingCommand`, `ToggleFavoriteCommand`, `UploadClothingImageCommand`, `UpdateClothingFashionMetadataCommand`, `ReanalyzeClothingCommand` |
| Outfits | `CreateOutfitCommand`, `UpdateOutfitCommand`, `DeleteOutfitCommand`, `ToggleFavoriteOutfitCommand`, `AddOutfitItemCommand`, `RemoveOutfitItemCommand` |
| Calendar | `CreateCalendarEventCommand`, `UpdateCalendarEventCommand`, `DeleteCalendarEventCommand` |
| AI | `CreateConversationCommand`, `RenameConversationCommand`, `DeleteConversationCommand`, `SendMessageCommand` |

`SendMessageCommand` delegates to `AdelleService` — the AI pipeline itself is not rewritten.

---

## Queries (Read Path)

| Domain | Queries |
|--------|---------|
| Auth | `GetCurrentUserQuery` (`GetUserProfileQuery` alias) |
| Categories | `GetCategoriesQuery`, `GetCategoryQuery` |
| Clothing | `GetWardrobeQuery`, `GetClothingQuery`, `SearchClothingQuery` |
| Outfits | `GetOutfitsQuery`, `GetOutfitQuery`, `GetOutfitItemsQuery` |
| Analytics | `GetDashboardAnalyticsQuery` (`GetWardrobeAnalyticsQuery` alias) |
| Calendar | `GetCalendarEventsQuery`, `GetCalendarEventQuery` |
| AI | `ListConversationsQuery`, `GetConversationQuery` |

---

## Dispatchers & Registration

- `CommandDispatcher.register(command_type, handler)` / `execute(command)`
- `QueryDispatcher.register(query_type, handler)` / `execute(query)`
- `build_command_dispatcher(...)` / `build_query_dispatcher(...)` in `registration.py` register every domain
- Wired via `get_command_dispatcher` / `get_query_dispatcher` in `dependencies.py`

---

## Validation

1. FastAPI + Pydantic validate HTTP payloads and path/query params in the controller.
2. The controller builds an immutable command/query dataclass.
3. The dispatcher routes by concrete type to a single handler.
4. The handler calls the domain service (business rules, Event Sourcing for clothing/outfits, etc.).
5. Response schemas are returned unchanged to the desktop client.

---

## Exempt Endpoints

| Endpoint | Reason |
|----------|--------|
| `GET /api/v1/health` | Infrastructure health probe — not a domain read/write |
| OpenAPI `/docs`, `/redoc` | Framework documentation |

JWT resolution (`get_current_user`) remains an auth dependency, not a CQRS query; profile reads use `GetCurrentUserQuery`.

---

## Tests

- `tests/cqrs/test_cqrs_dispatchers.py` — command/query delegation
- `tests/cqrs/test_api_cqrs_coverage.py` — every business route uses a dispatcher; API modules do not inject services
