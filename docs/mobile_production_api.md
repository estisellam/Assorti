# Mobile production API URL

Development (`__DEV__`) may use `http://127.0.0.1:8000/api/v1` (iOS simulator) or `http://10.0.2.2:8000/api/v1` (Android emulator).

A store / EAS **production** build must set **one** of:

- `EXPO_PUBLIC_API_URL`
- `expo.extra.apiUrl` in the release app config

Requirements:

- Non-empty
- Not `localhost`, `127.0.0.1`, or `10.0.2.2`
- `https://` only

Do not invent a backend hostname here. The release pipeline supplies the real API origin. If it is missing, `getApiBaseUrl()` throws before the app talks to a silent loopback default.

The Expo Go / Metro debug gear is Expo tooling. Assorti does not ship an in-app debug FAB; production standalone builds do not show that Expo control.
