// 운영자 전용 방문 통계 화면. 이 HTML에는 데이터가 없고, 비밀 열쇠가 맞을 때만 /admin/data 가 내용을 준다.
export const ADMIN_HTML = `<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>방문 통계 (운영자 전용)</title>
<style>
*{box-sizing:border-box;margin:0}[hidden]{display:none!important}
body{font-family:-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;color:#1d2433;background:#f5f6f8;line-height:1.55;word-break:keep-all;overflow-wrap:anywhere}
main{max-width:820px;margin:0 auto;padding:20px 16px 48px}
h1{font-size:21px}h2{font-size:16px;margin-bottom:10px}
.sub{font-size:13px;color:#5f6775}
section,form{background:#fff;border:1px solid #e3e6eb;border-radius:12px;padding:16px;margin-top:14px}
input{width:100%;font:inherit;padding:11px 12px;border:1px solid #c4cad4;border-radius:9px;margin:10px 0}
button,.btn{font:inherit;font-size:14px;min-height:42px;padding:8px 15px;border:1px solid #c4cad4;border-radius:9px;background:#fff;color:#1d2433;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}
button.on,button.pri{background:#17213f;border-color:#17213f;color:#fff}
.row{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.num{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}
.num b{display:block;font-size:25px;line-height:1.25;font-variant-numeric:tabular-nums}
.num span{font-size:13px;color:#5f6775}
.bar{display:grid;grid-template-columns:112px 1fr 44px;gap:10px;align-items:center;font-size:14px;padding:5px 0}
.bar i{display:block;height:12px;border-radius:4px;background:#2a5bd0;min-width:2px}
.bar b{text-align:right;font-variant-numeric:tabular-nums}
ul{list-style:none;padding:0}li{padding:9px 0;border-top:1px solid #eceef2;font-size:14px;display:flex;gap:12px;justify-content:space-between}
li:first-child{border-top:0}li b{white-space:nowrap;font-variant-numeric:tabular-nums}li small{display:block;color:#5f6775;font-size:12.5px}
#err{color:#b3261e;font-size:14px}
@media(min-width:640px){.num{grid-template-columns:repeat(4,1fr)}}
</style></head><body><main>
<h1>방문 통계</h1><p class="sub">운영자만 볼 수 있는 화면입니다.</p>
<form id="f" hidden><label for="k">비밀 열쇠</label><input id="k" type="password" autocomplete="current-password"><button class="pri">열기</button></form>
<p id="err" role="alert"></p>
<div id="app" hidden>
<div class="row" id="days"><button data-d="1">오늘</button><button data-d="7">최근 7일</button><button data-d="30">최근 30일</button><button data-d="90">최근 90일</button></div>
<section><div class="num" id="num"></div></section>
<section><h2>어디서 들어왔나요</h2><div id="src"></div></section>
<section><h2>많이 본 페이지</h2><ul id="pages"></ul></section>
<section><h2>날짜별 방문자</h2><div id="daily"></div></section>
<section><h2>최근 방문</h2><ul id="recent"></ul></section>
<section><h2>최근 댓글</h2><ul id="cm"></ul></section>
<section><h2>내 접속 제외</h2><p class="sub">집계에서 빼고 싶은 휴대폰·컴퓨터의 브라우저에서 한 번씩 눌러 주세요.</p>
<div class="row"><a class="btn" href="https://sportshannun.com/?stats=off">이 기기 제외하기</a><a class="btn" href="https://sportshannun.com/?stats=on">다시 집계하기</a></div></section>
<div class="row"><button id="out">이 기기에서 열쇠 지우기</button></div>
</div></main>
<script>
var $=function(i){return document.getElementById(i)},K='statsKey',days=7,titles={};
var SRC={naver:'네이버 검색',naver_etc:'네이버 기타',google:'구글',daum:'다음',bing:'빙',sns:'SNS·메신저',direct:'직접 접속',other:'기타 사이트',internal:'사이트 안 이동',bot:'검색 로봇'};
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function name(p){if(titles[p])return titles[p];if(p=='/')return '홈';var m={'/search.html':'검색','/about.html':'사이트 소개','/privacy.html':'개인정보 처리방침','/category/issues.html':'스포츠 이슈','/category/schedule.html':'경기 일정','/category/soccer.html':'축구','/category/baseball.html':'야구','/category/basket-volley.html':'농구·배구','/category/esports.html':'e스포츠'};return m[p]||p}
function li(box,main,small,right){var l=el('li'),d=el('div',null,main);if(small)d.append(el('small',null,small));l.append(d);if(right!=null)l.append(el('b',null,right));box.append(l)}
function bars(box,rows){box.textContent='';var mx=Math.max.apply(null,rows.map(function(r){return r[1]}).concat([1]));rows.forEach(function(r){var b=el('div','bar'),w=el('div'),i=el('i');i.style.width=(r[1]/mx*100)+'%';w.append(i);b.append(el('span',null,r[0]),w,el('b',null,r[1]));box.append(b)});if(!rows.length)box.append(el('p','sub','아직 기록이 없어요.'))}
function draw(d){
 $('app').hidden=false;$('f').hidden=true;$('err').textContent='';
 document.querySelectorAll('#days button').forEach(function(b){b.className=b.dataset.d==days?'on':''});
 $('num').textContent='';[['방문자',d.visitors],['본 페이지',d.pageviews],['공감',d.reactions],['댓글',d.comments]].forEach(function(n){var c=el('div');c.append(el('span',null,n[0]),el('b',null,n[1]));$('num').append(c)});
 bars($('src'),d.sources.map(function(s){return [SRC[s.src]||s.src,s.n]}));
 if(d.bots)$('src').append(el('p','sub','검색 로봇 방문 '+d.bots+'회는 방문자 수에서 뺐어요.'));
 bars($('daily'),d.daily.map(function(x){return [x.day.slice(5).replace('-','월 ')+'일',x.n]}));
 $('pages').textContent='';d.pages.forEach(function(p){li($('pages'),name(p.path),null,p.n+'명')});if(!d.pages.length)$('pages').append(el('p','sub','아직 기록이 없어요.'));
 $('recent').textContent='';d.recent.forEach(function(r){li($('recent'),name(r.path),'방문자 '+r.v+' · '+(SRC[r.src]||r.src)+(r.ref?' ('+r.ref+')':'')+' · '+(r.device=='m'?'모바일':'PC'),r.kst.slice(5,16))});if(!d.recent.length)$('recent').append(el('p','sub','아직 기록이 없어요.'));
 $('cm').textContent='';d.latestComments.forEach(function(c){li($('cm'),c.body,c.nick+' · '+name('/p/'+c.slug+'.html'),c.kst.slice(5,16))});if(!d.latestComments.length)$('cm').append(el('p','sub','아직 댓글이 없어요.'));
}
function ask(m){$('app').hidden=true;$('f').hidden=false;$('err').textContent=m||''}
function load(){var k=localStorage.getItem(K);if(!k)return ask();
 fetch('/admin/data?days='+days,{headers:{Authorization:'Bearer '+k}}).then(function(r){if(r.status==401){localStorage.removeItem(K);ask('열쇠가 맞지 않아요.');return}if(!r.ok)throw 0;return r.json().then(draw)}).catch(function(){$('err').textContent='불러오지 못했어요. 잠시 후 다시 열어 주세요.'})}
$('f').addEventListener('submit',function(e){e.preventDefault();localStorage.setItem(K,$('k').value.trim());$('k').value='';load()});
$('days').addEventListener('click',function(e){var d=e.target.dataset.d;if(d){days=+d;load()}});
$('out').addEventListener('click',function(){localStorage.removeItem(K);ask()});
if(location.hash.indexOf('#key=')==0){localStorage.setItem(K,location.hash.slice(5));history.replaceState(null,'','/admin')}
fetch('https://sportshannun.com/search.json').then(function(r){return r.json()}).then(function(a){a.forEach(function(x){if(x.t=='p')titles['/'+x.u]=x.ti})}).catch(function(){}).then(load);
</script></body></html>`;
