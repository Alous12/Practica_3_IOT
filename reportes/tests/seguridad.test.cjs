/* Comprobaciones de reglas y render en DOM minimo; no abre ni controla un navegador. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
process.env.TZ = 'America/La_Paz';
const file = process.env.DASHBOARD_HTML || path.join(__dirname, '../index.html');
const html = fs.readFileSync(file, 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1].split('/* ---------- inicio ---------- */')[0];
const base = Date.parse('2026-12-09T17:00:00Z') / 1000;
class Node {
  constructor(tag='div'){this.tagName=tag;this.children=[];this.attributes={};this.style={};this.dataset={};this.value='';this.clientWidth=600;this.isConnected=true;this._text='';this.classList={add(){},remove(){},toggle(){}};}
  set textContent(value){this._text=String(value);this.children=[];}
  get textContent(){return this._text+this.children.map(x=>x.textContent).join(' ');}
  set innerHTML(value){this._html=value;this.children=[];}
  get innerHTML(){return this._html||'';}
  setAttribute(key,value){this.attributes[key]=String(value);}
  removeAttribute(key){delete this.attributes[key];}
  appendChild(node){this.children.push(node);return node;}
  addEventListener(){}
  getBoundingClientRect(){return {left:0,top:0,width:600,height:200};}
}
function setup(){
  const nodes=new Map();
  const doc={getElementById(id){if(!nodes.has(id))nodes.set(id,new Node());return nodes.get(id);},createElement:t=>new Node(t),createElementNS:(_,t)=>new Node(t),createTextNode(t){const n=new Node('#text');n.textContent=t;return n;},querySelectorAll:()=>[],querySelector:()=>new Node()};
  class Clock extends Date {constructor(...args){super(...(args.length?args:[(base+600)*1000]));}static now(){return (base+600)*1000;}}
  const c={document:doc,window:{addEventListener(){},innerWidth:1280},Date:Clock,console,requestAnimationFrame:fn=>fn(),localStorage:{getItem(){return null;},setItem(){}},history:{replaceState(){}},location:{search:'',hash:''},URL,URLSearchParams,AbortController,performance:{now:()=>0},setTimeout:()=>1,clearTimeout(){}};
  vm.createContext(c);vm.runInContext(script,c,{timeout:5000});
  return c;
}
function reading(t=0, extra={}){return {tipo:'lectura',epoch:base+t,fecha:new Date((base+t)*1000).toISOString(),seq:100+t/60,uptime_s:1000+t,puerta:'cerrada',laser:'encendido',modo:'automatico',barrera:'libre',alarma:'apagada',sensor_listo:true,rssi:-60,...extra};}
function event(t,extra){return {epoch:base+t,fecha:new Date((base+t)*1000).toISOString(),...extra};}
function report(){const registros=Object.fromEntries(['lectura','puerta','modo','alarma','laser','corte','deteccion'].map(k=>[k,[]]));for(let t=0;t<=600;t+=60)registros.lectura.push(reading(t));return {thing:'vigilante-123456',desde:new Date(base*1000).toISOString(),hasta:new Date((base+600)*1000).toISOString(),generado:new Date((base+600)*1000).toISOString(),registros,truncado:{},ultima_lectura:registros.lectura.at(-1)};}
function text(c,page,data){c.S.datos=data;return c.P[page]().map(n=>n.textContent).join(' ');}

test('vigilancia completa con lecturas continuas y condiciones conocidas',()=>{const c=setup(),a=c.analizarSeguridad(report());assert.equal(a.sumas.vigilancia,600);assert.equal(a.sinEvidencia,0);assert.equal(a.cobertura,100);assert.equal(a.calidad.faltantes,0);});
test('sin lecturas, un cero de eventos no se interpreta como proteccion',()=>{const c=setup(),d=report();d.registros.lectura=[];const a=c.analizarSeguridad(d);assert.equal(a.sinEvidencia,600);assert.equal(c.tiempoObservado(a,a.tiempos.laser,'laser'),'—');assert.match(text(c,'actividad',d),/No hay evidencia temporal/);});
test('el ultimo estado fuera del rango no se extrapola al historial',()=>{const c=setup(),d=report();d.registros.lectura=[];d.ultima_lectura=reading(1200);assert.equal(c.analizarSeguridad(d).observados,0);});
test('extremo inicial sin lecturas se muestra como desconocido',()=>{const c=setup(),d=report();d.registros.lectura=d.registros.lectura.filter(r=>r.epoch>=base+300);const a=c.analizarSeguridad(d);assert.equal(a.sinEvidencia,300);assert.equal(a.observados,300);});
test('hueco largo y extremo final no se rellenan con el ultimo estado',()=>{const c=setup(),d=report();d.registros.lectura=[reading(0),reading(60),reading(600)];const a=c.analizarSeguridad(d);assert.equal(a.observados,60);assert.equal(a.sinEvidencia,540);assert.equal(a.calidad.huecos.length,1);});
test('falta de un campo de laser no se presenta como cero segundos apagado',()=>{const c=setup(),d=report();d.registros.lectura.forEach(r=>delete r.laser);const a=c.analizarSeguridad(d);assert.equal(c.tiempoObservado(a,0,'laser'),'—');assert.equal(a.sumas.incompleto,600);});
test('apertura por voz es un evento a revisar, no autorizacion inferida',()=>{const c=setup(),d=report();d.registros.puerta=[event(120,{puerta:'abierta',anterior:'cerrada',origen:'voz'}),event(240,{puerta:'cerrada',anterior:'abierta',origen:'edge'})];d.registros.lectura.forEach(r=>{if(r.epoch>=base+120&&r.epoch<base+240)r.puerta='abierta';});const a=c.analizarSeguridad(d);assert.equal(a.aperturas.length,1);assert.equal(a.tiempos.abierta,120);assert.match(text(c,'puerta',d),/Esperado: 0/);assert.match(text(c,'actividad',d),/Se reportó la puerta abierta/);});
test('puerta abierta en lecturas alerta aunque no haya evento de apertura en rango',()=>{const c=setup(),d=report();d.registros.lectura.forEach(r=>r.puerta='abierta');assert.equal(c.analizarSeguridad(d).aperturas.length,0);assert.match(text(c,'puerta',d),/Hay lecturas con la puerta abierta/);});
test('modo manual no se penaliza como respuesta automatica ausente',()=>{const c=setup(),d=report();d.registros.corte=[event(120,{modo:'manual',bloqueo:false,puerta:'cerrada',alarma:'apagada'})];const a=c.analizarSeguridad(d);assert.equal(a.cortes[0].categoria,'manual');assert.doesNotMatch(text(c,'bloqueos',d),/0 \/ 0/);});
test('cortes reconstruidos se separan de la evaluacion individual',()=>{const c=setup(),d=report();d.registros.corte=[event(120,{modo:'bloqueo',bloqueo:true,puerta:'cerrada',alarma:'encendida',reconstruido:true})];assert.equal(c.analizarSeguridad(d).cortes[0].categoria,'agrupado');});
test('respuesta completa e incompleta se distinguen por estados reportados',()=>{const c=setup(),d=report();d.registros.corte=[event(120,{modo:'bloqueo',bloqueo:true,puerta:'cerrada',alarma:'encendida'}),event(240,{modo:'automatico',bloqueo:false,puerta:'abierta',alarma:'apagada'})];const a=c.analizarSeguridad(d);assert.equal(a.cortes[0].categoria,'completa');assert.equal(a.cortes[1].categoria,'revisar');});
test('corte sin informacion suficiente no se declara respuesta fallida',()=>{const c=setup(),d=report();d.registros.corte=[event(120,{modo:'automatico'})];assert.equal(c.analizarSeguridad(d).cortes[0].categoria,'desconocido');});
test('fuente no solicitada se distingue de una lista vacia',()=>{const c=setup(),d=report();delete d.registros.puerta;const a=c.analizarSeguridad(d);assert.equal(c.cantidad(a,'puerta',0),'—');assert.equal(c.fuenteParcial(a,['puerta']),true);});
test('reinicio aparente separa contadores y no crea perdidas falsas',()=>{const c=setup(),d=report();d.registros.lectura=[reading(0,{seq:100,uptime_s:1000}),reading(60,{seq:101,uptime_s:1060}),reading(120,{seq:1,uptime_s:5}),reading(180,{seq:2,uptime_s:65})];const q=c.analizarSeguridad(d).calidad;assert.equal(q.reinicios,1);assert.equal(q.faltantes,0);assert.equal(q.repetidos,0);});
test('datos fuera de orden no se certifican como integridad correcta',()=>{const c=setup(),d=report();d.registros.lectura=[reading(0,{seq:100}),reading(60,{seq:102,uptime_s:1120}),reading(120,{seq:101,uptime_s:1060}),reading(180,{seq:103,uptime_s:1180})];const q=c.analizarSeguridad(d).calidad;assert.equal(q.ordenDudoso,1);assert.equal(q.cobertura,null);assert.equal(q.reinicios,0);});
test('ausentes y repetidos se cuentan dentro de una misma secuencia',()=>{const c=setup(),d=report();d.registros.lectura=[reading(0,{seq:100}),reading(60,{seq:101}),reading(120,{seq:104}),reading(180,{seq:104})];const q=c.analizarSeguridad(d).calidad;assert.equal(q.faltantes,2);assert.equal(q.repetidos,1);assert.equal(q.cobertura,60);});
test('truncamiento impide certificar cobertura de secuencias',()=>{const c=setup(),d=report();d.truncado.lectura=true;const a=c.analizarSeguridad(d);assert.equal(a.calidad.evaluable,false);assert.match(text(c,'actividad',d),/evidencia del rango está incompleta/);});
test('tiempos de condiciones simultaneas no duplican las horas del grafico',()=>{const c=setup(),d=report();d.registros.lectura.forEach(r=>{r.modo='manual';r.laser='apagado';r.barrera='inactiva';});const a=c.analizarSeguridad(d);assert.equal(a.tiempos.manual,600);assert.equal(a.tiempos.laser,600);assert.equal(Object.values(a.sumas).reduce((x,y)=>x+y,0),600);});
test('generado limita el extremo futuro del rango',()=>{const c=setup(),d=report();d.hasta=new Date((base+86400)*1000).toISOString();assert.equal(c.analizarSeguridad(d).total,600);});
test('filtros de fecha y hora locales conservan segundos y enlaces antiguos',()=>{const c=setup();assert.equal(c.aUTC('2026-12-09T13:05:01',false),'2026-12-09T17:05:01');assert.equal(c.aUTC('2026-12-09',true),'2026-12-10T03:59:59');});
test('consulta del formulario envia el Thing y las horas convertidas a UTC',async()=>{const c=setup();let requested=null;c.$('api').value='https://example.invalid/';c.$('thing').value='vigilante-123456';c.$('desde').value='2026-12-09T13:05:01';c.$('hasta').value='2026-12-09T14:05:27';c.fetch=url=>{requested=new URL(url);return Promise.resolve({ok:true,json:()=>Promise.resolve(report())});};c.consultar(false);await new Promise(resolve=>setImmediate(resolve));assert.equal(requested.searchParams.get('thing'),'vigilante-123456');assert.equal(requested.searchParams.get('desde'),'2026-12-09T17:05:01');assert.equal(requested.searchParams.get('hasta'),'2026-12-09T18:05:27');assert.equal(c.S.error,null);});
test('rango invertido se explica antes de consultar la API',()=>{const c=setup();let requested=false;c.$('api').value='https://example.invalid/';c.$('thing').value='vigilante-123456';c.$('desde').value='2026-12-09T14:00:00';c.$('hasta').value='2026-12-09T13:00:00';c.fetch=()=>{requested=true;};c.consultar(false);assert.equal(requested,false);assert.match(c.S.error,/Desde debe ser anterior/);});
test('un apagado de alarma breve no se etiqueta falsa alarma ni justifica el umbral',()=>{const c=setup(),d=report();d.registros.alarma=[event(120,{alarma:'encendida',origen:'edge'}),event(130,{alarma:'apagada',origen:'voz'})];const t=text(c,'bloqueos',d);assert.doesNotMatch(t,/posible falsa alarma|umbral.*bien elegido|demasiado sensible/);assert.match(t,/no se clasifican como falsas por su duración/);});
test('las cinco pantallas renderizan con datos completos y vacios sin navegador',()=>{const c=setup(),d=report();for(const name of Object.keys(c.P)){assert.ok(text(c,name,d).length>0);const empty=report();Object.keys(empty.registros).forEach(k=>empty.registros[k]=[]);assert.ok(text(c,name,empty).length>0);}});
test('datos de ejemplo mantienen estados de lectura coherentes con eventos',()=>{const c=setup(),d=c.datosDeEjemplo();assert.ok(d.registros.lectura.every(r=>Number.isSafeInteger(r.seq)&&r.sensor_listo===true));for(const name of Object.keys(c.P))assert.ok(text(c,name,d).length>0);});

module.exports={setup,report,reading,html};
