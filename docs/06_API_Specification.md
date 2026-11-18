# API Specification

## Document Information

| Field | Value |
|-------|-------|
| Project Name | Assorti |
| Version | 1.0 |
| Base URL | `/api/v1` |
| Status | Planning |
| Last Updated | 2026-07-25 |

---

## Overview

The Assorti backend exposes a RESTful JSON API. All endpoints (except registration, login, and guest content) require authentication via a Bearer JWT token in the `Authorization` header.

### Common Conventions

**Request Headers:**
```
Content-Type: application/json
Authorization: Bearer {access_token}
```

**Pagination (where applicable):**
```
GET /api/v1/clothing-items?page=1&page_size=20
```

**Pagination Response Envelope:**
```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20,
  "total_pages": 0
}
```

**Error Response:**
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message.",
    "details": {}
  }
}
```

**Common HTTP Status Codes:**

| Code | Meaning |
|------|---------|
| 200 | Success |
| 201 | Created |
| 204 | No Content (successful delete) |
| 400 | Bad Request (validation error) |
| 401 | Unauthorized (missing or invalid token) |
| 403 | Forbidden (insufficient permissions) |
| 404 | Not Found |
| 409 | Conflict (duplicate resource) |
| 422 | Unprocessable Entity (Pydantic validation failure) |
| 500 | Internal Server Error |

---

## Authentication Endpoints

### Register User

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/auth/register` |
| **Method** | `POST` |
| **Auth Required** | No |
| **Description** | Create a new user account |

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "securepassword123",
  "display_name": "Elena"
}
```

**Response Body (201):**
```json
{
  "id": "uuid",
  "email": "user@example.com",
  "display_name": "Elena",
  "created_at": "2026-07-25T10:00:00Z"
}
```

---

### Login

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/auth/login` |
| **Method** | `POST` |
| **Auth Required** | No |
| **Description** | Authenticate user and receive JWT tokens |

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "securepassword123"
}
```

**Response Body (200):**
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

---

### Refresh Token

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/auth/refresh` |
| **Method** | `POST` |
| **Auth Required** | No (requires refresh token in body) |
| **Description** | Obtain a new access token using a refresh token |

**Request Body:**
```json
{
  "refresh_token": "eyJ..."
}
```

**Response Body (200):**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

---

### Logout

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/auth/logout` |
| **Method** | `POST` |
| **Auth Required** | Yes |
| **Description** | Invalidate the current access and refresh tokens |

**Request Body:** None

**Response Body (204):** No content

---

## Guest Endpoints

### Get Guest Demo Data

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/guest/demo` |
| **Method** | `GET` |
| **Auth Required** | No |
| **Description** | Return sample closet and outfit data for guest preview |

**Request Body:** None

**Response Body (200):**
```json
{
  "sample_items": [
    {
      "id": "uuid",
      "name": "White Linen Shirt",
      "category": "Tops",
      "color": "white",
      "photo_url": "/assets/demo/shirt.jpg"
    }
  ],
  "sample_outfits": [
    {
      "id": "uuid",
      "name": "Casual Friday",
      "items": ["uuid", "uuid"]
    }
  ],
  "stats": {
    "total_items": 12,
    "total_outfits": 3
  }
}
```

---

## User Profile Endpoints

### Get Current User Profile

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/users/me` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve the authenticated user's profile |

**Request Body:** None

**Response Body (200):**
```json
{
  "id": "uuid",
  "email": "user@example.com",
  "display_name": "Elena",
  "avatar_url": "/uploads/avatars/uuid.jpg",
  "style_preferences": {
    "colors": ["black", "navy", "white"],
    "styles": ["minimal", "classic"],
    "occasions": ["work", "casual"]
  },
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T10:00:00Z"
}
```

---

### Update Current User Profile

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/users/me` |
| **Method** | `PUT` |
| **Auth Required** | Yes |
| **Description** | Update the authenticated user's profile |

**Request Body:**
```json
{
  "display_name": "Elena M.",
  "avatar_url": "/uploads/avatars/new.jpg",
  "style_preferences": {
    "colors": ["black", "gold"],
    "styles": ["elegant"],
    "occasions": ["formal", "work"]
  }
}
```

**Response Body (200):**
```json
{
  "id": "uuid",
  "email": "user@example.com",
  "display_name": "Elena M.",
  "avatar_url": "/uploads/avatars/new.jpg",
  "style_preferences": {
    "colors": ["black", "gold"],
    "styles": ["elegant"],
    "occasions": ["formal", "work"]
  },
  "updated_at": "2026-07-25T12:00:00Z"
}
```

---

### Change Password

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/users/me/password` |
| **Method** | `PUT` |
| **Auth Required** | Yes |
| **Description** | Change the authenticated user's password |

**Request Body:**
```json
{
  "current_password": "oldpassword123",
  "new_password": "newpassword456"
}
```

**Response Body (200):**
```json
{
  "message": "Password updated successfully."
}
```

---

### Delete Account

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/users/me` |
| **Method** | `DELETE` |
| **Auth Required** | Yes |
| **Description** | Permanently delete the authenticated user's account and all associated data |

**Request Body:**
```json
{
  "password": "currentpassword123",
  "confirmation": "DELETE"
}
```

**Response Body (204):** No content

---

## Category Endpoints

### List Categories

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/categories` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve all clothing categories |

**Request Body:** None

**Response Body (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "name": "Tops",
      "slug": "tops",
      "icon": "shirt",
      "sort_order": 1
    },
    {
      "id": "uuid",
      "name": "Bottoms",
      "slug": "bottoms",
      "icon": "pants",
      "sort_order": 2
    }
  ]
}
```

---

## Clothing Item Endpoints

### List Clothing Items

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/clothing-items` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve the authenticated user's clothing items with optional filters |

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| category_id | UUID | Filter by category |
| color | String | Filter by color |
| season | String | Filter by season |
| is_favorite | Boolean | Filter favorites only |
| search | String | Search by name or tags |
| page | Integer | Page number (default: 1) |
| page_size | Integer | Items per page (default: 20, max: 100) |

**Request Body:** None

**Response Body (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "name": "Blue Linen Shirt",
      "category_id": "uuid",
      "category_name": "Tops",
      "color": "blue",
      "season": "summer",
      "brand": "Zara",
      "photo_url": "/uploads/items/uuid.jpg",
      "tags": ["casual", "work"],
      "notes": "Great for summer meetings",
      "is_favorite": true,
      "created_at": "2026-07-25T10:00:00Z",
      "updated_at": "2026-07-25T10:00:00Z"
    }
  ],
  "total": 45,
  "page": 1,
  "page_size": 20,
  "total_pages": 3
}
```

---

### Get Clothing Item

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/clothing-items/{item_id}` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve a single clothing item by ID |

**Request Body:** None

**Response Body (200):**
```json
{
  "id": "uuid",
  "name": "Blue Linen Shirt",
  "category_id": "uuid",
  "category_name": "Tops",
  "color": "blue",
  "season": "summer",
  "brand": "Zara",
  "photo_url": "/uploads/items/uuid.jpg",
  "tags": ["casual", "work"],
  "notes": "Great for summer meetings",
  "is_favorite": true,
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T10:00:00Z"
}
```

---

### Create Clothing Item

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/clothing-items` |
| **Method** | `POST` |
| **Auth Required** | Yes |
| **Description** | Add a new clothing item to the user's closet |

**Request Body:**
```json
{
  "name": "Blue Linen Shirt",
  "category_id": "uuid",
  "color": "blue",
  "season": "summer",
  "brand": "Zara",
  "tags": ["casual", "work"],
  "notes": "Great for summer meetings"
}
```

**Response Body (201):**
```json
{
  "id": "uuid",
  "name": "Blue Linen Shirt",
  "category_id": "uuid",
  "category_name": "Tops",
  "color": "blue",
  "season": "summer",
  "brand": "Zara",
  "photo_url": null,
  "tags": ["casual", "work"],
  "notes": "Great for summer meetings",
  "is_favorite": false,
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T10:00:00Z"
}
```

---

### Update Clothing Item

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/clothing-items/{item_id}` |
| **Method** | `PUT` |
| **Auth Required** | Yes |
| **Description** | Update an existing clothing item |

**Request Body:**
```json
{
  "name": "Blue Linen Shirt (Updated)",
  "color": "navy",
  "tags": ["casual", "work", "summer"]
}
```

**Response Body (200):**
```json
{
  "id": "uuid",
  "name": "Blue Linen Shirt (Updated)",
  "category_id": "uuid",
  "category_name": "Tops",
  "color": "navy",
  "season": "summer",
  "brand": "Zara",
  "photo_url": "/uploads/items/uuid.jpg",
  "tags": ["casual", "work", "summer"],
  "notes": "Great for summer meetings",
  "is_favorite": true,
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T12:00:00Z"
}
```

---

### Delete Clothing Item

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/clothing-items/{item_id}` |
| **Method** | `DELETE` |
| **Auth Required** | Yes |
| **Description** | Delete a clothing item and remove it from associated outfits |

**Request Body:** None

**Response Body (204):** No content

---

### Upload Clothing Item Photo

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/clothing-items/{item_id}/photo` |
| **Method** | `POST` |
| **Auth Required** | Yes |
| **Description** | Upload or replace a photo for a clothing item |
| **Content-Type** | `multipart/form-data` |

**Request Body:**
```
photo: (binary file, max 5 MB, formats: jpg, png, webp)
```

**Response Body (200):**
```json
{
  "id": "uuid",
  "photo_url": "/uploads/items/uuid.jpg"
}
```

---

### Toggle Clothing Item Favorite

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/clothing-items/{item_id}/favorite` |
| **Method** | `POST` |
| **Auth Required** | Yes |
| **Description** | Toggle the favorite status of a clothing item |

**Request Body:** None

**Response Body (200):**
```json
{
  "id": "uuid",
  "is_favorite": true
}
```

---

## Outfit Endpoints

### List Outfits

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/outfits` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve the authenticated user's outfits |

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| is_favorite | Boolean | Filter favorites only |
| occasion | String | Filter by occasion |
| page | Integer | Page number (default: 1) |
| page_size | Integer | Items per page (default: 20) |

**Request Body:** None

**Response Body (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "name": "Monday Office Look",
      "notes": "Clean and professional",
      "occasion": "work",
      "is_favorite": false,
      "item_count": 4,
      "thumbnail_urls": ["/uploads/items/uuid1.jpg", "/uploads/items/uuid2.jpg"],
      "created_at": "2026-07-25T10:00:00Z",
      "updated_at": "2026-07-25T10:00:00Z"
    }
  ],
  "total": 8,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

---

### Get Outfit

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/outfits/{outfit_id}` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve a single outfit with its clothing items |

**Request Body:** None

**Response Body (200):**
```json
{
  "id": "uuid",
  "name": "Monday Office Look",
  "notes": "Clean and professional",
  "occasion": "work",
  "is_favorite": false,
  "items": [
    {
      "id": "uuid",
      "name": "Blue Linen Shirt",
      "category_name": "Tops",
      "photo_url": "/uploads/items/uuid1.jpg",
      "sort_order": 0
    },
    {
      "id": "uuid",
      "name": "Charcoal Trousers",
      "category_name": "Bottoms",
      "photo_url": "/uploads/items/uuid2.jpg",
      "sort_order": 1
    }
  ],
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T10:00:00Z"
}
```

---

### Create Outfit

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/outfits` |
| **Method** | `POST` |
| **Auth Required** | Yes |
| **Description** | Create a new outfit from clothing items |

**Request Body:**
```json
{
  "name": "Monday Office Look",
  "notes": "Clean and professional",
  "occasion": "work",
  "clothing_item_ids": ["uuid1", "uuid2", "uuid3"]
}
```

**Response Body (201):**
```json
{
  "id": "uuid",
  "name": "Monday Office Look",
  "notes": "Clean and professional",
  "occasion": "work",
  "is_favorite": false,
  "items": [
    {
      "id": "uuid1",
      "name": "Blue Linen Shirt",
      "category_name": "Tops",
      "photo_url": "/uploads/items/uuid1.jpg",
      "sort_order": 0
    }
  ],
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T10:00:00Z"
}
```

---

### Update Outfit

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/outfits/{outfit_id}` |
| **Method** | `PUT` |
| **Auth Required** | Yes |
| **Description** | Update outfit metadata and/or item composition |

**Request Body:**
```json
{
  "name": "Updated Office Look",
  "notes": "Added blazer",
  "occasion": "formal",
  "clothing_item_ids": ["uuid1", "uuid2", "uuid3", "uuid4"]
}
```

**Response Body (200):** Same structure as Get Outfit response.

---

### Delete Outfit

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/outfits/{outfit_id}` |
| **Method** | `DELETE` |
| **Auth Required** | Yes |
| **Description** | Delete an outfit (clothing items are not deleted) |

**Request Body:** None

**Response Body (204):** No content

---

### Toggle Outfit Favorite

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/outfits/{outfit_id}/favorite` |
| **Method** | `POST` |
| **Auth Required** | Yes |
| **Description** | Toggle the favorite status of an outfit |

**Request Body:** None

**Response Body (200):**
```json
{
  "id": "uuid",
  "is_favorite": true
}
```

---

## Favorites Endpoints

### List Favorites

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/favorites` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve all favorites for the authenticated user |

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| entity_type | String | Filter by type: "clothing_item" or "outfit" |

**Request Body:** None

**Response Body (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "entity_type": "clothing_item",
      "entity_id": "uuid",
      "entity_name": "Blue Linen Shirt",
      "entity_photo_url": "/uploads/items/uuid.jpg",
      "created_at": "2026-07-25T10:00:00Z"
    },
    {
      "id": "uuid",
      "entity_type": "outfit",
      "entity_id": "uuid",
      "entity_name": "Monday Office Look",
      "entity_photo_url": null,
      "created_at": "2026-07-25T11:00:00Z"
    }
  ],
  "total": 2
}
```

---

## Dashboard Endpoints

### Get Dashboard Stats

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/dashboard` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve aggregate wardrobe statistics and recent activity |

**Request Body:** None

**Response Body (200):**
```json
{
  "stats": {
    "total_items": 45,
    "total_outfits": 8,
    "total_favorites": 12,
    "items_by_category": {
      "Tops": 12,
      "Bottoms": 10,
      "Shoes": 8,
      "Accessories": 15
    }
  },
  "recent_items": [
    {
      "id": "uuid",
      "name": "Blue Linen Shirt",
      "category_name": "Tops",
      "photo_url": "/uploads/items/uuid.jpg",
      "created_at": "2026-07-25T10:00:00Z"
    }
  ],
  "recent_outfits": [
    {
      "id": "uuid",
      "name": "Monday Office Look",
      "item_count": 4,
      "created_at": "2026-07-25T10:00:00Z"
    }
  ]
}
```

---

## Adèle AI Conversation Endpoints

### List Conversations

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/conversations` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve the authenticated user's conversation threads |

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| page | Integer | Page number (default: 1) |
| page_size | Integer | Items per page (default: 20) |

**Request Body:** None

**Response Body (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "title": "What should I wear to a dinner party?",
      "message_count": 6,
      "created_at": "2026-07-25T10:00:00Z",
      "updated_at": "2026-07-25T10:30:00Z"
    }
  ],
  "total": 3,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

---

### Create Conversation

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/conversations` |
| **Method** | `POST` |
| **Auth Required** | Yes |
| **Description** | Start a new conversation thread with Adèle |

**Request Body:**
```json
{
  "title": "Summer wedding outfit ideas"
}
```

**Response Body (201):**
```json
{
  "id": "uuid",
  "title": "Summer wedding outfit ideas",
  "message_count": 0,
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T10:00:00Z"
}
```

---

### Get Conversation with Messages

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/conversations/{conversation_id}` |
| **Method** | `GET` |
| **Auth Required** | Yes |
| **Description** | Retrieve a conversation thread with all its messages |

**Request Body:** None

**Response Body (200):**
```json
{
  "id": "uuid",
  "title": "What should I wear to a dinner party?",
  "messages": [
    {
      "id": "uuid",
      "role": "user",
      "content": "What should I wear to a dinner party this Friday?",
      "created_at": "2026-07-25T10:00:00Z"
    },
    {
      "id": "uuid",
      "role": "assistant",
      "content": "For a dinner party this Friday, I'd suggest pairing your navy blazer with the charcoal trousers...",
      "created_at": "2026-07-25T10:00:05Z"
    }
  ],
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T10:00:05Z"
}
```

---

### Send Message to Adèle

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/conversations/{conversation_id}/messages` |
| **Method** | `POST` |
| **Auth Required** | Yes |
| **Description** | Send a message to Adèle and receive an AI-generated response |

**Request Body:**
```json
{
  "content": "What should I wear to a dinner party this Friday?"
}
```

**Response Body (200):**
```json
{
  "user_message": {
    "id": "uuid",
    "role": "user",
    "content": "What should I wear to a dinner party this Friday?",
    "created_at": "2026-07-25T10:00:00Z"
  },
  "assistant_message": {
    "id": "uuid",
    "role": "assistant",
    "content": "For a dinner party this Friday, I'd suggest pairing your navy blazer with the charcoal trousers and a crisp white shirt. Add your brown leather loafers for a polished yet relaxed look.",
    "created_at": "2026-07-25T10:00:05Z"
  }
}
```

---

### Delete Conversation

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/conversations/{conversation_id}` |
| **Method** | `DELETE` |
| **Auth Required** | Yes |
| **Description** | Delete a conversation thread and all its messages |

**Request Body:** None

**Response Body (204):** No content

---

## Health Check Endpoint

### Health Check

| Field | Value |
|-------|-------|
| **Route** | `/api/v1/health` |
| **Method** | `GET` |
| **Auth Required** | No |
| **Description** | Check backend server and database connectivity |

**Request Body:** None

**Response Body (200):**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "database": "connected"
}
```

---

## Endpoint Summary

| Method | Route | Auth | Description |
|--------|-------|------|-------------|
| POST | `/api/v1/auth/register` | No | Register new user |
| POST | `/api/v1/auth/login` | No | Login |
| POST | `/api/v1/auth/refresh` | No | Refresh access token |
| POST | `/api/v1/auth/logout` | Yes | Logout |
| GET | `/api/v1/guest/demo` | No | Guest demo data |
| GET | `/api/v1/users/me` | Yes | Get profile |
| PUT | `/api/v1/users/me` | Yes | Update profile |
| PUT | `/api/v1/users/me/password` | Yes | Change password |
| DELETE | `/api/v1/users/me` | Yes | Delete account |
| GET | `/api/v1/categories` | Yes | List categories |
| GET | `/api/v1/clothing-items` | Yes | List clothing items |
| GET | `/api/v1/clothing-items/{id}` | Yes | Get clothing item |
| POST | `/api/v1/clothing-items` | Yes | Create clothing item |
| PUT | `/api/v1/clothing-items/{id}` | Yes | Update clothing item |
| DELETE | `/api/v1/clothing-items/{id}` | Yes | Delete clothing item |
| POST | `/api/v1/clothing-items/{id}/photo` | Yes | Upload item photo |
| POST | `/api/v1/clothing-items/{id}/favorite` | Yes | Toggle item favorite |
| GET | `/api/v1/outfits` | Yes | List outfits |
| GET | `/api/v1/outfits/{id}` | Yes | Get outfit |
| POST | `/api/v1/outfits` | Yes | Create outfit |
| PUT | `/api/v1/outfits/{id}` | Yes | Update outfit |
| DELETE | `/api/v1/outfits/{id}` | Yes | Delete outfit |
| POST | `/api/v1/outfits/{id}/favorite` | Yes | Toggle outfit favorite |
| GET | `/api/v1/favorites` | Yes | List favorites |
| GET | `/api/v1/dashboard` | Yes | Dashboard stats |
| GET | `/api/v1/conversations` | Yes | List conversations |
| POST | `/api/v1/conversations` | Yes | Create conversation |
| GET | `/api/v1/conversations/{id}` | Yes | Get conversation |
| POST | `/api/v1/conversations/{id}/messages` | Yes | Send message to Adèle |
| DELETE | `/api/v1/conversations/{id}` | Yes | Delete conversation |
| GET | `/api/v1/health` | No | Health check |

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-07-25 | Assorti Team | Initial API specification |
