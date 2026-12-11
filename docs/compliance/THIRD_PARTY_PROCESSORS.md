# Third-party processors / SDKs

Current **code** inventory (not a vendor contract review).

**Mobile runtime (`mobile/package.json`):** Expo, React Native, React Navigation, i18next, expo-image, expo-image-picker, expo-secure-store, expo-font, expo-localization, expo-status-bar. Scripts set `EXPO_NO_TELEMETRY=1`. No Sentry/Firebase/Analytics/Ads.

**Backend (`requirements.txt` / pyproject):** FastAPI, SQLAlchemy, bcrypt, python-jose, httpx, Pillow, pillow-heif, uvicorn. No Sentry/Datadog.

**AI:** Local Ollama (`llama3.2`, `qwen3-vl:2b-instruct`, embeddings model in settings). Data stays on the configured `OLLAMA_BASE_URL` (default loopback). Remote vision/fashion URLs exist but providers raise not-configured.

**Weather:** the backend calls Open-Meteo (geocoding + forecast, no API key). Only the profile city name is sent, from the server (the user's IP is not shared). Added with the home-screen weather card.

**If a future SDK or cloud host is added:** update this file, Privacy Policy, Apple/Google forms, and AI_DATA_FLOW.md in the same change. Silent addition of analytics/tracking is forbidden by product policy here.
