/* Executes actual mobile TypeScript with mocked platform/network/storage boundaries.
 * These tests intentionally fail until the audit defects are fixed. No devices or network.
 */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('../../mobile/node_modules/typescript');
const ROOT = path.resolve(__dirname, '../../mobile/src');

function load(relative, stubs, globals = {}) {
  const source = fs.readFileSync(path.join(ROOT, relative), 'utf8');
  const compiled = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
    jsx: ts.JsxEmit.ReactJSX,
  }}).outputText;
  const module = { exports: {} };
  vm.runInNewContext(compiled, {
    exports: module.exports, module,
    require(name) {
      if (Object.hasOwn(stubs, name)) return stubs[name];
      throw new Error(`Unmocked import: ${name}`);
    }, setTimeout, clearTimeout, AbortController, URLSearchParams, TextDecoder,
    console, URL, Error, ...globals,
  }, { filename: relative });
  return module.exports;
}
const i18n = { __esModule: true, default: { language: 'he', t: key => key } };

test('English product policy ignores old saved locale without overwriting it', async () => {
  const changes = [], writes = [], directions = [];
  const instance = { language: 'he', use() { return this; }, init(options) { this.options = options; return Promise.resolve(); },
    changeLanguage: async value => { changes.push(value); instance.language = value; } };
  const module = load('locales/i18n.ts', {
    i18next: { __esModule: true, default: instance },
    'react-i18next': { initReactI18next: {} },
    'expo-secure-store': { getItemAsync: async () => 'he', setItemAsync: async (...args) => writes.push(args) },
    'react-native': { I18nManager: { allowRTL: v => directions.push(v), forceRTL: v => directions.push(v) } },
    './en.json': {},
  }, { __DEV__: false });
  assert.equal(await module.hydrateLanguage(), 'en');
  assert.equal(instance.options.lng, 'en');
  assert.equal(JSON.stringify(instance.options.supportedLngs), '["en"]');
  assert.deepEqual(changes, ['en']);
  assert.equal(writes.length, 0);
  assert.ok(directions.every(value => value === false));
  assert.equal(load('locales/httpLocale.ts', {}).activeHttpLocale('he'), 'en');
});

test('wardrobe layout remains readable at small widths and large text sizes', () => {
  const layout = load('layout/layoutMetrics.ts', {});
  for (const width of [320, 360, 375, 390, 430, 768]) {
    const available = Math.min(width, 720) - 2 * layout.screenPaddingForWidth(width);
    const count = layout.wardrobeColumnCount(available, 8);
    assert.ok(count >= 1 && count <= 4);
    assert.ok((available - 8 * (count - 1)) / count >= 152);
    assert.ok(layout.wardrobeColumnCount(available, 8, 1.8) <= count);
  }
  assert.equal(layout.wardrobeColumnCount(288, 8), 1);
  assert.equal(layout.wardrobeColumnCount(358, 8, 1.8), 1);
});

test('English garment names use visible shades and avoid redundant garment words', () => {
  const taxonomy = load('components/wardrobe/garmentTaxonomy.ts', {});
  const display = load('components/wardrobe/garmentDisplay.ts', {
    './garmentLabels': { garmentLabel: value => value, garmentLabelHe: value => value },
    './garmentTaxonomy': taxonomy,
  });
  assert.equal(display.garmentHeadlineEn({ engine_bucket: 'dress', subcategory: 'midi_dress', primary_color: 'blue', color_detail: 'cobalt', length: 'midi', pattern: 'stripe', material: 'cotton' }), 'Cobalt blue striped midi dress');
  assert.equal(display.garmentHeadlineEn({ engine_bucket: 'other', subcategory: 'socks', primary_color: 'gray', color_detail: 'charcoal' }), 'Charcoal gray socks');
  const names = load('components/wardrobe/garmentName.ts', { './garmentDisplay': display });
  assert.equal(names.garmentDisplayName({ name: 'פריט חדש', fashion_metadata: { display_name: 'חולצה אדומה', engine_bucket: 'top', subcategory: 't_shirt', primary_color: 'red' } }, 'en'), 'Red T-shirt');
  assert.equal(names.garmentDisplayName({ name: 'My favorite gift', fashion_metadata: null }, 'en'), 'My favorite gift');
});

test('registration preserves safe 422 fields and displays the violated constraint', async () => {
  const { registrationValidationKey } = load('api/registrationValidation.ts', {});
  for (const [field, type, key] of [
    ['password', 'string_too_short', 'auth.validation.passwordMin'],
    ['password', 'value_error', 'auth.validation.passwordMax'],
    ['password', 'string_too_long', 'auth.validation.passwordMax'],
    ['display_name', 'missing', 'auth.validation.displayNameRequired'],
    ['display_name', 'string_too_long', 'auth.validation.displayNameMax'],
    ['email', 'value_error', 'auth.validation.email'],
  ]) {
    const client = clientWithFetch(async () => ({ ok: false, status: 422,
      json: async () => ({ error: { code: 'VALIDATION_ERROR', details: { errors: [
        { loc: ['body', field], type, input: 'PRIVATE_INPUT', msg: 'PRIVATE_MESSAGE', ctx: { secret: 'PRIVATE_CONTEXT' } },
        { loc: ['body', 'PRIVATE_FIELD'], type: 'value_error' },
        { loc: ['body', 'email'], type: 'PRIVATE_TYPE' },
      ] } } }) }));
    await assert.rejects(client.post('/auth/register', {}), error => {
      assert.equal(error.status, 422);
      assert.deepEqual(JSON.parse(JSON.stringify(error.validationIssues)), [{ field, type }]);
      assert.equal(registrationValidationKey(error.validationIssues), key);
      assert.ok(!JSON.stringify(error).includes('PRIVATE_'));
      return true;
    });
  }
  assert.equal(registrationValidationKey([]), 'errors.validation');
});

test('registration forwards the server field names and preserves the password exactly', async () => {
  const requests = [];
  const { authService } = load('api/authService.ts', {
    '../locales/i18n': i18n,
    'expo-secure-store': { setItemAsync: async () => {} },
    './client': { apiClient: {
      post: async (path, body) => { requests.push({ path, body }); return { access_token: 'synthetic' }; },
      setToken() {}, get: async () => ({ id: 'synthetic' }),
    } }, './config': {},
  });
  const payload = { email: 'synthetic@example.com', password: ' synthetic secret ', display_name: 'Synthetic' };
  await authService.register(payload);
  assert.equal(JSON.stringify(requests[0]), JSON.stringify({ path: '/auth/register', body: payload }));
  assert.equal(requests[1].body.password, payload.password);
});

function clientWithFetch(fetch, native = {}) {
  return load('api/client.ts', {
    'react-native': { Platform: { OS: native.OS || 'web' } },
    '../locales/i18n': i18n,
    '../locales/httpLocale': { activeHttpLocale: value => value },
    './config': { API_TIMEOUT_MS: 5, AI_REQUEST_TIMEOUT_MS: 5, getApiBaseUrl: () => 'https://qa.invalid/api/v1' },
    './parseXhrJson': load('api/parseXhrJson.ts', {}), './sse': {}, './sseXhr': native.sse || {},
  }, { fetch, XMLHttpRequest: native.XMLHttpRequest }).apiClient;
}

test('QA-07: category cache must be scoped to the signed-in account', async () => {
  let account = 'A';
  const { wardrobeService, clearWardrobeItemsCache } = load('api/index.ts', {
    './client': { apiClient: { get: async () => ({ items: [{ id: account, name: `private-${account}` }] }) } },
    './config': {}, '../locales/i18n': i18n,
  });
  await wardrobeService.listCategories();
  account = 'B';
  clearWardrobeItemsCache(); // actual auth transition calls this, twice
  clearWardrobeItemsCache();
  const result = await wardrobeService.listCategories();
  assert.equal(result.items[0].id, 'B', 'Account B received account A category cache');
});

test('QA-08: transient offline restore must retain stored credentials', async () => {
  const stored = new Map([['assorti_access_token', 'synthetic-token'], ['assorti_user_profile', '{}']]);
  const { authService } = load('api/authService.ts', {
    '../locales/i18n': i18n,
    'expo-secure-store': {
      getItemAsync: async key => stored.get(key),
      setItemAsync: async (key, value) => stored.set(key, value),
      deleteItemAsync: async key => stored.delete(key),
    },
    './client': { apiClient: { setToken() {}, get: async () => { throw new Error('offline'); } } },
    './config': {},
  });
  await authService.restoreSession();
  assert.equal(stored.get('assorti_access_token'), 'synthetic-token');
});

test('QA-09: late account A 401 must not log account B out', async () => {
  let respond;
  const client = clientWithFetch(() => new Promise(resolve => { respond = resolve; }));
  client.setToken('synthetic-A');
  client.setOnAuthenticationFailure(() => client.setToken(null));
  const request = client.get('/wardrobe').catch(() => undefined);
  client.setToken('synthetic-B');
  respond({ ok: false, status: 401, json: async () => ({ detail: 'Unauthorized' }) });
  await request;
  assert.equal(client.getToken(), 'synthetic-B');
});

test('QA-10: JSON request timeout covers response body reads', async () => {
  let signal;
  let finishBody;
  const body = new Promise(resolve => { finishBody = resolve; });
  const client = clientWithFetch(async (_url, options) => {
    signal = options.signal;
    return { ok: true, status: 200, text: () => body };
  });
  const request = client.get('/wardrobe');
  await new Promise(resolve => setTimeout(resolve, 25));
  const aborted = signal.aborted;
  finishBody('{}');
  await request;
  assert.equal(aborted, true, 'Timeout cleared while response body was still pending');
});

function imageModule() {
  return load('components/ui/CachedRemoteImage.tsx', {
    'expo-image': { Image: 'Image' },
    react: { useState: value => [value, () => {}], useEffect: callback => callback() },
    'react/jsx-runtime': { jsx: (type, props) => ({ type, props }) },
    'react-native': { StyleSheet: { create: value => value }, View: 'View' },
    '../../api/mediaSecurity': load('api/mediaSecurity.ts', {}),
    '../../api/client': { apiClient: { getToken: () => 'synthetic-secret' } },
    '../../api/config': { getApiBaseUrl: () => 'https://api.qa.invalid', resolveMediaUrl: value => value },
    './AccessibleText': {}, '../../theme/colors': { colors: { button: { secondary: '#fff' } } },
  });
}

test('QA-11: external image origins must not receive the API bearer token', () => {
  const { CachedRemoteImage } = imageModule();
  const rendered = CachedRemoteImage({ uri: 'https://third-party.invalid/photo.jpg', alt: 'QA' });
  assert.equal(rendered.props.source.headers?.Authorization, undefined);
});

test('owned API image requests include authentication', () => {
  const { CachedRemoteImage } = imageModule();
  const rendered = CachedRemoteImage({ uri: 'https://api.qa.invalid/uploads/qa.jpg', alt: 'QA' });
  assert.equal(rendered.props.source.headers.Authorization, 'Bearer synthetic-secret');
});

for (const uri of [
  'https://api.qa.invalid.evil.invalid/uploads/a.jpg',
  'https://api.qa.invalid@evil.invalid/uploads/a.jpg',
  'https://user:password@api.qa.invalid/uploads/a.jpg',
  'https://api.qa.invalid:8443/uploads/a.jpg',
  'http://api.qa.invalid/uploads/a.jpg',
  '//evil.invalid/uploads/a.jpg', 'file:///uploads/a.jpg',
  'https://api.qa.invalid/redirect?to=https://evil.invalid/',
  'https://api.qa.invalid/uploads/../redirect',
  'https://api.qa.invalid/uploads/%2e%2e/redirect',
  'not a URL',
]) {
  test(`QA-11: no credentials for untrusted or non-media target ${uri}`, () => {
    const { CachedRemoteImage } = imageModule();
    const rendered = CachedRemoteImage({ uri, alt: 'QA' });
    assert.equal(rendered.props.source.headers?.Authorization, undefined);
  });
}

test('QA-11: runtime source override cannot bypass credential policy', () => {
  const { CachedRemoteImage } = imageModule();
  const rendered = CachedRemoteImage({
    uri: 'https://third-party.invalid/photo.jpg', alt: 'QA',
    source: { uri: 'https://evil.invalid/photo.jpg', headers: { Authorization: 'synthetic' } },
  });
  assert.equal(rendered.props.source.uri, 'https://third-party.invalid/photo.jpg');
  assert.equal(rendered.props.source.headers, undefined);
});

test('QA-07: overlapping old category response cannot repopulate new account cache', async () => {
  const pending = [];
  const { wardrobeService, clearWardrobeItemsCache } = load('api/index.ts', {
    './client': { apiClient: { get: () => new Promise(resolve => pending.push(resolve)) } },
    './config': {}, '../locales/i18n': i18n,
  });
  const old = wardrobeService.listCategories();
  clearWardrobeItemsCache();
  const fresh = wardrobeService.listCategories();
  pending[1]({ items: [{ id: 'B' }] });
  await fresh;
  pending[0]({ items: [{ id: 'A' }] });
  await old;
  assert.equal((await wardrobeService.listCategories()).items[0].id, 'B');
});

for (const transport of ['json', 'form', 'sse']) {
  test(`QA-09: stale ${transport} 401 cannot revoke a reinstalled session`, async () => {
    let respond;
    const client = clientWithFetch(() => new Promise(resolve => { respond = resolve; }));
    client.setToken('synthetic-A');
    client.setOnAuthenticationFailure(() => client.setToken(null));
    const run = transport === 'json' ? client.get('/private') : transport === 'form'
      ? client.postForm('/upload', {}) : client.streamSse('/chat', {}).next();
    const request = run.catch(() => undefined);
    client.setToken('synthetic-A');
    respond({ ok: false, status: 401, json: async () => ({ detail: 'Unauthorized' }) });
    await request;
    assert.equal(client.getToken(), 'synthetic-A');
  });
}

test('QA-09: delayed successful private response is rejected after account switch', async () => {
  let finish;
  const client = clientWithFetch(async () => ({ ok: true, status: 200,
    text: () => new Promise(resolve => { finish = resolve; }) }));
  client.setToken('synthetic-A');
  const request = client.get('/private');
  while (!finish) await Promise.resolve();
  client.setToken('synthetic-B');
  finish('{"private":"synthetic-A"}');
  await assert.rejects(request);
});

test('QA-09: current-session 401 still invokes logout', async () => {
  const client = clientWithFetch(async () => ({ ok: false, status: 401,
    json: async () => ({}) }));
  client.setToken('synthetic-A');
  client.setOnAuthenticationFailure(() => client.setToken(null));
  await assert.rejects(client.get('/private'));
  assert.equal(client.getToken(), null);
});

test('QA-08: revoked session still clears SecureStore', async () => {
  const stored = new Map([['assorti_access_token', 'synthetic']]);
  const { authService } = load('api/authService.ts', {
    '../locales/i18n': i18n,
    'expo-secure-store': { getItemAsync: async key => stored.get(key),
      setItemAsync: async (key, value) => stored.set(key, value),
      deleteItemAsync: async key => stored.delete(key) },
    './client': { apiClient: { setToken() {}, get: async () => { throw { status: 401 }; } } },
    './config': {},
  });
  assert.equal(await authService.restoreSession(), null);
  assert.equal(stored.size, 0);
});

test('QA-10: abort during body read maps to the timeout error', async () => {
  const client = clientWithFetch(async (_url, options) => ({ ok: true, status: 200,
    text: () => new Promise((_resolve, reject) => options.signal.addEventListener('abort', () => {
      const error = new Error('aborted'); error.name = 'AbortError'; reject(error);
    })) }));
  await assert.rejects(client.get('/private'), { message: 'errors.timeout' });
});

test('locale direction follows selected app language', () => {
  const { getLocaleDirection } = load('locales/direction.ts', {});
  assert.equal(getLocaleDirection('he-IL'), 'rtl');
  assert.equal(getLocaleDirection('en'), 'ltr');
  assert.equal(getLocaleDirection(undefined), 'ltr');
});

test('QA-09: native upload late 401 cannot clear a new account', async () => {
  let xhr;
  class FakeXhr {
    constructor() { xhr = this; }
    open() {} setRequestHeader() {} send() {}
  }
  const client = clientWithFetch(undefined, { OS: 'ios', XMLHttpRequest: FakeXhr });
  client.setToken('synthetic-A');
  client.setOnAuthenticationFailure(() => client.setToken(null));
  const result = client.postForm('/upload', {}).catch(() => undefined);
  client.setToken('synthetic-B');
  xhr.status = 401; xhr.responseText = '{}'; xhr.onload();
  await result;
  assert.equal(client.getToken(), 'synthetic-B');
});

test('QA-09: native stream discards old-account events and completion', async () => {
  let options, finish;
  const client = clientWithFetch(undefined, { OS: 'ios', sse: {
    streamSseViaXhr: value => { options = value; return new Promise(resolve => { finish = resolve; }); },
  }});
  client.setToken('synthetic-A');
  const events = [];
  const stream = client.streamSse('/chat', {}, event => events.push(event));
  const next = stream.next();
  client.setToken('synthetic-B');
  options.onEvent({ kind: 'done', data: { private: 'synthetic-A' } });
  finish({ private: 'synthetic-A' });
  await assert.rejects(next);
  assert.equal(events.length, 0);
});

test('QA-09: native stream cannot yield queued private events after account switch', async () => {
  let options, finish;
  const client = clientWithFetch(undefined, { OS: 'ios', sse: {
    streamSseViaXhr: value => { options = value; return new Promise(resolve => { finish = resolve; }); },
  }});
  client.setToken('synthetic-A');
  const stream = client.streamSse('/chat', {});
  const first = stream.next();
  options.onEvent({ kind: 'token', data: 'synthetic-first' });
  options.onEvent({ kind: 'token', data: 'synthetic-queued' });
  assert.equal((await first).value.data, 'synthetic-first');
  client.setToken('synthetic-B');
  finish(undefined);
  await assert.rejects(stream.next());
});
