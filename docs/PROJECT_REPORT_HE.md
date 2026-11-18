# Assorti — דוח פרויקט מפורט (הגשה אקדמית)

| שדה | ערך |
|------|------|
| **שם המוצר** | Assorti (Assorté) |
| **סלוגן** | Style. Organize. Inspire. |
| **גרסה** | MVP 1.0 |
| **מאגר** | [github.com/estisellam/Assorti](https://github.com/estisellam/Assorti.git) |
| **תאריך** | 2026-08-04 |
| **תקן תיעוד** | IEEE 830 (מותאם) + קריטריוני פרויקט אוניברסיטאי |

> מסמך זה מסכם בעברית את מה שמומש בפועל בקוד. במקרה של סתירה בין תיעוד לקוד — **הקוד גובר**.  
> מקורות משלימים באנגלית: [`PROJECT_OVERVIEW.md`](PROJECT_OVERVIEW.md) · [`TECHNOLOGY_GUIDE.md`](TECHNOLOGY_GUIDE.md) · [`ARCHITECTURE_GUIDE.md`](ARCHITECTURE_GUIDE.md) · [`UNIVERSITY_REQUIREMENTS.md`](UNIVERSITY_REQUIREMENTS.md) · [`defense/`](defense/README.md)

---

## תוכן עניינים

1. [מבוא — מה הבעיה ומה הפתרון](#1-מבוא--מה-הבעיה-ומה-הפתרון)
2. [מטרות הפרויקט והיקף](#2-מטרות-הפרויקט-והיקף)
3. [מה מומש בפועל — פיצ'רים](#3-מה-מומש-בפועל--פיצרים)
4. [ארכיטקטורת המערכת](#4-ארכיטקטורת-המערכת)
5. [טכנולוגיות — מה השתמשנו ולמה](#5-טכנולוגיות--מה-השתמשנו-ולמה)
6. [שכבת Desktop — MVP](#6-שכבת-desktop--mvp)
7. [שכבת Backend — MVC + Clean Architecture](#7-שכבת-backend--mvc--clean-architecture)
8. [CQRS](#8-cqrs)
9. [Event Sourcing](#9-event-sourcing)
10. [מסד נתונים](#10-מסד-נתונים)
11. [REST API](#11-rest-api)
12. [מערכת ה-AI — Adèle](#12-מערכת-ה-ai--adèle)
13. [RAG](#13-rag)
14. [אבטחה והזדהות](#14-אבטחה-והזדהות)
15. [בדיקות, CI ופריסה](#15-בדיקות-ci-ופריסה)
16. [מתודולוגיית PIV ותיעוד](#16-מתודולוגיית-piv-ותיעוד)
17. [מיפוי לדרישות המרצה](#17-מיפוי-לדרישות-המרצה)
18. [החלטות תכנון ואתגרים](#18-החלטות-תכנון-ואתגרים)
19. [מגבלות וחוב טכני](#19-מגבלות-וחוב-טכני)
20. [סיכום](#20-סיכום)

---

## 1. מבוא — מה הבעיה ומה הפתרון

### הבעיה

אנשים מחזיקים עשרות עד מאות פריטי לבוש, אך לרוב אין להם **נראות** על מה שיש בארון. תוצאה: החלטות יומיות מלחיצות, שילובים חוזרים, וקניות מיותרות. אפליקציות קיימות נוטות לדחוף קניות או לשלוח נתוני אופנה אישיים ל-LLM בענן — מה שמעלה חשש פרטיות.

### הפתרון

**Assorti** הוא יישום שולחני (Desktop) לניהול ארון בגדים עם עוזרת סטיילינג מבוססת AI בשם **Adèle**. המערכת:

- מאפשרת לקטלג בגדים, ליצור לוקים, לתזמן אירועים ולראות אנליטיקה
- נותנת המלצות **מבוססות על הארון האמיתי של המשתמש**
- מריצה את ה-LLM **מקומית** דרך Ollama — הנתונים לא נשלחים לענן

### ארכיטקטורה ברמת מוצר

מערכת **client–server** בתהליכים נפרדים:

| תהליך | תפקיד |
|--------|--------|
| Desktop (PySide6) | ממשק משתמש בלבד — MVP |
| Backend (FastAPI) | מקור האמת העסקי — REST + לוגיקה |
| Ollama | הסקת LLM ו-embeddings מקומית |
| DB | SQLite בפיתוח / SQL Server בפרודקשן |

**הרצה (נתיב הדגמה):**

```text
Desktop:  PYTHONPATH=desktop python desktop/app.py
Backend:  PYTHONPATH=backend uvicorn app.main:app --host 127.0.0.1 --port 8000
Ollama:   docker compose up -d ollama
```

> `frontend/` (React) קיים במאגר כממשק מקביל — **לא** נתיב המוצר בהגנה. הכניסה האמיתית היא `desktop/app.py`.

---

## 2. מטרות הפרויקט והיקף

| מטרה | סטטוס | הוכחה |
|------|--------|--------|
| אפליקציית Desktop באיכות מוצר | ✅ | 8 מסכים ב-MVP תחת `desktop/modules/` |
| Backend ניתן לתחזוקה | ✅ | MVC + CQRS + DI + Repository |
| עוזרת AI מקומית (Adèle) | ✅ | Ollama + RAG + מנוע לוקים דטרמיניסטי |
| ניהול ארון ולוקים מלא | ✅ | CRUD + תמונות + מועדפים |
| מחזור פיתוח מלא (SDLC) | ✅ | PIV, SRS, בדיקות, CI |
| Event Sourcing | ✅ | ClothingItem + Outfit |
| ניידות DB | ✅ | SQLite ↔ SQL Server |

### מחוץ להיקף (במכוון)

- המלצות מזג אוויר
- לקוח מובייל / Web כנתיב מוצר ראשי
- מעקב תדירות לבישה

---

## 3. מה מומש בפועל — פיצ'רים

### 3.1 הזדהות ופרופיל

| יכולת | איך | קבצים מרכזיים |
|--------|-----|----------------|
| הרשמה | `POST /auth/register` + מסך Register | `api/auth.py`, `modules/auth/` |
| התחברות JWT | Bearer token ב-session | `core/security.py`, `auth_session.py` |
| פרופיל | GET/PUT `/auth/me`, סיסמה, אווטאר | `modules/profile/` |

### 3.2 ניהול ארון (Wardrobe)

- הוספה / עריכה / מחיקה של פריטי לבוש עם תמונות
- קטגוריות מערכת + קטגוריות מותאמות אישית
- סינון, מועדפים, מטא-דאטה אופנה ל-AI
- Desktop: `desktop/modules/wardrobe/`

### 3.3 לוקים (Outfits)

- הרכבת לוק מפריטי הארון
- סינון לפי עונה / אירוע / מועדפים
- שמירת מטא-דאטה שנוצר על ידי Adèle
- Desktop: `desktop/modules/outfits/`

### 3.4 Adèle — עוזרת סטיילינג

- שיחות רב-שלביות עם שמירה ב-DB
- יצירת לוקים מהארון (מנוע דטרמיניסטי)
- עידון לוק ("יותר קז'ואל", "החלף נעליים")
- ניתוח ארון, המלצות קנייה, שאלות סגנון
- Desktop: `desktop/modules/stylist/`

### 3.5 יומן (Calendar)

- אירועים עם קישור אופציונלי ללוק
- Desktop: `desktop/modules/calendar/`

### 3.6 דשבורד ואנליטיקה

- ספירות, התפלגות קטגוריה / עונה / צבע
- גרפים ב-QtCharts
- Desktop: `desktop/modules/dashboard/`

### מדדי פרויקט (מצב נוכחי בקוד)

| מדד | ערך משוער | מיקום |
|------|----------:|--------|
| קבצי Python ב-Backend | ~310 | `backend/app/` |
| קבצי Python ב-Desktop | ~90 | `desktop/` |
| קבצי בדיקה | ~107 | `tests/` |
| נקודות קצה REST | ~40 + health | `app/api/`, `app/ai/routers/` |
| חבילות AI | 21 | `backend/app/ai/` |
| ישויות ORM | 9 | `backend/app/models/` |
| מיגרציות Alembic | 10 (`0001`–`0010`) | `backend/alembic/versions/` |
| מסכי Desktop | 8 | login, register, dashboard, wardrobe, outfits, stylist, calendar, profile |

---

## 4. ארכיטקטורת המערכת

### תרשים זרימה כללי

```text
┌─────────────────────────────────────┐
│ desktop/app.py                      │
│  DesktopApplication                 │
│   AuthSession + ApiClient (httpx)   │
│   Login/Register MVP                │
│   MainWindow + NavigationManager    │
│   modules/*  View–Presenter–Model   │
└───────────────┬─────────────────────┘
                │ HTTP + JWT Bearer
                ▼
┌─────────────────────────────────────┐
│ backend/app/main.py (FastAPI)       │
│  /api/v1/* → CQRS Dispatchers       │
│  services → repositories → models   │
│  Event Store (Clothing / Outfit)    │
│  AdelleService + RAG + Gateway      │
│  StaticFiles /uploads               │
└───────┬─────────────┬───────────────┘
        │             │
        ▼             ▼
   SQLAlchemy      Ollama :11434
   SQLite / Azure    (docker compose)
   + uploads/ על דיסק
```

### זרימת בקשה טיפוסית (כתיבה)

```text
Widget (signal)
  → Presenter
  → ApiClient
  → FastAPI Route
  → CommandDispatcher.execute(Command)
  → CommandHandler
  → Service
  → Repository / EventStore / Gateway
  → Commit
  → Response Schema
  → Presenter מעדכן View
```

**קריאה:** אותו מסלול עם `QueryDispatcher` ו-Queries.

### עקרונות הפרדה

| שכבה | מותר לקרוא ל- | אסור |
|------|----------------|------|
| Controllers (`api/`) | CQRS, Schemas | Repositories ישירות |
| CQRS Handlers | Services בלבד | Repositories / ORM |
| Services | Repositories, Event Store | Controllers |
| Repositories | Models + Session | Services / Controllers |
| Views (Desktop) | הצגה וקלט בלבד | לוגיקה עסקית |

---

## 5. טכנולוגיות — מה השתמשנו ולמה

| שכבה | טכנולוגיה | למה נבחרה |
|------|-----------|-----------|
| Desktop UI | **PySide6** (Qt) | ווידג'טים מקוריים, ביצועים, QSS, QtCharts — בלי Electron |
| גרפים | **QtCharts** | אנליטיקה מקצועית בדשבורד |
| Backend | **FastAPI** | Type hints + Pydantic, OpenAPI אוטומטי, DI מובנה |
| ORM | **SQLAlchemy 2.0** | אותם מודלים ל-SQLite ול-SQL Server |
| מיגרציות | **Alembic** | אבולוציית סכמה מגרסתית |
| ולידציה | **Pydantic v2** | Schemas לבקשות/תגובות |
| Auth | **JWT** (python-jose) + passlib | Stateless bearer |
| AI | **Ollama** (llama3.2) | פרטיות, עלות אפס לטוקן, עבודה מקומית |
| Embeddings | Ollama **nomic-embed-text** | RAG מקומי |
| DB פיתוח | **SQLite** | אפס קונפיגורציה |
| DB פרודקשן | **SQL Server (Somee)** דרך pyodbc | אירוח אוניברסיטאי |
| קונטיינרים | **Docker Compose** | רק שירות Ollama |
| CI | **GitHub Actions** | Ruff + pytest |
| בדיקות | **pytest** | יחידה + אינטגרציה |
| Lint | **Ruff** | איכות קוד ב-CI |

### למה לא טכנולוגיות חלופיות?

| חלופה שנשקלה | למה לא |
|--------------|--------|
| Electron | צריכת זיכרון גבוהה; PySide6 נותן UI מקורי באותה שפת Python כמו ה-Backend |
| Cloud LLM (OpenAI וכו') | פרטיות — נתוני ארון אישיים לא עוזבים את המכונה |
| MongoDB / NoSQL בלבד | יחסים מורכבים (Outfit ↔ Items) ו-ORM דו-דיאלקטי נוחים יותר ב-SQL |
| מנוע לוקים רק מ-LLM | לא ניתן לבדיקה רגרסיה; נבחר מנוע **דטרמיניסטי** |

---

## 6. שכבת Desktop — MVP

### למה MVP?

המרצה דורש הפרדת אחריות ב-UI. ב-**Model–View–Presenter**:

| רכיב | אחריות | דוגמה |
|------|---------|--------|
| **Model** | מצב מקומי, DTOs | `wardrobe/model.py` |
| **View** | רינדור וקלט — **בלי לוגיקה עסקית** | `wardrobe/view.py` |
| **Presenter** | קריאות API, עדכון View | `wardrobe/presenter.py` |

### מבנה תיקיות

```text
desktop/
├── app.py                 # נקודת כניסה אמיתית
├── main_window.py         # Shell + Sidebar
├── core/                  # navigation, session, api_client
├── modules/               # 8 מודולי פיצ'ר
│   ├── auth/
│   ├── dashboard/
│   ├── wardrobe/
│   ├── outfits/
│   ├── stylist/
│   ├── calendar/
│   └── profile/
└── shared/                # widgets, theme, locale
```

### מפת מסכים

| מסלול | מודול | תפקיד |
|-------|--------|--------|
| `login` / `register` | `auth/` | JWT |
| `dashboard` | `dashboard/` | אנליטיקה והשראה |
| `wardrobe` | `wardrobe/` | ניהול בגדים |
| `outfits` | `outfits/` | ניהול לוקים |
| `stylist` | `stylist/` | צ'אט עם Adèle |
| `calendar` | `calendar/` | אירועים |
| `profile` | `profile/` | הגדרות חשבון |

ניווט: `NavigationManager` ב-`desktop/core/navigation.py`.  
Presenters נשמרים ב-`MainWindow._track_presenter` כדי למנוע GC בזמן ש-View עדיין חי.

---

## 7. שכבת Backend — MVC + Clean Architecture

ה-Backend מאורגן כ-**MVC מורחב** עם שכבות נקיות:

```text
api/ (Controllers)
  → cqrs/ (Commands & Queries)
    → services/ (Business logic)
      → repositories/ (Data access)
        → models/ (ORM)
```

| שכבה | נתיב | תפקיד |
|------|------|--------|
| API | `backend/app/api/`, `ai/routers/` | HTTP, Auth guards, Schema binding |
| CQRS | `backend/app/cqrs/` | הפרדת כתיבה/קריאה |
| Services | `backend/app/services/` | לוגיקה עסקית + Event append |
| Repositories | `backend/app/repositories/` | שאילתות SQLAlchemy |
| Models | `backend/app/models/` | 9 ישויות ORM |
| Schemas | `backend/app/schemas/` | DTOs של Pydantic |
| Core | `backend/app/core/` | Security, DI, exceptions |
| Events | `backend/app/events/` | Aggregates, projections, replay |
| AI | `backend/app/ai/` | 21 חבילות — Adèle |

**Dependency Injection:** `backend/app/core/dependencies.py` מחבר את כל השרשרת דרך `Depends()` של FastAPI — מאפשר בדיקות והחלפת רכיבים.

---

## 8. CQRS

### מה זה ולמה?

**Command Query Responsibility Segregation** — הפרדה בין פעולות שמשנות מצב (Commands) לבין פעולות שרק קוראות (Queries).

| יתרון | פירוט |
|--------|--------|
| בהירות | כל endpoint יודע אם הוא כתיבה או קריאה |
| בדיקתיות | Handlers ניתנים למוק; כיסוי ב-`test_api_cqrs_coverage.py` |
| ללא כפילות לוגיקה | Handlers **מפנים** ל-Services קיימים — לא משכפלים עסקים |

### זרימה

```text
Write:  Controller → CommandDispatcher → Handler → Service
Read:   Controller → QueryDispatcher  → Handler → Service / read model
```

### דומיינים מכוסים

Auth · Categories · Clothing · Outfits · Analytics · Calendar · AI Conversations

רישום: `backend/app/cqrs/registration.py`  
חריג: `GET /api/v1/health` (תשתית בלבד)

> **חשוב להגנה:** Controllers **לא** קוראים ל-Services ישירות. CQRS לא משנה את לוגיקת מנוע הלוקים או את `AdelleService`.

---

## 9. Event Sourcing

### מה מומש?

עבור **ClothingItem** ו-**Outfit**, ה-Event Store הוא **מקור האמת**:

| היבט | מימוש |
|------|--------|
| אחסון | טבלת `events` (מודל `Event`) — append-only |
| שירות | `EventStoreService` — טעינה/שמירה של aggregates |
| Aggregates | `clothing_aggregate.py`, `outfit_aggregate.py` |
| Projections | טבלאות `clothing_items` / `outfits` לצורכי API מהיר |
| Concurrency | `version` סדרתי לכל aggregate; כתיבה ישנה נדחית |
| Replay | בניית מצב מחדש מאירועים |

מיגרציות רלוונטיות: `0009_event_store`, `0010_event_store_versioning`.

אירועי Auth נשמרים כ-**soft audit append** (לא ES מלא לכל הדומיינים).

### למה לא ES על הכל?

ES מלא על כל הישויות מגדיל מורכבות. נבחר ES איפה שיש ערך היסטורי/שחזור ברור (בגדים ולוקים), תוך שמירה על projections לקריאות API.

---

## 10. מסד נתונים

### אסטרטגיה כפולה

| סביבה | מנוע | הגדרה |
|--------|------|--------|
| פיתוח | SQLite | `DATABASE_URL=sqlite:///./database/assorti.db` |
| פרודקשן | SQL Server (Somee) | `mssql+pyodbc://...` + ODBC Driver 18 |

זיהוי דיאלקט: `settings.is_sqlite` / `settings.is_sql_server`  
עזרים: `backend/app/database/dialects.py`  
אימות: `scripts/verify_cloud_database.py`

### ישויות (ER בקצרה)

```text
User 1──* ClothingItem
User 1──* Outfit
User 1──* AIConversation 1──* AIMessage
User 1──* CalendarEvent
User 1──* Event (event store)
Category 1──* ClothingItem
Outfit *──* ClothingItem (דרך OutfitItem)
Outfit 0..1──* CalendarEvent
```

**תמונות** נשמרות בתיקיית `uploads/` על דיסק — לא כ-BLOB ב-SQL. המטא-דאטה וה-FK נמצאים ב-DB.

### מיגרציות Alembic (10)

| # | מטרה |
|---|------|
| 0001 | סכמה ראשונית — Users, Categories, Clothing |
| 0002 | שדות מורחבים לפריט |
| 0003 | Outfits + OutfitItems |
| 0004 | Structured payload להודעות AI |
| 0005 | Fashion metadata |
| 0006 | Adèle metadata ללוקים |
| 0007 | Conversation session state |
| 0008 | Calendar events |
| 0009 | Event store |
| 0010 | Versioning ל-Event store |

---

## 11. REST API

כ-~40 נקודות קצה תחת `/api/v1`, עם OpenAPI ב-`/docs`.

| קבוצה | דוגמאות |
|--------|---------|
| Auth | register, login, me, password, avatar |
| Categories | CRUD |
| Clothing | CRUD, images, fashion-metadata, favorite |
| Outfits | CRUD, items, favorite |
| Calendar | CRUD/PATCH |
| Analytics | `GET /wardrobe/analytics` |
| Conversations | CRUD + `POST .../messages` (Adèle) |
| Health | `GET /health` (ללא auth) |

תיעוד מלא: [`API.md`](../API.md), [`docs/06_API_Specification.md`](06_API_Specification.md).

---

## 12. מערכת ה-AI — Adèle

### ארכיטקטורה היברידית

לא הכול LLM. המערכת משלבת כללים + מנוע דטרמיניסטי + LLM:

```text
הודעת משתמש
  → Prompt Safety (הגנה מ-injection)
  → Intent Detector (ניתוב)
       ├─ OUTFIT     → Outfit Engine (דטרמיניסטי) → Fashion Intelligence → הסבר LLM
       ├─ STYLE_QA   → RAG + LLM
       ├─ ANALYSIS   → Wardrobe Advisor + LLM
       └─ …          → pipelines נוספים
  → Response Validator
  → Structured Response → Desktop
```

### למה מנוע לוקים דטרמיניסטי?

| שיקול | הסבר |
|--------|------|
| בדיקתיות | רגרסיה יציבה — אותו ארון + אותה בקשה → אותם מועמדים |
| grounding | הלוק בנוי רק מפריטים שקיימים בארון |
| שליטה | LLM מסביר ומעדן — לא "ממציא" בגדים שלא קיימים |

מנוע: `backend/app/ai/recommendation/engine.py`  
אורקסטרטור: `backend/app/ai/services/adelle_service.py`  
Gateway: `backend/app/ai/gateway/ollama_gateway.py` (ניתן להחלפת ספק LLM)

### Fashion Intelligence

מעריכים מודולריים (צבע, סגנון, אירוע, ורסטיליות, טקסטורה, העדפות, איזון) מדרגים מועמדים לפני בחירה סופית.

### חבילות AI (21)

gateway · services · recommendation · fashion_intelligence · fashion_reasoning · fashion_knowledge · rag · persona · prompts · preference_learning · wardrobe_intelligence · wardrobe_index · intelligence · garment_analysis · security · cache · schemas · routers · style_knowledge · knowledge · (root)

---

## 13. RAG

**Retrieval-Augmented Generation** — שליפת ידע אופנה רלוונטי והזרקתו לפרומפט לפני קריאת ה-LLM.

| רכיב | תפקיד |
|------|--------|
| Embeddings | Ollama `nomic-embed-text` |
| Vector store | קובץ JSON מקומי (ללא DB חיצוני נוסף) |
| Retriever | חיפוש דמיון + הזרקה לפרומפט |

**למה מקומי?** פשטות תשתית + עקביות עם מדיניות הפרטיות.

---

## 14. אבטחה והזדהות

| מנגנון | מימוש |
|--------|--------|
| סיסמאות | Hash (passlib) — לא plaintext |
| Session | JWT Bearer; Desktop שומר ב-`AuthSession` (זיכרון) |
| הרשאות | כל endpoint עסקי דורש משתמש מאומת |
| Prompt injection | `ai/security/prompt_safety.py` — סירוב בטוח |
| כשל AI | הודעות ידידותיות (`graceful_errors`) כש-Ollama לא זמין |
| 401 | `SessionLifecycleManager` מחזיר למסך Login |

---

## 15. בדיקות, CI ופריסה

### בדיקות

| תחום | תיקייה | מה בודקים |
|------|---------|-----------|
| AI | `tests/ai/` | מנוע לוקים, refinement, RAG, gateway, safety |
| CQRS | `tests/cqrs/` | Dispatchers + כיסוי API |
| Events | `tests/events/` | ES, versioning, projections |
| Desktop | `tests/desktop/` | מודולים, גרפים, פילטרים |
| Services / DB | `tests/services/`, `tests/database/` | לוגיקה + dual DB |

### CI

GitHub Actions: Ruff + pytest על push/PR (`.github/workflows/ci.yml`).

### פריסה

| רכיב | איך רץ |
|------|---------|
| Ollama | `docker compose up -d ollama` בלבד |
| Backend | מקומית עם uvicorn (או לפי `DEPLOYMENT.md`) |
| Desktop | `python desktop/app.py` |
| DB פרודקשן | Somee SQL Server + מיגרציות Alembic |

תיעוד: [`DEPLOYMENT.md`](../DEPLOYMENT.md).

---

## 16. מתודולוגיית PIV ותיעוד

הפרויקט תועד לפי **Prompt–Implement–Validate**:

| שלב | תוצרים |
|------|---------|
| Prompt / Requirements | PRD, SRS (IEEE 830 מותאם) |
| Implement | קוד + Architecture Review |
| Validate | Testing Strategy, Validation, Iteration Log |

תיקייה: `docs/PIV/`  
מדריך הגנה יום לפני: `docs/defense/` (PART_A → PART_E).

---

## 17. מיפוי לדרישות המרצה

סיכום מתוך [`UNIVERSITY_REQUIREMENTS.md`](UNIVERSITY_REQUIREMENTS.md):

| קטגוריה | סטטוס |
|---------|--------|
| פיצ'רים פונקציונליים | 14 ✅, 1 ⚠️ (Guest mode חלקי), 3 מחוץ להיקף |
| דפוסי ארכיטקטורה | MVP, MVC, CQRS, Repository, Service, Gateway, DI, Event Store — **הכול מומש** |
| דרישות לא-פונקציונליות | Type hints, SOLID, פרטיות AI מקומית, dual DB, CI, Docker, logging |
| תיעוד | Overview, Technology, Architecture, SRS, API, DB, ERD, Tests, Deployment |

### דפוסים שהמרצה מצפה לראות — ומה להגיד בקצרה

| דפוס | משפט הגנה |
|------|-----------|
| **MVP** | "ה-View רק מציג; ה-Presenter מדבר עם ה-API; אין SQL ב-UI." |
| **MVC** | "Controllers ב-api/, Models ב-models/, לוגיקה ב-services/." |
| **CQRS** | "כל כתיבה Command, כל קריאה Query; Handlers מפנים ל-Services." |
| **Repository** | "גישה ל-DB רק דרך repositories — שירותים לא כותבים SQL ישיר." |
| **Gateway** | "Ollama מאחורי ממשק — אפשר להחליף ספק LLM בלי לשבור את Adèle." |
| **DI** | "FastAPI Depends מחבר הכל — קל לבדיקות." |
| **Event Sourcing** | "ל-Clothing ו-Outfit האירועים הם מקור האמת; הטבלאות הן projections." |
| **RAG** | "שולפים ידע אופנה מקומי לפני הפרומפט — תשובות מבוססות ידע, לא רק זיכרון המודל." |

---

## 18. החלטות תכנון ואתגרים

| # | אתגר | החלטה | למה |
|---|------|--------|-----|
| 1 | איכות יצירת לוקים | מנוע דטרמיניסטי + LLM להסבר | ניתן לבדיקה + grounded בארון |
| 2 | פרטיות AI | Ollama מקומי | אין שליחה לענן |
| 3 | עומק CQRS | כיסוי כל הדומיינים העסקיים | משמעת ארכיטקטונית מלאה |
| 4 | עומק ES | Clothing + Outfit בלבד | ערך מקסימלי מול מורכבות |
| 5 | מסגרת Desktop | PySide6 | מקורי + QtCharts |
| 6 | DB | SQLite + SQL Server | פיתוח קל + אירוח Somee |
| 7 | פורמט תשובת AI | Structured payload | כרטיסי לוק, ולידציה |
| 8 | עידון לוק | State machine | שומר הקשר בין תורות |
| 9 | אחסון RAG | JSON מקומי | בלי תשתית נוספת |
| 10 | אסטרטגיית בדיקות | שכבות (unit + integration) | CI מהיר + רגרסיה על נתיבים קריטיים |

### אילוץ קריטי (לשנן)

> CQRS מנתב קריאה/כתיבה. Event Sourcing מחזיק מצב Clothing/Outfit.  
> **אף אחד מהם לא משנה** את לוגיקת מנוע הלוקים או את צינור `AdelleService`.

---

## 19. מגבלות וחוב טכני (כנות בהגנה)

| חוב | סיכון | כיוון עתידי |
|------|--------|-------------|
| `desktop/app/main.py` stub | בלבול לגבי נקודת כניסה | למחוק או להשלים; הכניסה האמיתית היא `app.py` |
| `frontend/` במקביל | שאלות היקף | להבהיר: אופציונלי, לא מוצר ההגנה |
| `AdelleService` גדול מאוד | תחזוקה קשה | לפצל ל-use-case services |
| Session רק בזיכרון | אין remember-me מאובטח | Keychain בעתיד אם יידרש |
| Guest mode חלקי | אין תצוגה אנונימית | מחוץ ל-MVP הנוכחי |

---

## 20. סיכום

Assorti מדגים מחזור פיתוח תוכנה מלא: דרישות, ארכיטקטורה שכבתית, דפוסי תכנון (MVP, MVC, CQRS, Repository, Gateway, DI, Event Sourcing), AI מקומי עם RAG ומנוע דטרמיניסטי, מסד נתונים כפול, בדיקות רגרסיה ו-CI.

**משפט אחד להגנה:**

> "Assorti הוא יישום Desktop ב-PySide6 עם Backend ב-FastAPI: ה-UI ב-MVP בלי לוגיקה עסקית, ה-API עובר CQRS ל-Services ול-Repositories, Clothing ו-Outfit מנוהלים ב-Event Sourcing, ו-Adèle רצה מקומית על Ollama עם מנוע לוקים דטרמיניסטי ו-RAG."

---

## נספח א — מבנה מאגר (תמצית)

```text
Assorti/
├── desktop/           # מוצר Desktop (MVP)
├── backend/app/       # FastAPI
├── backend/alembic/   # מיגרציות 0001–0010
├── database/          # SQLite מקומי
├── uploads/           # תמונות בגדים ואווטארים
├── tests/             # pytest
├── scripts/           # מיגרציה/אימות cloud, benchmarks
├── docs/              # מפרט + דוח זה + מדריך הגנה
├── frontend/          # React אופציונלי (לא נתיב הדגמה)
├── docker-compose.yml # Ollama בלבד
└── *.md               # ARCHITECTURE, API, DATABASE, CQRS, EVENT_SOURCING…
```

## נספח ב — מסמכים קשורים

| מסמך | תוכן |
|------|------|
| [`UNIVERSITY_REQUIREMENTS.md`](UNIVERSITY_REQUIREMENTS.md) | צ'קליסט דרישות מול מימוש |
| [`FINAL_PROJECT_DOCUMENTATION.md`](FINAL_PROJECT_DOCUMENTATION.md) | תיעוד סופי מורחב (EN) |
| [`PROJECT_PRESENTATION.md`](PROJECT_PRESENTATION.md) | מתווה מצגת 15–20 דק' |
| [`defense/README.md`](defense/README.md) | מדריך לימוד להגנה |
| [`03_SRS.md`](03_SRS.md) | מפרט דרישות |
| [`05_Database_Design.md`](05_Database_Design.md) / [`11_ERD.md`](11_ERD.md) | DB + ERD |
| [`CQRS.md`](../CQRS.md) / [`EVENT_SOURCING.md`](../EVENT_SOURCING.md) | פירוט דפוסים |

---

## היסטוריית גרסאות

| גרסה | תאריך | שינוי |
|------|--------|--------|
| 1.0 | 2026-08-04 | דוח עברי מאוחד לפי דרישות אקדמיות / הגנה |
