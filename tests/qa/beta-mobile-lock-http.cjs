/* Actual mobile client/services/SSE parser over loopback HTTP. RN and SecureStore
 * are mocks; this does not execute an iPhone UI or native XHR implementation. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('../../mobile/node_modules/typescript');
const origin = process.argv[2];
const mode = process.argv[3] || 'full';
const base = origin + '/api/v1';
const root = path.resolve(__dirname, '../../mobile/src');
function load(relative, stubs) {
  const module = {exports:{}};
  const source = ts.transpileModule(fs.readFileSync(path.join(root,relative),'utf8'), {
    compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}
  }).outputText;
  vm.runInNewContext(source,{module,exports:module.exports,
    require(name) {if(Object.hasOwn(stubs,name)) return stubs[name];throw new Error('Unmocked module');},
    fetch,setTimeout,clearTimeout,AbortController,URL,URLSearchParams,TextDecoder,Error,console,
    __DEV__:true,process:{env:{EXPO_PUBLIC_API_URL:base}},
  },{filename:relative});
  return module.exports;
}
const i18n = {__esModule:true,default:{language:'he',t:key=>key}};
const locale = {activeHttpLocale:value=>value};
const config=load('api/config.ts',{'expo-constants':{__esModule:true,default:{}},
  'react-native':{Platform:{OS:'web'}},'./apiUrlPolicy':load('api/apiUrlPolicy.ts',{})});
const sse=load('api/sse.ts',{});
const xhr=load('api/sseXhr.ts',{'./sse':sse,'../locales/i18n':i18n,'../locales/httpLocale':locale});
const {apiClient}=load('api/client.ts',{'react-native':{Platform:{OS:'web'}},
  '../locales/i18n':i18n,'../locales/httpLocale':locale,'./config':config,
  './parseXhrJson':load('api/parseXhrJson.ts',{}),'./sse':sse,'./sseXhr':xhr});
const stored=new Map();
const {authService}=load('api/authService.ts',{'./client':{apiClient},'./config':config,
 'expo-secure-store':{getItemAsync:async key=>stored.get(key),setItemAsync:async(key,value)=>stored.set(key,value),
 deleteItemAsync:async key=>stored.delete(key)}});
const {chatService}=load('api/index.ts',{'./client':{apiClient},'./config':config,'../locales/i18n':i18n});
async function control(action) {
 const response=await fetch(origin+'/__qa/lock?action='+action,{method:'POST',signal:AbortSignal.timeout(5000)});
 assert.equal(response.status,200);return response.json();
}
async function runtime(){return (await fetch(origin+'/__qa/runtime',{signal:AbortSignal.timeout(5000)})).json();}
async function consume(conversation,requestId,onStatus) {
 const kinds=[];
 const generator=chatService.streamMessage(conversation,'איך משלבים חולצה אדומה עם בז׳?',event=>{
   kinds.push(event.kind);
   if(event.kind==='status') onStatus?.();
 },{request_id:requestId});
 let response;
 while(true){const step=await generator.next();if(step.done){response=step.value;break;}}
 return {kinds,response};
}
let phase='preflight';
const results={};
async function waitForGate() {
 const deadline=Date.now()+3000;
 while(Date.now()<deadline){if((await runtime()).gate_entries>0)return;await new Promise(resolve=>setTimeout(resolve,20));}
 throw new Error('Synthetic gate entry deadline');
}
async function run() {
 assert.equal(config.AI_REQUEST_TIMEOUT_MS,360000);
 assert.equal((await runtime()).lock_wait_seconds,30);
 await authService.register({email:'lock-http-'+mode+'@example.com',password:'synthetic-e2e-password',display_name:'Synthetic lock user'});
 try {
  if(mode==='cancel-release') {
   phase='cancel_then_release';
   const conversation=await chatService.createConversation('Synthetic cancelled release');
   await control('hold');const start=Date.now();let scheduled=false;let cancellation;
   const result=await consume(conversation.id,'synthetic-cancel-release',()=>{
    if(!scheduled){scheduled=true;cancellation=waitForGate()
      .then(()=>chatService.cancelGeneration(conversation.id,'synthetic-cancel-release'))
      .then(()=>control('release'));}
   });
   await cancellation;const state=await runtime();
   results.cancel_release={elapsed_ms:Date.now()-start,
    terminal:result.kinds.includes('cancelled')?'cancelled':result.kinds.includes('done')?'done':'missing',
    mock_dispatches:state.mock_dispatches,gate_cancel_context_present:state.gate_cancel_context_present};
   assert.equal(state.mock_dispatches,0);
   assert.ok(result.kinds.includes('cancelled'));
   await authService.deleteAccount();
   console.log(JSON.stringify({status:'passed',ai:'mocked',native_device:false,results}));return;
  }
  // Exactly one real 30-second gateway wait; the provider transport remains mocked.
  phase='timeout';
  let conversation=await chatService.createConversation('Synthetic timeout');
  await control('hold');let start=Date.now();
  let result=await consume(conversation.id,'synthetic-timeout');
  let elapsed=Date.now()-start;
  assert.ok(elapsed>=29000 && elapsed<45000);
  assert.ok(result.kinds.includes('done'));
  assert.equal(result.response.intent_source,'graceful_error_recovery');
  assert.equal((await runtime()).mock_dispatches,0);
  results.timeout={elapsed_ms:elapsed,terminal:'done',mock_dispatches:0};
  await control('release');

  phase='queued';
  conversation=await chatService.createConversation('Synthetic queued');
  await control('hold');start=Date.now();let scheduled=false;let release;
  result=await consume(conversation.id,'synthetic-queued',()=>{
   if(!scheduled){scheduled=true;release=waitForGate().then(()=>control('release'));}
  });
  await release;
  assert.ok(result.kinds.includes('done'));
  assert.equal((await runtime()).mock_dispatches,1);
  results.queued={elapsed_ms:Date.now()-start,terminal:'done',mock_dispatches:1};

  phase='cancelled';
  conversation=await chatService.createConversation('Synthetic cancelled');
  await control('hold');start=Date.now();scheduled=false;let cancel;
  result=await consume(conversation.id,'synthetic-cancelled',()=>{
   if(!scheduled){scheduled=true;cancel=waitForGate().then(()=>chatService.cancelGeneration(conversation.id,'synthetic-cancelled'));}
  });
  await cancel;
  assert.ok(result.kinds.includes('cancelled'));
  assert.ok(!result.kinds.includes('done'));
  assert.equal((await runtime()).mock_dispatches,0);
  results.cancelled={elapsed_ms:Date.now()-start,terminal:'cancelled',mock_dispatches:0,
   gate_cancel_context_present:(await runtime()).gate_cancel_context_present};
  assert.ok(results.cancelled.elapsed_ms<3000);
  await control('release');
  assert.equal((await runtime()).blocked_outbound,0);
  phase='cleanup';
  await authService.deleteAccount();
  console.log(JSON.stringify({status:'passed',transport:'Node fetch real loopback HTTP',
   ai:'mocked',native_device:false,ai_client_timeout_ms:config.AI_REQUEST_TIMEOUT_MS,
   gateway_lock_timeout_seconds:30,results}));
 } finally {await control('release').catch(()=>undefined);}
}
const watchdog=setTimeout(()=>{console.error('Bounded mobile SSE test deadline exceeded');process.exit(1);},75000);
run().catch(error=>{console.log(JSON.stringify({status:'failed',phase,error_type:error.name,
 transport:'Node fetch real loopback HTTP',ai:'mocked',native_device:false,results}));process.exitCode=1;})
 .finally(()=>clearTimeout(watchdog));
