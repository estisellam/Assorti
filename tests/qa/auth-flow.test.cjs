/* Executes auth TypeScript and form handlers with synthetic platform boundaries. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('../../mobile/node_modules/typescript');
const translations = require('../../mobile/src/locales/en.json');
const t = key => key.split('.').reduce((value, part) => value?.[part], translations) ?? key;
const i18n = { __esModule: true, default: { language: 'en', t } };
function load(file, stubs, globals = {}) {
  const source = fs.readFileSync(path.resolve(__dirname, '../../mobile/src', file), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText;
  const module = { exports: {} };
  vm.runInNewContext(code, { module, exports: module.exports, require(name) {
    if (Object.hasOwn(stubs, name)) return stubs[name];
    throw new Error(`Unmocked import: ${name}`);
  }, Error, setTimeout, clearTimeout, AbortController, URLSearchParams, console, ...globals });
  return module.exports;
}
function api(fetch, extra = {}) {
  return load('api/client.ts', {
    'react-native': { Platform: { OS: 'web' } }, '../locales/i18n': i18n,
    '../locales/httpLocale': { activeHttpLocale: () => 'en' },
    './config': { API_TIMEOUT_MS: 15, getApiBaseUrl: () => 'https://synthetic.invalid/api/v1' },
    './parseXhrJson': {}, './sse': {}, './sseXhr': {},
  }, { fetch, ...extra });
}
const http = (status, payload) => ({ status, ok: status >= 200 && status < 300,
  json: async () => payload, text: async () => JSON.stringify(payload) });
const valid = { email: 'synthetic@example.com', password: ' synthetic-password ', display_name: 'Synthetic' };
const validation = load('api/authValidation.ts', {});
const plain = value => JSON.parse(JSON.stringify(value));

test('form validation distinguishes missing, invalid, registration and password byte constraints', () => {
  assert.deepEqual(plain(validation.validateAuthForm({ email: '', password: '' }, false)), {
    email: 'auth.validation.emailRequired', password: 'auth.validation.passwordRequired' });
  assert.equal(validation.validateAuthForm({ email: 'bad-email', password: 'x' }, false).email, 'auth.validation.email');
  assert.deepEqual(plain(validation.validateAuthForm({ email: valid.email, password: 'x' }, false)), {});
  assert.equal(validation.validateAuthForm({ ...valid, password: '1234567' }, true).password, 'auth.validation.passwordMin');
  assert.equal(validation.validateAuthForm({ ...valid, password: 'א'.repeat(37) }, false).password, 'auth.validation.passwordMax');
  assert.deepEqual(plain(validation.validateAuthForm({ ...valid, password: '😀'.repeat(18) }, true)), {});
  assert.equal(validation.validateAuthForm({ ...valid, password: '😀'.repeat(19) }, true).password, 'auth.validation.passwordMax');
  assert.equal(validation.validateAuthForm({ ...valid, display_name: '   ' }, true).display_name, 'auth.validation.displayNameRequired');
  assert.deepEqual(plain(validation.validateAuthForm(valid, true)), {});
});

test('login 401 is incorrect credentials, does not send stale bearer or expire another session', async () => {
  let seen, expired = 0;
  const { apiClient } = api(async (_url, options) => { seen = options; return http(401, { error: { code: 'INVALID_CREDENTIALS', message: 'private marker' } }); });
  apiClient.setToken('synthetic-stale');
  apiClient.setOnAuthenticationFailure(() => expired++);
  await assert.rejects(apiClient.post('/auth/login', valid), error => {
    assert.equal(error.code, 'INVALID_CREDENTIALS');
    assert.equal(error.message, 'The email or password is incorrect.');
    return true;
  });
  assert.equal(seen.headers.Authorization, undefined);
  assert.equal(JSON.parse(seen.body).password, valid.password);
  assert.equal(expired, 0);
  assert.equal(apiClient.getToken(), 'synthetic-stale');
});

test('protected 401 expires once per session and a new session can expire independently', async () => {
  let count = 0;
  const { apiClient } = api(async () => http(401, { detail: 'private marker' }));
  apiClient.setToken('synthetic'); apiClient.setOnAuthenticationFailure(() => count++);
  await Promise.allSettled([apiClient.get('/auth/me'), apiClient.get('/wardrobe')]);
  assert.equal(count, 1);
  apiClient.setToken('synthetic-new');
  await assert.rejects(apiClient.get('/auth/me'), { message: t('errors.auth') });
  assert.equal(count, 2);
});

for (const [status, key, code] of [[500, 'errors.unavailable', 'SERVER_UNAVAILABLE'], [503, 'errors.unavailable', 'SERVER_UNAVAILABLE'],
  [408, 'errors.timeout', 'TIMEOUT'], [504, 'errors.timeout', 'TIMEOUT'], [429, 'errors.rateLimited', 'RATE_LIMITED']]) {
  test(`HTTP ${status} has safe actionable copy, never an authentication redirect`, async () => {
    let count = 0;
    const { apiClient } = api(async () => http(status, { error: { message: 'invalid token private marker', details: { password: 'private marker' } } }));
    apiClient.setToken('synthetic'); apiClient.setOnAuthenticationFailure(() => count++);
    await assert.rejects(apiClient.post('/auth/login', valid), error => {
      assert.equal(error.message, t(key)); assert.equal(error.code, code);
      assert.ok(!JSON.stringify(error).includes('private marker')); return true;
    });
    await assert.rejects(apiClient.get('/auth/me'));
    assert.equal(count, 0);
  });
}

test('network and timeout failures remain distinguishable and private', async () => {
  const offline = api(async () => { throw new TypeError('private network detail'); }).apiClient;
  await assert.rejects(offline.post('/auth/login', valid), { code: 'NETWORK_ERROR', message: t('errors.network') });
  const timeout = api(async (_url, options) => new Promise((_resolve, reject) => options.signal.addEventListener('abort', () => {
    const error = new Error('private timeout detail'); error.name = 'AbortError'; reject(error);
  }))).apiClient;
  await assert.rejects(timeout.post('/auth/login', valid), { code: 'TIMEOUT', message: t('errors.timeout') });
});

for (const legacy of [false, true]) test(`422 ${legacy ? 'FastAPI' : 'standard'} details become safe field-level messages`, async () => {
  const issues = [{ loc: ['body', 'email'], type: 'value_error', input: 'private marker', msg: 'private marker' },
    { loc: ['body', 'password'], type: 'missing' }, { loc: ['body', 'private marker'], type: 'missing' }];
  const { apiClient } = api(async () => http(422, legacy ? { detail: issues } : { error: { code: 'VALIDATION_ERROR', details: { errors: issues } } }));
  await assert.rejects(apiClient.post('/auth/login', {}), error => {
    assert.equal(error.code, 'VALIDATION_ERROR');
    assert.deepEqual(plain(validation.authValidationErrors(error.validationIssues, false)), {
      email: 'auth.validation.email', password: 'auth.validation.passwordRequired' });
    assert.ok(!JSON.stringify(error).includes('private marker')); return true;
  });
});

function service(client, stored = new Map()) {
  const calls = [];
  const secure = { getItemAsync: async key => stored.get(key) ?? null,
    setItemAsync: async (key, value) => { stored.set(key, value); },
    deleteItemAsync: async key => { calls.push(key); stored.delete(key); } };
  return { stored, calls, authService: load('api/authService.ts', {
    'expo-secure-store': secure, '../locales/i18n': i18n, './client': client, './config': { AUTH_REQUEST_TIMEOUT_MS: 15 },
  }).authService };
}

test('successful registration/login caches the validated profile and session, logout clears both', async () => {
  const paths = [];
  const client = api(async (url, options) => {
    paths.push(url.split('/api/v1')[1]);
    if (url.endsWith('/login')) return http(200, { access_token: 'synthetic-token' });
    if (url.endsWith('/register')) { assert.equal(options.headers.Authorization, undefined); return http(201, { id: 'synthetic' }); }
    assert.equal(options.headers.Authorization, 'Bearer synthetic-token');
    return http(200, { id: 'synthetic', display_name: 'Synthetic' });
  });
  const { authService, stored } = service(client);
  assert.equal((await authService.register(valid)).id, 'synthetic');
  assert.deepEqual(paths, ['/auth/register', '/auth/login', '/auth/me']);
  assert.equal(stored.size, 2);
  assert.equal((await authService.restoreSession()).id, 'synthetic');
  await authService.logout();
  assert.equal(stored.size, 0); assert.equal(client.apiClient.getToken(), null);
});

for (const status of [401, 500, 503]) test(`session restore HTTP ${status} clears only invalid credentials`, async () => {
  const stored = new Map([['assorti_access_token', 'synthetic'], ['assorti_user_profile', JSON.stringify({ id: 'synthetic' })]]);
  const { authService, calls } = service(api(async () => http(status, {})), stored);
  const result = await authService.restoreSession();
  assert.equal(result?.id ?? null, status === 401 ? null : 'synthetic');
  assert.equal(calls.length, status === 401 ? 2 : 0);
  assert.equal(stored.size, status === 401 ? 0 : 2);
});

test('offline restore retains cached session; absent cache reports network instead of deleting token', async () => {
  const stored = new Map([['assorti_access_token', 'synthetic'], ['assorti_user_profile', '{"id":"synthetic"}']]);
  const setup = service(api(async () => { throw new TypeError('offline'); }), stored);
  assert.equal((await setup.authService.restoreSession()).id, 'synthetic');
  stored.delete('assorti_user_profile');
  await assert.rejects(setup.authService.restoreSession(), { code: 'NETWORK_ERROR' });
  assert.equal(stored.get('assorti_access_token'), 'synthetic'); assert.equal(setup.calls.length, 0);
});

test('a created account followed by failed auto-login asks for sign-in, not duplicate registration', async () => {
  const setup = service(api(async url => url.endsWith('/register') ? http(201, {}) : http(503, {})));
  await assert.rejects(setup.authService.register(valid), { code: 'REGISTRATION_SIGN_IN_REQUIRED', message: t('auth.accountCreated') });
});

// Minimal hook/JSX harness: executes real form handlers and inspects rendered props.
function hooks() {
  let index = 0;
  const values = [], effects = [];
  const react = {
    useState(initial) { const key = index++; if (!(key in values)) values[key] = initial;
      return [values[key], value => { values[key] = typeof value === 'function' ? value(values[key]) : value; }]; },
    useRef(initial) { const key = index++; return values[key] ??= { current: initial }; },
    useMemo(fn, deps) { const key = index++; if (!values[key] || deps.some((v, i) => values[key].deps[i] !== v)) values[key] = { value: fn(), deps }; return values[key].value; },
    useCallback(fn, deps) { return react.useMemo(() => fn, deps); },
    useEffect(fn, deps) { const key = index++; if (!values[key] || deps.some((v, i) => values[key][i] !== v)) { values[key] = deps; effects.push(fn); } },
    createContext() { return { Provider: 'Provider' }; },
  };
  return { react, render(fn) { index = 0; return fn(); }, effects };
}
const jsx = { jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }), Fragment: 'Fragment' };
function nodes(tree) {
  if (tree == null || typeof tree !== 'object') return [];
  if (Array.isArray(tree)) return tree.flatMap(nodes);
  return [tree, ...nodes(tree.props?.children)];
}
function form(auth) {
  const hook = hooks();
  const client = api(async () => {});
  const Screen = load('screens/LoginScreen.tsx', {
    react: hook.react, 'react/jsx-runtime': jsx, 'react-i18next': { useTranslation: () => ({ t }) },
    'react-native': { Platform: { OS: 'ios' }, StyleSheet: { create: x => x }, View: 'View', ScrollView: 'ScrollView', KeyboardAvoidingView: 'KeyboardAvoidingView', ActivityIndicator: 'Spinner' },
    '../accessibility': { useAccessibility: () => ({ palette: { background: '#fff' } }) },
    '../auth/AuthContext': { useAuth: () => auth }, '../api/client': client, '../api/authValidation': validation,
    '../components/ui/AccessibleButton': { AccessibleButton: 'Button' }, '../components/ui/AccessibleText': { AccessibleText: 'Text' },
    '../components/ui/AccessibleTextInput': { AccessibleTextInput: 'Input' }, '../components/ui/BrandLogo': { BrandLogo: 'Logo' },
    '../theme/colors': { colors: { text: { inverse: '#fff' } } }, 'react-native-safe-area-context': { useSafeAreaInsets: () => ({ top: 47, bottom: 34 }) },
  }).default;
  const render = () => nodes(hook.render(Screen));
  return { render, ApiError: client.ApiError, input: (label) => render().find(n => n.type === 'Input' && n.props.label === label),
    button: label => render().find(n => n.type === 'Button' && n.props.accessibilityLabel === label) };
}

test('login form shows each missing field directly after its input without issuing a request', async () => {
  let requests = 0;
  const ui = form({ login: async () => requests++, register: async () => requests++ });
  await ui.button('Log in').props.onPress();
  const rendered = ui.render();
  for (const [label, message] of [['Email', 'Please enter your email address.'], ['Password', 'Please enter your password.']]) {
    const index = rendered.findIndex(n => n.type === 'Input' && n.props.label === label);
    assert.equal(rendered[index + 1].props.children, message);
    assert.equal(rendered[index + 1].props.accessibilityRole, 'alert');
  }
  assert.equal(requests, 0);
});

test('login form preserves values, prevents duplicate submit, disables switch and permits retry', async () => {
  let fail, requests = 0;
  const ui = form({ login: () => { requests++; return new Promise((_resolve, reject) => { fail = reject; }); } });
  ui.input('Email').props.onChangeText(valid.email);
  ui.input('Password').props.onChangeText(valid.password);
  const submit = ui.button('Log in').props.onPress;
  const pending = submit(); await submit();
  assert.equal(requests, 1);
  assert.equal(ui.button('Log in').props.disabled, true);
  assert.equal(ui.button('No account? Register').props.disabled, true);
  assert.equal(ui.input('Email').props.editable, false);
  fail(new Error('private marker')); await pending;
  assert.equal(ui.input('Email').props.value, valid.email);
  assert.equal(ui.input('Password').props.value, valid.password);
  assert.equal(ui.button('Log in').props.disabled, false);
  assert.ok(ui.render().some(n => n.props?.children === t('auth.genericError')));
  assert.ok(!JSON.stringify(ui.render()).includes('private marker'));
  const retried = ui.button('Log in').props.onPress(); fail(new Error('offline')); await retried;
  assert.equal(requests, 2);
});

test('server registration validation renders specific field errors and retains entered values', async () => {
  const ui = form({ register: async () => { throw new ui.ApiError(t('errors.validation'), 422, {
    validationIssues: [{ field: 'email', type: 'value_error' }, { field: 'password', type: 'value_error' }],
  }); } });
  ui.button('No account? Register').props.onPress();
  ui.input('Display name').props.onChangeText(valid.display_name);
  ui.input('Email').props.onChangeText(valid.email);
  ui.input('Password').props.onChangeText(valid.password);
  await ui.button('Register').props.onPress();
  const rendered = ui.render();
  const emailIndex = rendered.findIndex(n => n.type === 'Input' && n.props.label === 'Email');
  assert.equal(rendered[emailIndex + 1].props.children, t('auth.validation.email'));
  const passwordIndex = rendered.findIndex(n => n.type === 'Input' && n.props.label === 'Password');
  assert.equal(rendered[passwordIndex + 1].props.children, t('auth.validation.passwordMax'));
  assert.equal(ui.input('Email').props.value, valid.email);
  assert.equal(ui.input('Password').props.value, valid.password);
  ui.input('Email').props.onChangeText('other@example.com');
  assert.equal(ui.input('Email').props.hint, undefined);
  assert.equal(ui.input('Password').props.hint, t('auth.validation.passwordMax'));
});

test('expired session notice is actionable and partial registration switches to sign-in', async () => {
  const ui = form({ sessionNotice: 'errors.auth', register: async () => {
    throw new ui.ApiError(t('auth.accountCreated'), undefined, { code: 'REGISTRATION_SIGN_IN_REQUIRED' });
  } });
  assert.ok(ui.render().some(n => n.props?.children === 'Your session has expired. Please sign in again.'));
  ui.button('No account? Register').props.onPress();
  for (const [label, value] of [['Email', valid.email], ['Password', valid.password], ['Display name', valid.display_name]]) ui.input(label).props.onChangeText(value);
  await ui.button('Register').props.onPress();
  assert.ok(ui.button('Log in'));
  assert.ok(ui.render().some(n => n.props?.children === t('auth.accountCreated')));
  assert.equal(ui.input('Email').props.value, valid.email);
});

function provider(serviceImpl) {
  const hook = hooks();
  const client = api(async () => http(200, {}));
  let failure;
  client.apiClient.setOnAuthenticationFailure = fn => { failure = fn; };
  let clears = 0;
  const Provider = load('auth/AuthContext.tsx', {
    react: hook.react, 'react/jsx-runtime': jsx, '../api/authService': { authService: serviceImpl },
    '../api': { clearWardrobeItemsCache: () => clears++ }, '../api/client': client,
  }).AuthProvider;
  const render = () => hook.render(() => Provider({ children: null })).props.value;
  const settle = () => new Promise(resolve => setImmediate(resolve));
  return { render, ApiError: client.ApiError, clears: () => clears,
    expire: () => failure(), async start() { render(); for (const effect of hook.effects.splice(0)) effect(); await settle(); return render(); }, settle };
}

test('session restoration storage failure stops loading and displays safe recovery copy', async () => {
  const setup = provider({ restoreSession: async () => { throw new Error('private storage marker'); } });
  const value = await setup.start();
  assert.equal(value.isLoading, false); assert.equal(value.user, null);
  assert.equal(value.sessionNotice, 'auth.restoreFailed');
});

test('uncached restoration network failure shows connection copy without automatic retry', async () => {
  let attempts = 0;
  const setup = provider({ restoreSession: async () => { attempts++; throw new setup.ApiError('private marker', undefined, { code: 'NETWORK_ERROR' }); } });
  const value = await setup.start();
  assert.equal(value.sessionNotice, 'errors.network'); assert.equal(value.isLoading, false);
  setup.render(); await setup.settle(); assert.equal(attempts, 1);
});

test('runtime expiry clears the authenticated UI even if secure storage fails', async () => {
  const setup = provider({ restoreSession: async () => ({ id: 'synthetic' }), logout: async () => { throw new Error('private marker'); } });
  assert.equal((await setup.start()).isAuthenticated, true);
  setup.expire(); await setup.settle();
  assert.equal(setup.render().isAuthenticated, false);
  assert.equal(setup.render().sessionNotice, 'errors.auth');
  assert.ok(setup.clears() >= 2);
});

test('incorrect current password does not log out an otherwise valid session', async () => {
  const { apiClient } = api(async () => http(401, { error: { code: 'INCORRECT_PASSWORD' } }));
  let expired = 0; apiClient.setToken('synthetic'); apiClient.setOnAuthenticationFailure(() => expired++);
  await assert.rejects(apiClient.put('/auth/me/password', { current_password: 'synthetic', new_password: 'synthetic-new' }), {
    code: 'INCORRECT_PASSWORD', message: t('auth.currentPasswordIncorrect'),
  });
  assert.equal(expired, 0); assert.equal(apiClient.getToken(), 'synthetic');
});

test('inactive account restoration clears its session; ordinary forbidden errors do not', async () => {
  const stored = new Map([['assorti_access_token', 'synthetic'], ['assorti_user_profile', '{"id":"synthetic"}']]);
  const { authService } = service(api(async () => http(403, { error: { code: 'INACTIVE_USER' } })), stored);
  assert.equal(await authService.restoreSession(), null); assert.equal(stored.size, 0);
  const { apiClient } = api(async () => http(403, {}));
  let expired = 0; apiClient.setToken('synthetic'); apiClient.setOnAuthenticationFailure(() => expired++);
  await assert.rejects(apiClient.get('/wardrobe'));
  assert.equal(expired, 0);
});

test('logout attempts to clear both persisted session records even if one storage operation fails', async () => {
  const calls = [];
  let finish;
  const pending = new Promise(resolve => { finish = resolve; });
  const { apiClient, ApiError } = api(async () => {});
  apiClient.setToken('synthetic');
  const { authService } = load('api/authService.ts', {
    'expo-secure-store': { deleteItemAsync: async key => { calls.push(key); if (key === 'assorti_access_token') throw new Error('storage'); await pending; } },
    '../locales/i18n': i18n, './client': { apiClient, ApiError }, './config': {},
  });
  let settled = false;
  const operation = authService.logout();
  const checked = assert.rejects(operation).then(() => { settled = true; });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(settled, false, 'logout must await all storage cleanup before allowing a new sign-in');
  finish(); await checked;
  assert.deepEqual(calls, ['assorti_access_token', 'assorti_user_profile']);
  assert.equal(apiClient.getToken(), null);
});

test('welcome preference storage failure cannot keep the login screen behind a loading spinner', async () => {
  const hook = hooks();
  const { RootNavigator } = load('navigation/RootNavigator.tsx', {
    react: hook.react, 'react/jsx-runtime': jsx,
    '@react-navigation/native': { NavigationContainer: 'NavigationContainer' },
    'react-native': { ActivityIndicator: 'Spinner', View: 'View', StyleSheet: { create: x => x } },
    'expo-secure-store': { getItemAsync: async () => { throw new Error('private marker'); } },
    '../auth/AuthContext': { useAuth: () => ({ isAuthenticated: false, isLoading: false }) },
    '../screens/LoginScreen': { __esModule: true, default: 'Login' },
    '../screens/WelcomeScreen': { __esModule: true, default: 'Welcome' },
    './AuthenticatedNavigator': { AuthenticatedNavigator: 'Authenticated' },
    '../theme/colors': { colors: { button: {} } },
  });
  assert.ok(nodes(hook.render(RootNavigator)).some(n => n.type === 'Spinner'));
  for (const effect of hook.effects.splice(0)) effect();
  await new Promise(resolve => setImmediate(resolve));
  assert.ok(nodes(hook.render(RootNavigator)).some(n => n.type === 'Login'));
});
