/* Real mobile TS API/auth modules over real HTTP. SecureStore/RN are mocked;
 * fetch transport runs in Node, so this is not native/device verification. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('../../mobile/node_modules/typescript');
const base = process.argv[2] + '/api/v1';
const imagePath = process.argv[3];
const ROOT = path.resolve(__dirname, '../../mobile/src');
function load(relative, stubs) {
  const module = { exports: {} };
  const compiled = ts.transpileModule(fs.readFileSync(path.join(ROOT, relative), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 }
  }).outputText;
  vm.runInNewContext(compiled, { module, exports:module.exports,
    require(name) { if (Object.hasOwn(stubs,name)) return stubs[name]; throw new Error('Unmocked import '+name); },
    setTimeout, clearTimeout, AbortController, URLSearchParams, TextDecoder, URL, Error, console, fetch,
  }, {filename:relative});
  return module.exports;
}
const config = { API_TIMEOUT_MS:15000, AI_REQUEST_TIMEOUT_MS:15000, AUTH_REQUEST_TIMEOUT_MS:15000, getApiBaseUrl:()=>base };
const i18n = {__esModule:true, default:{language:'en',t:key=>key}};
const {apiClient} = load('api/client.ts', {'react-native':{Platform:{OS:'web'}},
  '../locales/i18n':i18n, '../locales/httpLocale':{activeHttpLocale:value=>value}, './config':config,
  './parseXhrJson':load('api/parseXhrJson.ts',{}), './sse':load('api/sse.ts',{}), './sseXhr':{} });
const stored = new Map();
const {authService} = load('api/authService.ts', {'./client':{apiClient}, './config':config,
  'expo-secure-store':{getItemAsync:async key=>stored.get(key),setItemAsync:async(key,value)=>stored.set(key,value),
                      deleteItemAsync:async key=>stored.delete(key)} });
const {wardrobeService, chatService, clearWardrobeItemsCache, outfitService} = load('api/index.ts', {
  './client':{apiClient}, './config':config, '../locales/i18n':i18n });
async function run() {
  const password = 'synthetic-e2e-password';
  const a = await authService.register({email:'mobile-http-a@example.com',password,display_name:'Synthetic mobile A'});
  const cats = (await wardrobeService.listCategories()).items;
  const category = name=>cats.find(row=>row.name===name).id;
  let top = await wardrobeService.createItem({name:'Synthetic mobile top',category_id:category('Tops')});
  const form = new FormData();
  form.append('image',new Blob([fs.readFileSync(imagePath)],{type:'image/jpeg'}),'synthetic.jpg');
  await wardrobeService.uploadItemImage(top.id,form);
  for(let i=0;i<100;i++) {
    top = await apiClient.get('/clothing-items/'+top.id);
    if(!['queued','analyzing'].includes(top.analysis_status)) break;
    await new Promise(resolve=>setTimeout(resolve,30));
  }
  assert.equal(top.analysis_status,'pending_review');
  assert.equal(top.fashion_metadata.primary_color,'blue');
  top = await wardrobeService.confirmFashionMetadata(top.id,{engine_bucket:'top',primary_color:'red'});
  assert.equal(top.analysis_status,'confirmed');
  const ids = [top.id];
  for(const [name,bucket,color] of [['Bottoms','bottom','beige'],['Shoes','shoe','white']]) {
    const item = await wardrobeService.createItem({name:'Synthetic '+name,category_id:category(name),color});
    await wardrobeService.confirmFashionMetadata(item.id,{engine_bucket:bucket,primary_color:color});
    ids.push(item.id);
  }
  const chat = await chatService.createConversation('Synthetic mobile HTTP');
  const reply = await chatService.sendMessage(chat.id,'What should I wear for a casual summer day?');
  const outfit = reply.structured_response.generated_outfit;
  assert.ok(outfit);
  assert.deepEqual([...outfit.item_ids].sort(),ids.sort());
  const saved = await outfitService.saveGeneratedOutfit(outfit,chat.id);
  assert.ok(saved.id);
  const follow = await chatService.sendMessage(chat.id,'Show me another option.');
  assert.ok(follow.assistant_message.content);
  assert.equal((await wardrobeService.listItems()).total,3);
  const policy = load('api/mediaSecurity.ts',{});
  const trusted = policy.mediaRequestHeaders(new URL(top.image_path,base).href,base,apiClient.getToken());
  assert.equal((await fetch(new URL(top.image_path,base),{headers:trusted})).status,200);
  assert.equal(policy.mediaRequestHeaders('https://third-party.invalid/photo.jpg',base,apiClient.getToken()),undefined);
  // Match AuthContext's actual cache clear calls around auth transitions.
  clearWardrobeItemsCache(); await authService.logout(); clearWardrobeItemsCache();
  assert.equal(apiClient.getToken(),null); assert.equal(stored.size,0);
  await assert.rejects(apiClient.get('/auth/me'));
  const b = await authService.register({email:'mobile-http-b@example.com',password,display_name:'Synthetic mobile B'});
  clearWardrobeItemsCache();
  assert.notEqual(a.id,b.id);
  assert.equal((await wardrobeService.listItems()).total,0);
  await assert.rejects(apiClient.get('/clothing-items/'+top.id));
  await authService.logout(); clearWardrobeItemsCache();
  await authService.login({email:'mobile-http-a@example.com',password}); clearWardrobeItemsCache();
  assert.equal((await wardrobeService.listItems()).total,3);
  await authService.deleteAccount(); clearWardrobeItemsCache();
  assert.equal(stored.size,0); assert.equal(apiClient.getToken(),null);
  await assert.rejects(authService.login({email:'mobile-http-a@example.com',password}));
  await authService.login({email:'mobile-http-b@example.com',password}); clearWardrobeItemsCache();
  assert.equal((await wardrobeService.listItems()).total,0);
  await authService.deleteAccount();
  console.log(JSON.stringify({status:'passed',transport:'Node fetch real HTTP',ai:'mocked',
    secure_store:'in-memory mock',native_device:false,
    flows:['register','login','upload','async analysis','review correction','confirm','retrieve','outfit','save outfit',
           'Adèle follow-up','owned media','logout','switch account','account deletion']}));
}
run().catch(error=>{console.error(error.name+': '+error.message);process.exitCode=1;});
