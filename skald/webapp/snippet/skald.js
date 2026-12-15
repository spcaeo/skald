/* Skald: docs/INTEGRATIONS.md "The script tag". First-party ID; never reads a field's value. */
((w,d,n)=>{
if((w.skald||0).on)return;// loaded twice
var IDS=1,CK=0,S=d.currentScript,L=location,H=history,Q=(w.skald&&w.skald.q)||[],LS,SS,T;
try{LS=w.localStorage;SS=w.sessionStorage}catch{}
if(n.doNotTrack=="1"||w.doNotTrack=="1"||n.globalPrivacyControl){w.skald=()=>null;return}
var lc=s=>String(s||"").toLowerCase(),ga=(el,k)=>el.getAttribute(k),A=k=>S&&ga(S,"data-"+k),
on=(t,e,f,c)=>t.addEventListener(e,f,c),bare=h=>lc(h).replace(/^www\./,""),
END=A("endpoint")||ep(),SITE=lc(A("site")),ok=A("consent")!="required",
SH=A("share-subdomains")=="true",CL=A("clarity")=="true",LD=lc(A("link-domains")).split(/\s*,\s*/),K="skald.vid",
vid,from,last,CT,t0=Date.now(),seen=[],
CAL={event_type_viewed:"open",date_and_time_selected:"time_selected",event_scheduled:"booked"},
tok=v=>lc(v).replace(/[^a-z0-9_.:-]+/g,"_").replace(/^[^a-z0-9]+/,"").slice(0,60),
ends=(h,m)=>!!m&&(h==m||h.slice(-m.length-1)=="."+m),OK=/^skv_[\w-]{22}$/,P=new URLSearchParams(L.search),IN=P.get("skv"),RH="";
try{RH=lc(new URL(d.referrer).hostname)}catch{}
// shared in Skald (beacon.share_subdomains)? the answer, kept a day
var F=[],AK;try{F=LS.getItem("skald.sh").split("|")}catch{}
AK=IDS&&!SH&&!(F[1]<=t0&&t0-F[1]<864e5);SH=SH||!AK&&F[0]=="1";
// post beside the script
function ep(m){m=S&&/^(https?:\/\/[^/]+)(.*)\/traffic-js\/[^/?#]*/.exec(S.src);return(m?(m[1]==L.origin?"":m[1])+m[2]:"")+"/traffic-beacon"}
// ?skv=<id> from another of your domains: adopt it, drop it from the address
if(OK.test(IN)&&(A("accept-id")=="true"||LD.some(m=>ends(RH,m)))){P.delete("skv");P+="";try{H.replaceState(H.state,"",L.pathname+(P&&"?"+P)+L.hash)}catch{}}else IN=0;
// Cookie domain: data-site if it holds this host, else 2 labels (3 after co.uk etc)
function dom(){var h=L.hostname,p=h.split(".");if(ends(h,SITE))return SITE;
if(p.length<2||/^[\d.]+$|:/.test(h))return"";
return p.slice(/^(co|com|net|org|gov|ac|edu)\.[a-z]{2}$/.test(p.slice(-2).join("."))?-3:-2).join(".")}
function ck(v,age){var m=dom();d.cookie="skald_vid="+v+";path=/;max-age="+age+(m?";domain="+m:"")+";samesite=lax;secure"}
var make=()=>"skv_"+btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(16)))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
function id(){if(!IDS||!ok)return null;if(vid)return vid;
var c=(SH||AK)&&(d.cookie.match(/\bskald_vid=(skv_[\w-]{22})/)||[])[1],l;
try{l=LS.getItem(K)}catch{}
try{vid=IN||c||(OK.test(l)?l:make());LS.setItem(K,vid)}catch{}
if(vid&&SH)ck(vid,34560000);return vid||null}
function drop(){vid=from=last=IN=CT=null;try{LS.removeItem(K);SS.removeItem("skald.src")}catch{}if(SH)ck("",0)}
// the visit's source: referring site, utm_ tags, the ad click's kind (its ID with CK=1)
function src(){if(from)return from;
var Y=new URLSearchParams(L.search),g=k=>lc(Y.get("utm_"+k)).slice(0,60),o=[bare(RH),g("source"),g("medium"),g("campaign"),
"gclid gbraid wbraid msclkid fbclid li_fat_id ttclid twclid".split(" ").find(k=>Y.get(k))||""];
if(o[0]==bare(L.hostname))o[0]="";if(o[4]&&CK)o[4]+=":"+Y.get(o[4]).slice(0,250);
try{if(o.join(""))SS.setItem("skald.src",JSON.stringify(o));else{var x=SS.getItem("skald.src")||" ";o=x[0]=="["?JSON.parse(x):x.split(" ")}}catch{}
return from=o}
function go(e,i){if(!ok||!e||d.prerendering)return;
var x=w.innerWidth,v=id(),o=src(),j,b={e:e,p:L.pathname.slice(0,300),
vw:x<480?"xs":x<768?"sm":x<1024?"md":x<1440?"lg":"xl",t:Math.min(86400,Math.max(0,Math.round((Date.now()-t0)/1e3)))};
if(i=tok(i))b.id=i;["r","u","m","c","k"].forEach((f,n)=>o[n]&&(n<2||e=="page_view")&&(b[f]=o[n]));if(v)b.v=v;j=JSON.stringify(b);
if(AK&&e=="page_view")try{fetch(END,{method:"POST",body:j,keepalive:!0,credentials:"omit"}).then(r=>{if(r.ok){var s=r.headers.get("x-skald-sh")=="1";
try{LS.setItem("skald.sh",+s+"|"+Date.now())}catch{}if(s){SH=1;vid&&ck(vid,34560000)}else if(F[0]=="1")ck("",0)}}).catch(()=>0);AK=0;return}catch{}
try{if(n.sendBeacon(END,new Blob([j],{type:"text/plain"})))return}catch{}
try{fetch(END,{method:"POST",body:j,keepalive:!0}).catch(()=>0)}catch{}}
// a page the browser loads ahead (prerender) sends nothing until it is shown (#62)
function pv(){if(d.prerendering)return on(d,"prerenderingchange",pv,{once:!0});if(!ok||L.pathname==last)return;last=L.pathname;t0=Date.now();seen=[];go("page_view");clearTimeout(T);T=setTimeout(scan,50)}
var once=(k,e)=>{if(ok&&!seen.includes(k)){seen.push(k);go(e)}},nf=()=>d.querySelector('[data-skald="404"]')&&once(404,"404_view"),
scan=()=>{em();nf()};
function tag(u){var v=id(),h=lc(u.hostname),p=u.searchParams,ch=0;if(!v)return"";
if(ends(h,"calendly.com")&&!p.get("utm_content")){p.set("utm_content",v);ch=1}
if((ends(h,"neetocal.com")||LD.some(m=>ends(h,m)))&&!p.get("skv")){p.set("skv",v);ch=1}return ch?u.href:""}
// SKALD-97: with data-clarity="true" (opt-in), Microsoft Clarity on the page gets the ID as its skald_vid tag, once
function em(){if(!id())return;if(!CT&&CL&&w.clarity)try{w.clarity("set","skald_vid",vid);CT=1}catch{}
d.querySelectorAll('iframe[src*="calendly.com"],[data-url*="calendly.com"],iframe[src*="neetocal.com"]').forEach(f=>{
var k=f.tagName=="IFRAME"?"src":"data-url",x;try{x=tag(new URL(ga(f,k),L.href))}catch{}if(x)f.setAttribute(k,x)})}
// SKALD-67: a typed field or a data-skald mark makes a form (docs/BEACON.md)
var TY="input:not([type]),input[type=''],textarea,"+"text email tel number url password date time month week datetime-local".replace(/\S+/g,"input[type=$&]").replace(/ /g,","),
dg=el=>lc(el&&el.getAttribute&&ga(el,"formmethod"))=="dialog";
function form(t,f,k){f=t&&t.tagName!="FORM"&&t.form;while(!f&&t&&t.tagName!="FORM")t=t.parentNode;f=f||t;k=f&&ga(f,"data-skald");
return f&&k!="off"&&ga(f,"role")!="search"&&(k||lc(ga(f,"method"))!="dialog"&&f.querySelector(TY))?f:null}
var pa=u=>{try{return u&&(u=new URL(u,L.href),u.origin==L.origin&&u.pathname.split("/").filter(x=>x&&!/[\d@%]|.{25}/.test(x)).join("/"))}catch{}},
fe=(f,s,k)=>go(((k=ga(f,"data-skald"))=="signup"||s=="submit"&&/^(contact|waitlist)$/.test(k)?k:"form")+"_"+s,
[ga(f,"id"),ga(f,"name"),ga(f,"aria-label"),k,pa(ga(f,"action")||ga(f,"data-endpoint")),lc(ga(f,"class")).trim().split(/\s/)[0]].map(tok).find(x=>x)||"form");
on(d,"focusin",ev=>{var f=!dg(ev.target)&&form(ev.target);if(f&&!seen.includes(f)){seen.push(f);fe(f,"start")}},!0);
on(d,"submit",ev=>{var f=!dg(ev.submitter)&&form(ev.target);if(f)fe(f,"submit")},!0);
on(d,"click",ev=>{var el,a,c,u,x;
for(el=ev.target;el&&el.getAttribute;el=el.parentNode){c=c||ga(el,"data-skald-cta");if(!a&&el.tagName=="A"&&el.href)a=el}
if(c)go("cta_click",c);if(!a)return;try{u=new URL(a.href,L.href)}catch{return}
x=u.protocol;if(x=="tel:")return go("tel_click");if(x=="mailto:")return go("mailto_click");
if(!/^https?:$/.test(x)||u.hostname==L.hostname)return;
x=tag(u);if(x)a.href=x;go("outbound_click",bare(u.hostname))},!0);
on(w,"message",ev=>{var o=ev.origin,m=ev.data||{},t=m.type,c=/^calendly\./.test(m.event)&&CAL[m.event.slice(9)];
if(o=="https://calendly.com")go(c&&"calendly_"+c);
else if(o=="https://app.cal.com")go(t=="linkReady"?"cal_open":/^bookingSuccessful/.test(t)&&"cal_booked");
else if(/^https:\/\/[\w-]+\.neetocal\.com$/.test(o))/height|host_probe/.test(t)?once(o,"neetocal_open"):go(t=="slot_selected"?"neetocal_time_selected":t=="booking_confirmed"&&"neetocal_booked");
else if(/^https:\/\/meetings(-\w+)?\.hubspot\.com$/.test(o)&&(m.meetingBookSucceeded||m.meetingsPayload))go("hubspot_meeting_booked")});
["pushState","replaceState"].forEach(k=>{var f=H[k];H[k]=function(){f.apply(this,arguments);pv()}});
// back/forward; a page restored from the back-forward cache is opened again
on(w,"popstate",pv);on(w,"pageshow",e=>{if(e.persisted){last=null;pv()}});
on(d,"copy",()=>once("c","copy_text"));
on(w,"scroll",()=>w.scrollY+w.innerHeight>=.75*d.documentElement.scrollHeight&&once("s","scroll_75"),{passive:!0});
new MutationObserver(()=>{clearTimeout(T);T=setTimeout(scan,50)}).observe(d.documentElement,{childList:!0,subtree:!0});
function api(c,a,b){if(c=="id")return id();
if(c=="consent"){if(ok=!!a){pv();em()}else drop();return}
if(c=="track")return go(tok(a),b&&b.id);go(tok(c),a)}
(w.skald=api).on=1;pv();Q.forEach(q=>api(...q));
d.readyState=="loading"?on(d,"DOMContentLoaded",scan):em();
})(window,document,navigator);
