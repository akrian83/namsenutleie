#!/usr/bin/env python3
"""Bygger namsenutleie.no som statisk nettsted (dist/) og en én-fils forhåndsvisning (preview/index.html)."""
import os
import hashlib, re, shutil, html, zipfile, json, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
DOMAIN = "https://www.namsenutleie.no"
SHOP = "https://namsen-utleie.booqableshop.com"
SHOP_VOGN = SHOP + "/products/adria-altea-522-m-3-koyer"
NB = "\u00a0"
BASE = os.environ.get("SITE_BASE", "").rstrip("/")  # f.eks. "/namsenutleie" ved test på github.io
SHOP_P = SHOP + "/products/"
WIX = "https://static.wixstatic.com/media/"
BQ = "https://content.booqablecdn.com/uploads/59647ca9ef31fb77bc74ed95fc675be5/photo/photo/"
# lokalt filnavn -> kilde. Hentes én gang av fetch-images.sh og lagres i images/.
IMAGES = {
    "snoskuter-hero.jpg": WIX + "fcca76_0763720b8c004f38adf46616ff1198a3~mv2.jpeg",
    "adria-eksterior-1.jpg": WIX + "fcca76_e4ff55a4c86b4eacba7f2e4e50ad6335~mv2.jpg",
    "adria-eksterior-2.jpg": WIX + "fcca76_637696227d964964a059dca22c9a4ce3~mv2.jpg",
    "adria-eksterior-3.jpg": WIX + "fcca76_e2e605eae9bf41de806890cb89f20763~mv2.jpg",
    "adria-eksterior-4.jpg": WIX + "fcca76_0f980ecfc2794ceaa837dad039db092b~mv2.jpg",
    # adria-eksterior-5.jpg: lokalt bilde (ikke på Wix) – ligger i images/
    "adria-interior-1.jpg": WIX + "fcca76_822f3fe4449e48af8679467504222baa~mv2.jpg",
    "adria-interior-2.jpg": WIX + "fcca76_4f264f7bc7f8478bae3b959468ee1897~mv2.jpg",
    "adria-interior-3.jpg": WIX + "fcca76_46db76e4f102430eab62807a63f9f028~mv2.jpg",
    "adria-interior-4.jpg": WIX + "fcca76_4c391daafe11426d835108dc2790c87c~mv2.jpg",
    "adria-interior-5.jpg": WIX + "fcca76_43382aaf37fb4bcd861e69f44bdc9aee~mv2.jpg",
    "adria-interior-6.jpg": WIX + "fcca76_1342e13ea0704ebebdb81e3177517f27~mv2.jpg",
    "adria-interior-7.jpg": WIX + "fcca76_d60fd7d69fff448995cfe270fd6b3cc3~mv2.jpg",
    "polaris-sks.jpg": BQ + "f45aefd1-b529-4f1c-bcc1-68490b3839df/polaris-800-sks.jpeg",
    "polaris-rmk.jpg": BQ + "80e0c6dc-03fd-4e4d-b6a6-0432120728d5/polaris-850-pro-rmk.jpeg",
    "henger-side.jpg": WIX + "fcca76_2bfe0e41809c43bdbd4d40407b36994d~mv2.jpeg",
    "henger.jpg": BQ + "fdd4f653-6222-4f94-8182-f865110a1839/henger-innside.jpeg",
}

# slug -> (hash-navn i forhåndsvisning, menynavn)
PAGES = {
    "": ("hjem", "Hjem"),
    "utleie": ("utleie", "Utleie"),
    "adria-altea-552-pk-galleri": ("campingvogn", "Campingvogn"),
    "snoskuter": ("snoskuter", "Snøskuter"),
    "henger": ("henger", "Henger"),
    "racing-simulator": ("racing-simulator", "Racing-simulator"),
    "hytte": ("hytte", "Hytte"),
    "om-oss": ("om-oss", "Om oss"),
    "kontakt": ("kontakt", "Kontakt"),
    "vilkar": ("vilkar", "Vilkår"),
    "personvern": ("personvern", "Personvern"),
}
MAIN_NAV = ["", "utleie", "om-oss", "kontakt", "vilkar"]
SUB_NAV = ["hytte", "snoskuter", "henger", "adria-altea-552-pk-galleri", "racing-simulator"]
# Utkast: bygges bare i forhåndsvisningen, ikke på det publiserte nettstedet.
# Fjern sluggen herfra når siden skal ut. Bildene ligger i utkast-bilder/ (ikke i git) til da.
DRAFT = {"racing-simulator"}  # Simulatoren er deaktivert foreløpig (Andreas 10.12). Fjern herfra for å slå den på igjen.
# Sider som åpner med en fullskjerms bildescene (menyen legges over bildet).
HERO = {"", "adria-altea-552-pk-galleri", "snoskuter", "henger", "racing-simulator", "hytte"}

CSS = """
:root{
  /* Stil: mørk granskog og varm sand. Fullskjerms bildescener med korte setninger, rolige flater imellom. */
  --snow:#f5f0e8; --paper:#fbf8f3; --ink:#1f2a24; --muted:#58645d; --line:#ddd3c4;
  --brand:#1d4a3b; --deep:#14281f; --on-deep:#f3ead9; --on-deep-muted:#cdc1ab; --sand:#e6cfb3; --signal:#a8481a;
  --btn:#1d4a3b; --btn-ink:#ffffff;
  --display:"Cormorant Garamond","Iowan Old Style",Georgia,serif;
  --body:"Source Sans 3",system-ui,-apple-system,"Segoe UI",sans-serif;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  color-scheme:dark; --snow:#0f1a15; --paper:#16241d; --ink:#efe7d8; --muted:#b3aa98; --line:#2c3b33;
  --brand:#a9d6c1; --deep:#0c1812; --btn:#e6cfb3; --btn-ink:#14281f; --signal:#f0a36b;}}
:root[data-theme="dark"]{
  color-scheme:dark; --snow:#0f1a15; --paper:#16241d; --ink:#efe7d8; --muted:#b3aa98; --line:#2c3b33;
  --brand:#a9d6c1; --deep:#0c1812; --btn:#e6cfb3; --btn-ink:#14281f; --signal:#f0a36b;}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--snow);color:var(--ink);font:400 1.0625rem/1.65 var(--body)}
img{max-width:100%;display:block}
a{color:var(--brand)}
a:focus-visible,.btn:focus-visible,summary:focus-visible,.strip:focus-visible{outline:3px solid var(--signal);outline-offset:3px}
h1,h2,h3{font-family:var(--display);font-weight:500;line-height:1.08;text-wrap:balance;margin:0}
h1{font-size:clamp(2.4rem,6vw,3.8rem)}
h2{font-size:clamp(1.9rem,4vw,2.8rem)}
h3{font:700 1.05rem/1.25 var(--body)}
p{margin:0;max-width:65ch}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
.stack{display:flex;flex-direction:column;gap:18px}
.site-head{background:var(--deep);color:var(--on-deep)}
.site-head.over{position:absolute;inset:0 0 auto 0;z-index:5;background:linear-gradient(rgba(8,16,12,.72),rgba(8,16,12,0))}
.site-head .wrap{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 24px;padding-top:16px;padding-bottom:16px}
.mark{font:500 1.7rem/1 var(--display);color:var(--on-deep);text-decoration:none;letter-spacing:.02em}
.mark span{color:var(--sand);font-style:italic}
nav ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:4px 20px}
.site-head nav a{color:var(--on-deep);text-decoration:none;font-weight:600;font-size:.95rem;letter-spacing:.04em;padding:6px 0;display:inline-block;border-bottom:1px solid transparent}
.site-head nav a:hover,.site-head nav a[aria-current="page"]{border-bottom-color:var(--sand)}
.subnav{background:var(--paper);border-bottom:1px solid var(--line)}
.subnav .wrap{padding-top:10px;padding-bottom:10px}
.subnav a{text-decoration:none;font-weight:600;color:var(--muted)}
.subnav a[aria-current="page"],.subnav a:hover{color:var(--brand)}
main .wrap{padding-top:40px;padding-bottom:56px}
main .scene .wrap{padding-top:0;padding-bottom:0}
.lead{font-size:1.2rem;color:var(--muted)}
.btn{display:inline-block;background:var(--btn);color:var(--btn-ink);font:600 .95rem/1 var(--body);letter-spacing:.08em;text-transform:uppercase;text-decoration:none;padding:16px 24px;border:1px solid var(--btn);border-radius:2px;align-self:flex-start}
.btn:hover{filter:brightness(1.12)}
.btn.ghost{background:transparent;color:var(--brand);border-color:var(--brand)}
.row{display:flex;flex-wrap:wrap;gap:12px;align-items:center}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:20px}
.card{background:var(--paper);border:1px solid var(--line);border-radius:2px;overflow:hidden;display:flex;flex-direction:column}
.card .body{padding:20px;display:flex;flex-direction:column;gap:10px;flex:1}
.card .btn{margin-top:auto}
.card a.cardimg{display:block;overflow:hidden}.card a.cardimg img{transition:transform .6s ease}.card a.cardimg:hover img{transform:scale(1.04)}
.card h2{font-size:1.9rem}
.price{font:600 1.1rem/1.2 var(--body);font-variant-numeric:tabular-nums;color:var(--ink)}
.tag{font:600 .78rem/1 var(--body);letter-spacing:.16em;text-transform:uppercase;color:var(--signal);max-width:none}
.price small{font:400 .95rem var(--body);color:var(--muted)}
.shot{margin:0;aspect-ratio:4/3;background:var(--line);overflow:hidden}
.shot img{width:100%;height:100%;object-fit:cover;display:block}
.cams{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:18px}
.cam{margin:0}.cam .frame{aspect-ratio:16/9;background:var(--deep);overflow:hidden}.cam iframe{width:100%;height:100%;border:0;display:block}
.cam figcaption{font-size:.9rem;color:var(--muted);margin-top:8px}
.shot.ph{display:flex;align-items:center;justify-content:center;padding:14px;text-align:center;color:var(--muted);font-size:.9rem;
  background:repeating-linear-gradient(135deg,var(--line) 0 12px,transparent 12px 24px)}
mark.todo{background:#ffe9a8;color:#5a4300;padding:1px 6px;border-radius:4px;font-size:.85em;font-weight:600}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:24px}
.panel{background:var(--paper);border:1px solid var(--line);border-radius:2px;padding:24px;display:flex;flex-direction:column;gap:12px}
dl.spec{margin:0;display:grid;grid-template-columns:auto 1fr;gap:6px 18px;font-variant-numeric:tabular-nums}
dl.spec dt{color:var(--muted)} dl.spec dd{margin:0;font-weight:600;text-align:right;overflow-wrap:anywhere}
ul.tick{margin:0;padding-left:1.1em;display:flex;flex-direction:column;gap:4px}
.tablewrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;background:var(--paper);border:1px solid var(--line);font-variant-numeric:tabular-nums}
th,td{padding:12px 14px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:.9rem;color:var(--muted)}
td.num,th.num{text-align:right;white-space:nowrap}
tr:last-child td{border-bottom:0}
.note{border-left:3px solid var(--signal);background:var(--paper);padding:16px 18px}
.terms{display:flex;flex-direction:column;gap:22px;max-width:70ch}
.terms section{display:flex;flex-direction:column;gap:8px}
.terms h2{font-size:1.7rem}

/* Bildescener */
.scene{position:relative;min-height:100svh;display:flex;align-items:flex-end;color:var(--on-deep);background:var(--deep);overflow:hidden;isolation:isolate}
.scene.half{min-height:72svh}
.scene.mid{align-items:center}
.scene>.bg{position:absolute;inset:0;z-index:-2;background:var(--deep)}
.scene>.bg img{width:100%;height:100%;object-fit:cover}
.bg.plain,.bg.ph{background:radial-gradient(120% 90% at 20% 10%,#2c5646 0,var(--deep) 70%)}
.scene::after{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(180deg,rgba(8,16,12,.5) 0,rgba(8,16,12,.12) 38%,rgba(8,16,12,.78) 100%)}
.scene>.wrap{width:100%;display:flex;flex-direction:column;gap:20px;padding-top:130px;padding-bottom:clamp(48px,11vh,120px)}
.scene .tag{color:var(--sand)}
.stmt{display:flex;flex-direction:column;font-size:clamp(2.6rem,8.4vw,6rem);font-weight:500;line-height:1;text-shadow:0 2px 36px rgba(0,0,0,.4);max-width:none}
.stmt .ln:nth-child(even){padding-left:clamp(1.2rem,13vw,10rem)}
.scene.r>.wrap{align-items:flex-end;text-align:right}
.scene.r .stmt{align-items:flex-end}
.scene.r .stmt .ln:nth-child(even){padding-left:0;padding-right:clamp(1.2rem,13vw,10rem)}
.scene .sub{font-size:1.2rem;max-width:44ch;text-shadow:0 1px 18px rgba(0,0,0,.45)}
.scene .btn{background:var(--sand);border-color:var(--sand);color:#14281f}
.scene .btn.ghost{background:transparent;color:var(--on-deep);border-color:var(--on-deep)}
.glass{background:rgba(12,22,17,.66);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);padding:24px;max-width:440px;display:flex;flex-direction:column;gap:12px;text-align:left}
.also{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;margin-top:6px;font-size:.92rem;color:var(--on-deep-muted)}
.also a{color:var(--on-deep);text-decoration:none;border:1px solid rgba(243,234,217,.45);border-radius:999px;padding:6px 14px;background:rgba(12,22,17,.45)}
.also a:hover{background:rgba(12,22,17,.75)}
.glass h3{font:500 2rem/1.05 var(--display)}
.glass dl.spec dt{color:var(--on-deep-muted)}
.glass .price,.glass .price small{color:var(--on-deep)}
@media (min-width:900px){
  .scene.split{display:grid;grid-template-columns:1fr 1fr;align-items:stretch}
  .scene.split::after{display:none}
  .scene.split>.bg{position:relative;inset:auto;z-index:auto;grid-column:2;grid-row:1;min-height:100svh}
  .scene.split>.bg img{position:absolute;inset:0}
  .scene.split.fl>.bg{grid-column:1}
  .scene.split>.wrap{grid-column:1;grid-row:1;max-width:none;margin:0;justify-content:center;padding:130px clamp(32px,6vw,96px) 80px}
  .scene.split.fl>.wrap{grid-column:2}
  .scene.split .stmt{font-size:clamp(2.6rem,5.2vw,4.8rem)}
  .scene.split.r>.wrap{align-items:flex-start;text-align:left}
  .scene.split.r .stmt{align-items:flex-start}
  .scene.split.r .stmt .ln:nth-child(even){padding-right:0;padding-left:clamp(1.2rem,6vw,5rem)}
}
.sec{padding:clamp(56px,10vw,120px) 0}
.sec.tint{background:var(--paper);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.sec>.wrap{padding-top:0!important;padding-bottom:0!important}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:30px 20px}
.facts b{display:block;font:500 clamp(2.3rem,5.5vw,3.4rem)/1 var(--display);font-variant-numeric:lining-nums;margin-bottom:8px}
.facts span{font-size:.8rem;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
.duo{display:grid;grid-template-columns:1fr 1fr;gap:clamp(24px,6vw,88px);align-items:center}
.duo .shot{aspect-ratio:var(--r,4/5)}
.duo .txt{gap:18px}
.duo.flip .txt{order:2}
.duo p{font-size:1.12rem}
@media (max-width:760px){.duo{grid-template-columns:1fr}.duo.flip .txt{order:0}}
.strip{display:flex;gap:14px;overflow-x:auto;scroll-snap-type:x mandatory;scroll-padding:0 20px;padding:4px 20px 18px;margin:0 -20px}
.strip figure{flex:0 0 min(78vw,400px);margin:0;scroll-snap-align:start}
.strip .shot{aspect-ratio:var(--r,3/4)}
.strip figcaption{font-size:.92rem;color:var(--muted);padding-top:8px}
.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,240px),1fr));gap:14px}
.gal figure{margin:0}.gal .shot{aspect-ratio:4/3}
.gal figcaption{font-size:.92rem;color:var(--muted);padding-top:8px}
details.acc{border-top:1px solid var(--line)}
details.acc:last-of-type{border-bottom:1px solid var(--line)}
details.acc summary{list-style:none;cursor:pointer;padding:18px 0;font:500 1.6rem/1.2 var(--display);display:flex;justify-content:space-between;gap:16px;align-items:center}
details.acc summary::-webkit-details-marker{display:none}
details.acc summary::after{content:"+";font:400 1.5rem/1 var(--body);color:var(--muted)}
details.acc[open] summary::after{content:"\\2013"}
details.acc .inner{padding:0 0 24px;max-width:65ch}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}
.tile{position:relative;aspect-ratio:3/4;display:flex;align-items:flex-end;color:#fff;text-decoration:none;overflow:hidden;background:var(--deep);isolation:isolate}
.tile .bg{position:absolute;inset:0;z-index:-2}
.tile .bg img{width:100%;height:100%;object-fit:cover}
.tile::after{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(180deg,rgba(8,16,12,0) 35%,rgba(8,16,12,.82) 100%)}
.tile .t{padding:20px;display:flex;flex-direction:column;gap:4px}
.tile h3{font:500 2.1rem/1 var(--display)}
.tile span{font-size:.95rem;color:var(--on-deep)}
.tile .bg img{transition:transform .8s ease}
.tile:hover .bg img,.tile:focus-visible .bg img{transform:scale(1.05)}
.site-foot{background:var(--deep);color:var(--on-deep-muted)}
.site-foot .wrap{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:28px;padding-top:40px;padding-bottom:40px}
.site-foot h2{font:600 .8rem/1 var(--body);letter-spacing:.14em;text-transform:uppercase;color:var(--on-deep)}
.site-foot a{color:var(--on-deep)}
.site-foot address{font-style:normal}
.site-foot .stack{gap:10px}
@media (prefers-reduced-motion:no-preference){
  .btn{transition:filter .15s}
  .js .rv{opacity:0;transform:translateY(24px);transition:opacity 1.1s ease,transform 1.1s ease;transition-delay:calc(var(--i,0)*.22s)}
  .js .rv.in{opacity:1;transform:none}
  .js .scene>.bg img{transform:scale(1.08);transition:transform 2.6s ease}
  .js .scene.on>.bg img{transform:none}
}
"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&family=Source+Sans+3:wght@400;600;700&display=swap" rel="stylesheet">')

# Liten skript for rolleeffekt: tekst og bilder glir inn når de kommer til syne. Uten JS vises alt som vanlig.
JS_REVEAL = """<script>
(function(){var d=document;d.documentElement.classList.add('js');
var els=d.querySelectorAll('.rv,.scene');
if(!('IntersectionObserver' in window)){els.forEach(function(e){e.classList.add('in','on')});return;}
var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in','on');io.unobserve(e.target);}})},{threshold:.2});
els.forEach(function(e){io.observe(e)});})();
</script>"""

# Bildevisning: klikk på et bilde i innholdet (ikke bakgrunnsbilder) åpner det i stort format. Piler/sveip blar i samme galleri, Esc lukker.
JS_LIGHTBOX = """<script>
(function(){var d=document,sel='.shot img,figure>img',lb,im,cap,list=[],i=0,last;
var st=d.createElement('style');st.textContent='.shot img,figure>img{cursor:zoom-in}#nu-lb{position:fixed;inset:0;z-index:2000;background:rgba(6,12,9,.94);display:none;align-items:center;justify-content:center;flex-direction:column;padding:56px 12px 16px;touch-action:pan-y}#nu-lb.on{display:flex}#nu-lb img{max-width:100%;max-height:calc(100vh - 120px);max-height:calc(100dvh - 120px);object-fit:contain;cursor:zoom-out;box-shadow:0 10px 40px rgba(0,0,0,.5)}#nu-lb p{color:#e8e4da;font-size:1rem;margin:12px 0 0;text-align:center;min-height:1.4em}#nu-lb button{position:absolute;background:rgba(0,0,0,.45);color:#fff;border:1px solid rgba(255,255,255,.35);border-radius:50%;width:48px;height:48px;font:400 26px/1 var(--body);cursor:pointer;display:flex;align-items:center;justify-content:center}#nu-lb button:hover{background:rgba(0,0,0,.75)}#nu-lb button:focus-visible{outline:3px solid var(--signal);outline-offset:2px}#nu-lb .x{top:10px;right:10px}#nu-lb .f{left:10px;top:50%;margin-top:-24px}#nu-lb .n{right:10px;top:50%;margin-top:-24px}#nu-lb.en .f,#nu-lb.en .n{display:none}@media (max-width:600px){#nu-lb .f,#nu-lb .n{top:auto;bottom:14px;margin-top:0}}';d.head.appendChild(st);
function build(){lb=d.createElement('div');lb.id='nu-lb';lb.setAttribute('role','dialog');lb.setAttribute('aria-modal','true');lb.setAttribute('aria-label','Bildevisning');
lb.innerHTML='<button class="x" type="button" aria-label="Lukk">&#215;</button><button class="f" type="button" aria-label="Forrige bilde">&#8249;</button><button class="n" type="button" aria-label="Neste bilde">&#8250;</button><img alt=""><p></p>';
d.body.appendChild(lb);im=lb.querySelector('img');cap=lb.querySelector('p');
lb.querySelector('.x').onclick=close;lb.querySelector('.f').onclick=function(e){e.stopPropagation();go(-1)};lb.querySelector('.n').onclick=function(e){e.stopPropagation();go(1)};
lb.addEventListener('click',function(e){if(e.target===lb||e.target===im)close()});
var x0=null;lb.addEventListener('touchstart',function(e){x0=e.touches[0].clientX},{passive:true});
lb.addEventListener('touchend',function(e){if(x0===null)return;var dx=e.changedTouches[0].clientX-x0;x0=null;if(Math.abs(dx)>50&&list.length>1){go(dx<0?1:-1)}},{passive:true});}
function show(){var t=list[i],f=t.closest('figure'),c=f&&f.querySelector('figcaption');im.src=t.currentSrc||t.src;im.alt=t.alt;cap.textContent=c?c.textContent:'';}
function go(n){i=(i+n+list.length)%list.length;show()}
function open(t){if(!lb)build();var g=t.closest('.gal,.strip');list=g?[].slice.call(g.querySelectorAll(sel)):[t];i=Math.max(0,list.indexOf(t));
lb.classList.toggle('en',list.length<2);show();last=d.activeElement;lb.classList.add('on');d.documentElement.style.overflow='hidden';lb.querySelector('.x').focus();}
function close(){lb.classList.remove('on');d.documentElement.style.overflow='';im.removeAttribute('src');if(last&&last.focus)last.focus()}
d.addEventListener('keydown',function(e){if(!lb||!lb.classList.contains('on'))return;if(e.key==='Escape')close();else if(e.key==='ArrowRight')go(1);else if(e.key==='ArrowLeft')go(-1)});
d.querySelectorAll(sel).forEach(function(t){if(t.closest('a'))return;t.tabIndex=0;t.setAttribute('role','button');t.title='Vis større';
t.addEventListener('click',function(){open(t)});t.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();open(t)}})});})();
</script>"""

# ---------- Meta Pixel med samtykke ----------
# Pixelen lastes ALDRI før besøkende har valgt markedsføring og lagret valget. Avslag er like enkelt, og valget kan endres i bunnteksten
# («Informasjonskapsler») eller på /personvern/. Ikke på gjestesidene (GJEST_SIDER).
META_PIXEL_ID = "28447564444846204"  # Pixel «Namsen Utleie» i annonsekonto 1442301642944050. Tom streng = ingen sporing.
HYTTE_ID = "hytte-dunasetervegen-14"
# Objektsider som sender ViewContent. content_ids = Booqable-produktets URL-navn der objektet bookes i Booqable.
PIXEL_OBJEKT = {
    "hytte": {"ids": [HYTTE_ID], "name": "Hytte ved Grong skisenter", "cat": "Hytte"},
    "adria-altea-552-pk-galleri": {"ids": ["adria-altea-522-m-3-koyer"], "name": "Campingvogn Adria Altea 552 PK", "cat": "Campingvogn"},
    "snoskuter": {"ids": ["polaris-800-sks-155", "polaris-850-pro-rmk-155"], "name": "Snøskuter", "cat": "Snøskuter"},
    "henger": {"ids": ["snoskutertilhenger"], "name": "Skuter- og varehenger", "cat": "Henger"},
}
GA4_ID = "G-3VSCHT938J"
SAMTYKKE_VERSJON = 3  # Statistikksamtykket omfatter nå også klikk videre til Airbnb.

SAMTYKKE_CSS = """
#nu-samtykke{position:fixed;left:12px;right:12px;bottom:12px;z-index:1000;max-width:560px;margin:0 auto;background:var(--paper);color:var(--ink);
  border:1px solid var(--line);border-radius:6px;box-shadow:0 10px 40px rgba(0,0,0,.25);padding:18px 20px;font-size:.98rem;line-height:1.5}
#nu-samtykke p{margin:0 0 14px}#nu-samtykke b{display:block;font-size:1.05rem;margin-bottom:4px}
#nu-samtykke .nu-k{display:grid;grid-template-columns:1fr 1fr;gap:10px}
#nu-samtykke button{font:600 .95rem/1 var(--body);letter-spacing:.06em;text-transform:uppercase;padding:14px 10px;border-radius:2px;cursor:pointer;
  background:var(--btn);color:var(--btn-ink);border:1px solid var(--btn);min-height:44px}
#nu-samtykke button.nu-sek{background:transparent;color:var(--ink);border-color:var(--line);font-weight:500}
#nu-samtykke button.nu-sek:hover{border-color:var(--ink)}
#nu-samtykke details{margin:12px 0 0;font-size:.9rem}#nu-samtykke summary{cursor:pointer;color:var(--muted);text-decoration:underline}
#nu-samtykke details p{margin:10px 0 0}#nu-samtykke details button{margin-top:10px;width:100%}
#nu-samtykke button:focus-visible{outline:3px solid var(--signal);outline-offset:2px}
#nu-samtykke .nu-s{font-size:.85rem;color:var(--muted);margin:-6px 0 12px}
.site-foot button.lenke,.lenke{background:none;border:0;padding:0;font:inherit;color:inherit;text-decoration:underline;cursor:pointer;text-align:left}
.site-foot .stack a,.site-foot .stack button.lenke{color:var(--on-deep)}
"""

SAMTYKKE_JS = r"""<script>
(function(){
var ID='__PIXEL__',SIDE='__SIDE__',BASE='__BASE__',KEY='nu-samtykke',VER=__VER__,MAKS=365*864e5,d=document,w=window;
var GA='__GA4__',GA_KEY='ga-disable-'+GA,GA_LASTET=false;
// Én initialisering per faktisk dokument, også hvis skriptet ved en feil er inkludert flere ganger.
if(w.__nuMeasurementInitialized)return;w.__nuMeasurementInitialized=true;
var OBJ=__OBJ__,HYTTE='__HYTTE__',UK=['utm_source','utm_medium','utm_campaign','utm_content','utm_term'];
function les(){try{var s=JSON.parse(localStorage.getItem(KEY));if(s&&s.v===VER&&Date.now()-s.t<MAKS)return s;}catch(e){}return null;}
function lagre(m,a){try{localStorage.setItem(KEY,JSON.stringify({v:VER,m:m?1:0,a:a?1:0,t:Date.now()}));}catch(e){}}
function analyseOk(){var s=les();return !!(GA&&s&&s.a===1&&/^https:\/\/(www\.)?namsenutleie\.no$/.test(location.origin));}
function tag(){w.dataLayer=w.dataLayer||[];w.dataLayer.push(arguments);}
function analyse(){if(GA_LASTET||!analyseOk())return;GA_LASTET=true;w[GA_KEY]=false;
w.dataLayer=w.dataLayer||[];
var loc=new URL(location.pathname,location.origin),qs=new URLSearchParams(location.search);
UK.forEach(function(k){var val=qs.get(k);if(val&&/^[a-zA-Z0-9_.~-]{1,100}$/.test(val))loc.searchParams.set(k,val);});
var ref='';try{var r=new URL(d.referrer);if(/^https?:$/.test(r.protocol))ref=r.origin+'/';}catch(e){}
tag('js',new Date());tag('config',GA,{allow_google_signals:false,allow_ad_personalization_signals:false,cookie_expires:15552000,cookie_update:false,send_page_view:false,page_location:loc.href,page_referrer:ref});
tag('event','page_view',{send_to:GA,page_location:loc.href,page_referrer:ref,page_title:d.title});
var script=d.createElement('script');script.async=true;script.src='https://www.googletagmanager.com/gtag/js?id='+GA;d.head.appendChild(script);}
function slettGa(){w[GA_KEY]=true;var h=location.hostname,p=h.split('.'),dm=['',h];for(var i=0;i<p.length-1;i++)dm.push('.'+p.slice(i).join('.'));
d.cookie.split(';').map(function(c){return c.trim().split('=')[0];}).filter(function(n){return /^_ga(?:_|$)/.test(n);}).forEach(function(n){dm.forEach(function(x){d.cookie=n+'=; Max-Age=0; path=/'+(x?'; domain='+x:'');});});}
function ok(){var s=les();return !!(ID&&s&&s.m===1);}
function eid(){return Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,10);}
var lastet=false;
function spor(ev,p,egen){if(!ok()||!w.fbq)return;w.fbq(egen?'trackCustom':'track',ev,p||{},{eventID:eid()});}
function last(){if(lastet||!ok())return;lastet=true;
!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};
if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;
s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(w,d,'script','https://connect.facebook.net/en_US/fbevents.js');
w.fbq('set','autoConfig',false,ID);w.fbq('init',ID);spor('PageView');
var o=OBJ[SIDE];if(o)spor('ViewContent',{content_ids:o.ids,content_type:'product',content_name:o.name,content_category:o.cat});}
function slettFb(){var h=location.hostname,p=h.split('.'),dm=['',h];for(var i=0;i<p.length-1;i++)dm.push('.'+p.slice(i).join('.'));
['_fbp','_fbc'].forEach(function(n){dm.forEach(function(x){d.cookie=n+'=; Max-Age=0; path=/'+(x?'; domain='+x:'');});});}
function utm(){var q=new URLSearchParams(location.search),o={},n=0;UK.forEach(function(k){var v=q.get(k);if(v){o[k]=v.slice(0,150);n++;}});o=n?o:null;
if(ok()){try{if(o)sessionStorage.setItem('nu-utm',JSON.stringify(o));else o=JSON.parse(sessionStorage.getItem('nu-utm')||'null');}catch(e){}}return o;}
function merk(){var o=utm();if(!o)return;d.querySelectorAll('a[href*="booqableshop.com"]').forEach(function(a){try{var u=new URL(a.href);
if(UK.some(function(k){return u.searchParams.has(k);}))return;UK.forEach(function(k){if(o[k])u.searchParams.set(k,o[k]);});a.href=u.toString();}catch(e){}});}
function banner(){var g=d.getElementById('nu-samtykke');if(g)g.remove();var s=les(),b=d.createElement('div');b.id='nu-samtykke';
b.setAttribute('role','dialog');b.setAttribute('aria-label','Personvernvalg');
b.innerHTML='<p><b>Personvernvalg</b>Velg hva vi får måle. Du kan endre valget senere under Informasjonskapsler. <a href="'+BASE+'/personvern/">Les mer</a></p>'
+'<div class="nu-k"><button type="button" class="nu-sek" data-v="0">Avslå alle</button><button type="button" data-v="2">Godta alle</button></div>'
+'<details><summary>Tilpass valg</summary>'
+'<p><label><input type="checkbox" name="nu-statistikk"'+(s&&s.a===1?' checked':'')+'> Nettsidestatistikk (Google Analytics): besøk, trafikkilder og klikk videre til Airbnb.</label></p>'
+'<p><label><input type="checkbox" name="nu-marked"'+(s&&s.m===1?' checked':'')+'> Markedsføring (Meta Pixel): annonsemåling og tilpassede annonser.</label></p>'
+'<button type="button" class="nu-sek" data-v="1">Lagre valg</button></details>';
b.addEventListener('click',function(e){var v=e.target.getAttribute&&e.target.getAttribute('data-v');if(v===null)return;
if(v==='2')velg(true,true);else velg(v==='1'&&b.querySelector('[name=nu-marked]').checked,v==='1'&&b.querySelector('[name=nu-statistikk]').checked);});d.body.appendChild(b);}
function velg(m,a){var metaVar=lastet,gaVar=GA_LASTET;lagre(m,a);var b=d.getElementById('nu-samtykke');if(b)b.remove();
if(!m){slettFb();try{sessionStorage.removeItem('nu-utm');}catch(e){}if(metaVar){try{w.fbq&&w.fbq('consent','revoke');}catch(e){}}}
if(!a)slettGa();
if((!m&&metaVar)||(!a&&gaVar)){location.reload();return;}
if(m){last();merk();}if(a)analyse();}
var sist=0;
d.addEventListener('click',function(e){var t=e.target.closest?e.target:e.target.parentElement;if(!t||!t.closest)return;
if(t.closest('[data-samtykke]')){e.preventDefault();banner();return;}
var a=t.closest('a[href]');if(!a)return;var h=a.getAttribute('href')||'';
var metaOk=ok()&&!!w.fbq;
if(/^mailto:/i.test(h)){if(metaOk)spor('Contact',{content_name:'E-post'});return;}
if(/^tel:/i.test(h)){if(metaOk)spor('Contact',{content_name:'Telefon'});return;}
var u;try{u=new URL(a.href);}catch(x){return;}
var bq=/(^|\.)booqableshop\.com$/.test(u.hostname),ab=/(^|\.)airbnb\.[a-z.]+$/.test(u.hostname);if(!bq&&!ab)return;
var gaOk=ab&&analyseOk();if(!gaOk&&!metaOk)return;
if(Date.now()-sist<1500)return;sist=Date.now();
// Statistikksamtykke og markedsføringssamtykke vurderes uavhengig.
if(gaOk){analyse();if(GA_LASTET&&analyseOk())tag('event','airbnb_click',{send_to:GA,booking_platform:'airbnb',transport_type:'beacon'});}
if(metaOk){
var id=ab?HYTTE:((u.pathname.split('/products/')[1]||'butikk').split('/')[0]);
var p={content_ids:[id],content_type:'product',content_category:ab?'Hytte':'Booqable'};
// Dette er et klikk videre, ikke start av betaling eller en bekreftet bestilling.
spor('BookingKlikk',{content_ids:p.content_ids,content_type:'product',mottaker:ab?'Airbnb':'Booqable'},true);
}
if(!e.defaultPrevented&&e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey&&(a.target||'_self')==='_self'){e.preventDefault();var href=a.href;setTimeout(function(){location.href=href;},300);}
});
var s=les();if(s){if(s.m===1)last();if(s.a===1)analyse();}else if(ID||GA){slettGa();slettFb();banner();}merk();
w.addEventListener('pageshow',function(e){if(e.persisted&&((!ok()&&lastet)||(!analyseOk()&&GA_LASTET)))location.reload();});
})();
</script>"""


def samtykke_js(slug):
    if not META_PIXEL_ID and not GA4_ID:
        return ""
    obj = json.dumps(PIXEL_OBJEKT, ensure_ascii=False)
    return (SAMTYKKE_JS.replace("__PIXEL__", META_PIXEL_ID).replace("__SIDE__", slug).replace("__BASE__", BASE)
            .replace("__GA4__", GA4_ID).replace("__VER__", str(SAMTYKKE_VERSJON)).replace("__OBJ__", obj).replace("__HYTTE__", HYTTE_ID))


class Ctx:
    def __init__(self, preview):
        self.preview = preview

    def link(self, slug):
        return "#" + PAGES[slug][0] if self.preview else (BASE + "/" + slug + "/" if slug else BASE + "/")

    def live(self, slug):
        return self.preview or slug not in DRAFT

    def _has(self, fname):
        return any(os.path.exists(os.path.join(ROOT, d, fname)) for d in ("images", "utkast-bilder"))

    def img(self, fname, alt, eager=False):
        if self.preview and self._has(fname):
            return f'<div class="shot"><img src="images/{fname}" alt="{html.escape(alt)}" loading="lazy"></div>'
        if self.preview:
            return f'<div class="shot ph" role="img" aria-label="{html.escape(alt)}"><span>Bilde: {html.escape(alt)}</span></div>'
        load = "" if eager else ' loading="lazy"'
        return f'<div class="shot"><img src="{BASE}/images/{fname}" alt="{html.escape(alt)}"{load}></div>'

    def bg(self, fname, alt, eager=False):
        if fname is None:
            return '<div class="bg plain"></div>'
        if self.preview and self._has(fname):
            return f'<div class="bg"><img src="images/{fname}" alt="{html.escape(alt)}"></div>'
        if self.preview:
            return f'<div class="bg ph" role="img" aria-label="{html.escape(alt)}"></div>'
        load = "" if eager else ' loading="lazy"'
        return f'<div class="bg"><img src="{BASE}/images/{fname}" alt="{html.escape(alt)}"{load}></div>'


def kr(n):
    return f"{n:,}".replace(",", NB) + NB + "kr"


def book(url, label="Sjekk tilgjengelighet og book"):
    return f'<a class="btn" href="{url}">{label}</a>'


# ---------- Byggeklosser for opplevelsen ----------

def lines(ls, h="h2"):
    spans = "".join(f'<span class="ln rv" style="--i:{i}">{t}</span>' for i, t in enumerate(ls))
    return f'<{h} class="stmt">{spans}</{h}>'


def scene(c, f, alt, ls, cls="", tag="", sub="", cta="", panel="", h="h2", eager=False, after=""):
    n = len(ls)
    t = f'<p class="tag rv">{tag}</p>' if tag else ""
    s = f'<p class="sub rv" style="--i:{n}">{sub}</p>' if sub else ""
    k = f'<div class="row rv" style="--i:{n + 1}">{cta}</div>' if cta else ""
    p = f'<div class="glass rv" style="--i:{n}">{panel}</div>' if panel else ""
    a = f'<div class="rv" style="--i:{n + 2}">{after}</div>' if after else ""
    return (f'<section class="scene {cls}">{c.bg(f, alt, eager)}<div class="wrap">{t}{lines(ls, h)}{s}{p}{k}{a}</div></section>')


def facts(items):
    return ('<section class="sec"><div class="wrap"><div class="facts">'
            + "".join(f'<div class="rv" style="--i:{i}"><b>{v}</b><span>{k}</span></div>' for i, (v, k) in enumerate(items))
            + '</div></div></section>')


def duo(c, f, alt, h, text, tag="", flip=False, ratio="4/5", extra="", tint=False):
    tg = f'<p class="tag">{tag}</p>' if tag else ""
    return (f'<section class="sec{" tint" if tint else ""}"><div class="wrap"><div class="duo{" flip" if flip else ""}" style="--r:{ratio}">'
            f'<div class="txt stack rv">{tg}<h2>{h}</h2>{text}{extra}</div>'
            f'<div class="rv" style="--i:1">{c.img(f, alt)}</div></div></div></section>')


def gallery(c, h, lst, text=""):
    """Ryddig rutenett: like store, beskårne bilder (4:3), ingen sidelengs rulling."""
    figs = "".join(f'<figure class="rv" style="--i:{min(i, 3)}">{c.img(it[0], it[1])}<figcaption>{it[2]}</figcaption></figure>'
                   for i, it in enumerate(lst))
    tx = f"<p>{text}</p>" if text else ""
    return (f'<section class="sec"><div class="wrap stack" style="gap:24px"><div class="stack rv"><h2>{h}</h2>{tx}</div>'
            f'<div class="gal">{figs}</div></div></section>')


def strip(c, h, lst, text=""):
    figs = "".join(f'<figure class="rv" style="--i:{min(i, 3)};--r:{(it[3] if len(it) > 3 else "3/4")}">{c.img(it[0], it[1])}<figcaption>{it[2]}</figcaption></figure>'
                   for i, it in enumerate(lst))
    tx = f"<p>{text}</p>" if text else ""
    return (f'<section class="sec"><div class="wrap stack" style="gap:24px"><div class="stack rv"><h2>{h}</h2>{tx}</div>'
            f'<div class="strip" tabindex="0" role="region" aria-label="{html.escape(h)}">{figs}</div></div></section>')


def acc(title, inner, open_=False):
    return f'<details class="acc"{" open" if open_ else ""}><summary>{title}</summary><div class="inner stack">{inner}</div></details>'


def section(inner, tint=False):
    return f'<section class="sec{" tint" if tint else ""}"><div class="wrap stack" style="gap:28px">{inner}</div></section>'


TILES = [
    ("hytte", "hytte-vinter-dag.jpg", "Mørk hytte med snø på taket og overbygd veranda", "Hytte", "Ved Grong skisenter · Plass til 5"),
    ("snoskuter", "snoskuter-hero.jpg", "To Polaris snøskutere i dyp snø", "Snøskuter", f"Polaris SKS og RMK · fra {kr(1990)} per døgn"),
    ("henger", "henger-side.jpg", "Skuter- og varehenger", "Henger", f"Skuter- og varehenger · fra {kr(700)} per døgn"),
    ("racing-simulator", None, "", "Simulator", f"Fullskala rigg · {kr(5500)} inntil 4 døgn"),
    ("adria-altea-552-pk-galleri", "adria-eksterior-1.jpg", "Adria Altea 552 PK campingvogn", "Campingvogn", f"Sommerutleie · Adria Altea 552 PK · {kr(6500)} per uke"),
]


def tiles(c, cur="", heading="Mer å leie"):
    items = "".join(
        f'<a class="tile rv" style="--i:{i % 4}" href="{c.link(s)}">{c.bg(f, a)}<span class="t"><h3>{t}</h3><span>{d}</span></span></a>'
        for i, (s, f, a, t, d) in enumerate(x for x in TILES if x[0] != cur and c.live(x[0])))
    return section(f'<h2 class="rv">{heading}</h2><div class="tiles">{items}</div>')


GRONG_CAMS = [  # Kilde: grong-skisenter.no/webkamera (rtsp.me)
    ("Familieheisen", "https://rtsp.me/embed/eaK4QTeh/"),
    ("Paradisheisen", "https://rtsp.me/embed/8y7yZfB6/"),
    ("Biskoplifjellet", "https://rtsp.me/embed/Y9Qd693t/"),
]
GRONG_CAM_SIDE = "https://grong-skisenter.no/webkamera/"


def webcams(c, antall=3, heading="Webkamera fra Grong skisenter"):
    figs = "".join(
        f'<figure class="cam rv" style="--i:{i}"><div class="frame"><iframe src="{u}" title="Webkamera {n}, Grong skisenter" loading="lazy" allowfullscreen></iframe></div>'
        f'<figcaption>{n}</figcaption></figure>' for i, (n, u) in enumerate(GRONG_CAMS[:antall]))
    return section(f'<div class="stack rv"><p class="tag">Direkte</p><h2>{heading}</h2>'
                   f'<p>Se snøen og lyset i bakken akkurat nå. Kameraene drives av Grong skisenter, og der finner du også <a href="{GRONG_CAM_SIDE}">vær og føreforhold</a>.</p></div>'
                   f'<div class="cams">{figs}</div>')


HF_ALT = "Hyttefeltet ved Grong skisenter en vinterkveld, sett fra lufta, med heis og skistue like ved"


def hyttefelt(c):
    return duo(c, 'omr-hyttefelt.jpg', HF_ALT, 'Kort vei til heis og skistue',
               '<p>Hytta ligger i hyttefeltet ved Grong skisenter, så nær heisen og skistua som det går an. Du er raskt i bakken, og like raskt tilbake til hytta.</p>',
               tag='Beliggenhet', ratio='16/9', flip=True)


# ---------- Sider ----------

def p_home(c):
    hytte = c.link("hytte")
    return f"""<main>
{scene(c, 'hytte-vinter-kveld.jpg', 'Mørk hytte en vinterkveld, med lys over døra og rimfrost i trærne – hytte til leie ved Grong skisenter', ['Hytte ved', 'Grong skisenter'], h='h1', eager=True, tag='Vinter 2026/27',
       sub='Hytte til leie i Grong, i hyttefeltet nær heis og skistue. Plass til 5, med fire sengeplasser og sovesofa på hems, og gulvvarme i stue, bad og yttergang. Book på Airbnb, eller kontakt oss direkte på <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a>.' if AIRBNB_HYTTE else 'Hytte til leie i Grong, i hyttefeltet nær heis og skistue. Plass til 5, med fire sengeplasser og sovesofa på hems, og gulvvarme i stue, bad og yttergang.',
       cta=f'<a class="btn" href="{hytte}">Se hytta</a>' + hytte_book('ghost'),
       after='<nav class="also" aria-label="Mer å leie"><span>Også til leie:</span>' + "".join(f'<a href="{c.link(s)}">{t}</a>' for s, t in [("snoskuter", "Snøskuter"), ("henger", "Henger"), ("adria-altea-552-pk-galleri", "Campingvogn"), ("racing-simulator", "Racing-simulator")] if c.live(s)) + '</nav>')}
{facts([('5', 'gjester'), ('2 + hems', 'soverom'), ('Gulvvarme', 'i stue, bad og yttergang'), ('Kodelås', 'selvbetjent innsjekk')])}
{hyttefelt(c)}
{scene(c, 'omr-bjorgan-luft.jpg', 'Grong skisenter og hyttefeltene på Bjørgan sett fra lufta en klar vinterdag', ['Midt i', 'skiområdet.'], cls='half r',
       sub='Alpint, langrenn og snøskuterløyper i samme område. Sjekk åpningstidene hos Grong skisenter før turen.')}
{webcams(c, 3, 'Slik ser det ut i bakken nå')}
{gallery(c, 'Inne i hytta', [
    ('hytte-stue-sofa.jpg', 'Stue med hjørnesofa, pyntede puter, salongbord og lysslynge rundt speilet', 'Stue med hjørnesofa', '4/3'),
    ('hytte-spis.jpg', 'Hvitt spisebord med saueskinn på benkene foran grønne gardiner', 'Spiseplass', '4/3'),
    ('hytte-kjokken.jpg', 'Kjøkken med hvite skap, mørk benkeplate, kaffetrakter og vask under vinduet', 'Kjøkken', '4/3'),
    ('hytte-sov-dobbel.jpg', 'Soverom med dobbeltseng og leselamper', 'Soverom med dobbeltseng'),
    ('hytte-sov-koye.jpg', 'Soverom med køyeseng og stige', 'Soverom med køyeseng'),
    ('hytte-bad.jpg', 'Flislagt bad med dusj, servant og toalett', 'Bad med dusj')],
    text=f'To soverom og hems, kjøkken og stue med hjørnesofa. <a href="{hytte}">Alt om hytta</a>.')}
{duo(c, 'snoskuter-hero.jpg', 'To Polaris snøskutere i dyp snø', 'Ta med skuteren til hytta',
     f'<p>Lei snøskuter og skuterhenger hos oss i Overhalla, og kjør i merkede løyper rundt Grong. Pakke med skuter og henger er ca. 10{NB}% rimeligere enn å leie hver for seg.</p>',
     tag='Vinter', flip=True, ratio='4/3',
     extra=f'<div class="row"><a class="btn" href="{c.link("snoskuter")}">Se snøskuterne</a><a class="btn ghost" href="{c.link("henger")}">Se hengeren</a></div>')}
{tiles(c, heading='Mer å leie')}
</main>"""


def p_vogn(c):
    return f"""<main>
{scene(c, 'adria-eksterior-1.jpg', 'Adria Altea 552 PK campingvogn sett utvendig fra front og side', ['Leie av', 'Adria Altea 552 PK'], h='h1', eager=True, tag='Campingvogn til leie',
       sub='Sommerutleie av campingvogn fra Overhalla i Namdalen. Moderne vogn med dobbeltseng foran og tre køyer bak, lett nok til å trekke med elbil.',
       cta=book(SHOP_VOGN, 'Lei Adria Altea'))}
{facts([('opptil 7', 'soveplasser'), (f'1{NB}310 kg', 'egenvekt'), ('230 cm', 'bredde'), ('760 cm', 'lengde')])}
{scene(c, 'adria-eksterior-4.jpg', 'Adria Altea 552 PK koblet til bil, klar for tur', ['Lett og smal,', 'enkel bak elbilen.'], cls='half r')}
{duo(c, 'adria-interior-1.jpg', 'Interiør i Adria Altea 552 PK campingvogn med lyst og moderne oppholdsrom', 'Lyst og moderne inni',
     '<p>Sittegruppe til måltidene, smart-TV og elektrisk gulvvarme. Kjøkkenet har det du trenger for å lage mat på tur, og vogna har eget bad med dusjkabinett.</p>',
     tag='Innvendig', ratio='4/3')}
{scene(c, 'adria-interior-2.jpg', 'Dobbeltseng foran i Adria Altea 552 PK campingvogn', ['Dobbeltseng foran,', 'tre køyer bak.'], cls='split fl')}
{strip(c, 'Rommene i vogna', [
    ('adria-interior-3.jpg', 'Tre køyesenger bak i Adria Altea 552 PK familievogn', 'Tre køyesenger bak'),
    ('adria-interior-4.jpg', 'Kjøkken i Adria Altea 552 PK med kokeplater, vask og oppbevaring', 'Kjøkken med alt du trenger', '4/3'),
    ('adria-interior-5.jpg', 'Sittegruppe i Adria Altea 552 PK campingvogn', 'Sittegruppe for måltider og avslapning', '4/3'),
    ('adria-interior-6.jpg', 'Bad og toalett i Adria Altea 552 PK campingvogn', 'Kompakt og funksjonelt bad'),
    ('adria-interior-7.jpg', 'Dusjrom i Adria Altea 552 PK campingvogn', 'Eget dusjkabinett')])}
{strip(c, 'Utenfor', [
    ('adria-eksterior-2.jpg', 'Adria Altea 552 PK campingvogn sett fra siden med moderne eksteriør', 'Enkel utsveivbar markise', '4/3'),
    ('adria-eksterior-5.jpg', 'Adria Altea 552 PK campingvogn med utrullet markise, sidematte og stativ', 'Markise og uteplass', '4/3'),
    ('adria-eksterior-3.jpg', 'Adria Altea 552 PK campingvogn sett forfra', 'Moderne design', '4/3')])}
{section(f'''<div class="two">
    <div class="panel"><h3>Nøkkeldata</h3><dl class="spec">
      <dt>Modellår</dt><dd>2026</dd><dt>Lengde</dt><dd>760 cm</dd><dt>Bredde</dt><dd>230 cm</dd>
      <dt>Egenvekt</dt><dd>1310 kg</dd><dt>Totalvekt</dt><dd>1500 kg</dd><dt>Soveplasser</dt><dd>opptil 7</dd></dl></div>
    <div class="panel"><h3>Viktig utstyr</h3><ul class="tick">
      <li>Smart-TV</li><li>Elektrisk gulvvarme</li><li>Sentralvarme på strøm/gass</li><li>Markise</li>
      <li>Komplett kjøkkenutstyr</li><li>Noe campingmøbler inkludert</li></ul></div></div>''', tint=True)}
{scene(c, 'adria-eksterior-3.jpg', 'Adria Altea 552 PK campingvogn sett forfra', ['Klar for tur?'], cls='half',
       sub=f'{kr(6500)} per uke · depositum {kr(10000)} · aldersgrense 23 år. Les <a href="{c.link("vilkar")}" style="color:inherit">vilkårene</a> før du bestiller.',
       cta=book(SHOP_VOGN, 'Lei Adria Altea'))}
{tiles(c, 'adria-altea-552-pk-galleri')}
</main>"""


def p_skuter(c):
    def sk(img, alt, tag, name, txt, motor, price, helg, slug):
        return f"""<article class="card">{c.img(img, alt)}<div class="body">
      <p class="tag">{tag}</p><h2>{name}</h2><p>{txt}</p>
      <dl class="spec"><dt>Motor</dt><dd>{motor}</dd><dt>Belte</dt><dd>155″</dd><dt>Depositum</dt><dd>{kr(5000)}</dd></dl>
      <p class="price">Fra {kr(price)} <small>per døgn · helg {kr(helg)}</small></p>{book(SHOP_P + slug, 'Book nå')}</div></article>"""
    def pk(name, txt, price, slug):
        return f"""<article class="card"><div class="body"><h3>{name}</h3><p>{txt}</p>
      <p class="price">Fra {kr(price)} <small>per døgn</small></p>{book(SHOP_P + slug, 'Book pakke')}</div></article>"""
    must = (f'<ul class="tick"><li>Førerkort klasse S, eller førerett i klasse B fra før 1. juli 2006. Vi sjekker førerkort ved utlevering.</li>'
            f'<li>Kjøring kun i lovlige snøskuterløyper eller der du har tillatelse. Du er selv ansvarlig for løypekort og lokale regler.</li>'
            f'<li>Hjelm er påbudt.</li><li>Skuteren leveres med full tank og skal leveres tilbake med full tank.</li>'
            f'<li>Se våre <a href="{c.link("vilkar")}">leievilkår</a>.</li></ul>')
    return f"""<main>
{scene(c, 'snoskuter-hero.jpg', 'To Polaris snøskutere i dyp snø', ['Snøskuter til leie', 'i Namdalen'], h='h1', eager=True, tag='Snøskuter',
       sub='En dag på løypa, en helg på hytta eller en isfisketur. To Polaris-skutere: én for trygg løypekjøring og én for deg som vil ut i dyp snø.',
       cta=book(SHOP_P + 'polaris-800-sks-155', 'Book SKS 800') + book(SHOP_P + 'polaris-850-pro-rmk-155', 'Book PRO RMK 850'))}
{section(f'''<p class="tag rv">To skutere, to retninger</p>
  <div class="cards" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr))">
    {sk('polaris-sks.jpg', 'Sort Polaris 800 SKS 155 snøskuter', 'Løype og tur', 'Polaris 800 SKS 155', 'Allsidig skuter med god komfort og justerbare støtdempere. Stabil på hardpakket løype – et trygt valg for deg som kjører mest i løypene.', '800 cc totakt', 1990, 3980, 'polaris-800-sks-155')}
    {sk('polaris-rmk.jpg', 'Gul Polaris 850 PRO RMK 155 snøskuter', 'Dyp snø og fjell', 'Polaris 850 PRO RMK 155', 'Lett fjellskuter bygget for løs snø og bratt terreng. Passer for erfarne førere som vil utforske.', '850 cc totakt', 2290, 4580, 'polaris-850-pro-rmk-155')}
  </div>''')}
{section(f'''<h2 class="rv">Pakker med skuterhenger</h2><p>Ca. 10{NB}% rimeligere enn å leie hver for seg.</p>
  <div class="cards">
    {pk('SKS 800 + henger', 'Løypeskuteren og skuterhengeren i én bestilling.', 2421, 'pakke-polaris-800-sks-henger')}
    {pk('PRO RMK 850 + henger', 'Fjellskuteren og skuterhengeren i én bestilling.', 2691, 'pakke-polaris-850-pro-rmk-henger')}
    {pk('2 snøskutere + henger', 'Begge skuterne og hengeren – ta med hele gjengen.', 4482, 'pakke-2-snoskutere-henger')}
  </div>''', tint=True)}
{section(f'<h2 class="rv">Dette må du vite</h2><div>{acc("Førerkort, løype og utstyr", must, True)}</div>')}
{tiles(c, 'snoskuter')}
</main>"""


def p_henger(c):
    must = (f'<ul class="tick"><li>Bilen må ha hengerfeste og tillatt tilhengervekt som dekker hengeren med last (inntil 1{NB}260 kg).</li>'
            f'<li>Med førerkort B kan bil og henger ha samlet tillatt totalvekt på inntil 3{NB}500 kg. Over det trengs B96 (inntil 4{NB}250 kg) eller BE. Sjekk bilens vognkort.</li>'
            f'<li>Lasten skal sikres forskriftsmessig, og hengeren leveres tilbake ryddet og uten avfall.</li>'
            f'<li>Skader meldes umiddelbart. Se våre <a href="{c.link("vilkar")}">leievilkår</a>.</li></ul>')
    return f"""<main>
{scene(c, 'henger-side.jpg', 'Skuter- og varehengeren sett fra siden', ['Henger til leie', 'i Overhalla'], h='h1', eager=True, tag='Henger',
       sub='Både skuterhenger og varehenger. Frakt snøskuteren til hytta om vinteren, og bruk den til flytting, hageavfall og byggevarer resten av året.',
       cta=book(SHOP_P + 'snoskutertilhenger', 'Book henger'))}
{facts([(f'880 kg', 'nyttelast'), (f'1{NB}260 kg', 'tillatt totalvekt'), ('5,96 × 2,01 m', 'total lengde og bredde'), (f'fra {kr(700)}', 'per døgn')])}
{duo(c, 'henger.jpg', 'Lasterommet i hengeren', 'Rom for det meste',
     f'<p>Allsidig henger for snøskuter og vanlig varetransport. Henting i Overhalla. Helgepris {kr(1400)} og depositum {kr(2000)}.</p>',
     tag='Hele året', ratio='16/10', extra=book(SHOP_P + 'snoskutertilhenger', 'Book henger'))}
{section(f'''<p class="tag rv">Vinterpakke</p><h2 class="rv">Henger og snøskuter</h2>
  <p>Lei hengeren sammen med én eller begge skuterne og spar ca. 10{NB}%.</p>
  <dl class="spec" style="max-width:520px"><dt>SKS 800 + henger</dt><dd>fra {kr(2421)}/døgn</dd><dt>PRO RMK 850 + henger</dt><dd>fra {kr(2691)}/døgn</dd><dt>2 skutere + henger</dt><dd>fra {kr(4482)}/døgn</dd></dl>
  <a class="btn ghost" href="{c.link('snoskuter')}">Se skuterpakkene</a>''', tint=True)}
{section(f'<h2 class="rv">Dette må du vite</h2><div>{acc("Bil, førerkort og last", must, True)}</div>')}
{tiles(c, 'henger')}
</main>"""


def TODO(t):
    return f'<mark class="todo">[{t}]</mark>'


AIRBNB_HYTTE = "https://www.airbnb.no/rooms/1830544246660846177"  # Lim inn lenken til Airbnb-annonsen når den er aktiv igjen. Tom = knappene blir «Send forespørsel» på e-post.
HYTTE_MAIL = "mailto:post@namsenutleie.no?subject=Foresp%C3%B8rsel%20hytte%20Grong"


def hytte_book(cls=""):
    k = f' {cls}' if cls else ""
    if AIRBNB_HYTTE:
        return f'<a class="btn{k}" href="{AIRBNB_HYTTE}">Se pris og book på Airbnb</a>'
    return f'<a class="btn{k}" href="{HYTTE_MAIL}">Send forespørsel</a>'


def _bestilling():
    if AIRBNB_HYTTE:
        return ["Hytta bestilles og betales gjennom Airbnb. Pris, betaling, avbestilling og refusjon følger reglene som står i annonsen på Airbnb.", 'Du kan også kontakte oss direkte på <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a>.']
    return ["Hytta bestilles ved å sende en forespørsel på e-post eller telefon. Bestillingen er bindende når utleier har bekreftet den.",
            f"Pris, betaling og avbestilling avtales ved bestilling. {TODO('FYLL INN: AVBESTILLINGSREGLER FOR HYTTA')}"]


def hytte_terms():
    return [
        ("Bestilling og betaling", _bestilling() + [
            "Den som bestiller er ansvarlig leietaker og skal selv bo i hytta under oppholdet.",
            "Hytta har fire faste sengeplasser og en sovesofa på hemsen. Antall gjester skal ikke overstige det som er avtalt ved bestilling."]),
        ("Innsjekk og utsjekk", [
            "Innsjekk fra kl. 14, utsjekk innen kl. 11. På søndager er utsjekk innen kl. 16 og innsjekk fra kl. 18.",
            "Hytta har selvbetjent innsjekk med kodelås. Koden og praktisk informasjon sendes før ankomst.",
            "Forsinket utsjekk som hindrer neste gjest eller klargjøring, kan bli belastet."]),
        ("Sengetøy og håndklær", [
            "Leietaker tar med eget sengetøy og egne håndklær.",
            "Av hygieniske grunner skal senger ikke brukes uten sengetøy."]),
        ("Rengjøring ved avreise", [
            "Hytta skal vaskes etter bruk, slik at den er klar til neste gjest: gulv, kjøkken, bad og overflater rengjøres, oppvask tas, og avfall kastes i hytterenovasjonen ved E6.",
            f"Vaskes ikke hytta tilfredsstillende, belastes et rengjøringsgebyr. {TODO('FYLL INN: BELØP')}"]),
        ("Røyking, dyr, lading og ro", [
            "Røyking er ikke tillatt i hytta.",
            "Dyr er tillatt. Dyr skal ikke ligge i senger eller sofa, og hår og spor etter dyr fjernes før avreise.",
            "Lading av elbil er ikke tillatt.",
            "Ta hensyn til naboene. Fest og arrangementer er ikke tillatt uten avtale."]),
        ("Ansvar og skader", [
            "Leietaker er ansvarlig for hytta og inventaret i leieperioden og erstatter skader og tap som skyldes uaktsomhet.",
            "Skader og mangler meldes til utleier så snart de oppdages.",
            "Utleier er ikke ansvarlig for forhold utenfor utleiers kontroll, som strømbrudd, vær eller stengte veier og skianlegg."]),
        ("Brannsikkerhet", [
            "Gjør deg kjent med røykvarslere, slokkeutstyr og rømningsveier ved ankomst.",
            "Levende lys skal ikke forlates uten tilsyn."]),
        ("Kontakt", [
            "Utleier er Namsen Utleie, AKRI Holding AS. Henvendelser om oppholdet sendes til post@namsenutleie.no eller +47 95 94 68 55."]),
    ]


def p_hytte(c):
    terms = "".join(acc(f"{i}. {h}", f'<ul class="tick">{"".join(f"<li>{x}</li>" for x in items)}</ul>')
                    for i, (h, items) in enumerate(hytte_terms(), 1))
    pris = 'Pris og ledige datoer finner du på Airbnb. Du kan også kontakte oss direkte på <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a>.' if AIRBNB_HYTTE else 'Send oss en forespørsel om datoer, så svarer vi med pris.'
    return f"""<main>
{scene(c, 'hytte-vinter-kveld.jpg', 'Mørk hytte en vinterkveld, med lys over døra, stoler på verandaen og rimfrost i trærne', ['Hytte ved', 'Grong skisenter'], cls='split', h='h1', eager=True, tag='Til leie',
       sub=f'Hytte til leie med to soverom og hems, i hyttefeltet nær heis og skistue. Alpint, langrenn og snøskuter i samme område. {pris}',
       cta=hytte_book())}
{scene(c, 'hytte-vinter-dag.jpg', 'Hytta på dagtid med snø på taket, overbygd veranda og furu bak', ['Skia av.', 'Støvlene i gangen.', 'Nå er du fremme.'], cls='split fl r')}
{facts([('5', 'gjester'), ('2 + hems', 'soverom'), ('Gulvvarme', 'i stue, bad og yttergang'), ('Kodelås', 'selvbetjent innsjekk')])}
{hyttefelt(c)}
{scene(c, 'omr-bakke-kveld.jpg', 'Alpinbakken ved Grong skisenter opplyst av flomlys en vinterkveld', ['Bakken er tent', 'når mørket kommer.'],
       sub='Grong skisenter har flomlys i bakken, så skidagen trenger ikke slutte når sola går ned. Sjekk åpningstidene hos skisenteret før turen.')}
{duo(c, 'hytte-stue-sofa.jpg', 'Stue med hjørnesofa, pyntede puter, salongbord og lysslynge rundt speilet en vinterkveld', 'Samles i stua',
     '<p>Hjørnesofa, TV og spiseplass i samme rom. Kveldsmat, kortspill og en film når bakken har stengt for dagen.</p>', tag='Stue', ratio='4/3')}
{scene(c, 'hytte-stue-oversikt.jpg', 'Stua med spisebord, saueskinn, hjørnesofa og lysslynge under skrått hvitt tak', ['Høyt under taket,', 'lavt i skuldrene.'], cls='split')}
{duo(c, 'hytte-kjokken.jpg', 'Kjøkken med hvite skap, mørk benkeplate, platetopp, kaffetrakter og vask under vinduet', 'Lag maten sammen',
     '<p>Kjøkken med stekeovn, platetopp, vask og basis kjøkkenutstyr, og spisebordet like ved.</p>', tag='Kjøkken', flip=True)}
{duo(c, 'hytte-spis.jpg', 'Hvitt spisebord med saueskinn på benkene, grønne gardiner og vinduer mot vinterkvelden', 'Plass rundt bordet',
     '<p>Spisebord med benker på begge sider, så alle får plass til frokost før bakken åpner.</p>', tag='Spiseplass', ratio='4/3')}
{gallery(c, 'Soverom, hems og bad',
    [('hytte-sov-dobbel.jpg', 'Soverom med dobbeltseng, hylle med leselamper og kommode', 'Soverom 1: dobbeltseng'),
     ('hytte-sov-koye.jpg', 'Soverom med køyeseng, stige og leselamper', 'Soverom 2: køyeseng'),
     ('hytte-hems-tv.jpg', 'TV på lav benk under skråtaket på hemsen, med lyslenker og vindu', 'Hems: TV og sovesofa'),
     ('hytte-bad.jpg', 'Flislagt bad med dusj, servant og toalett', 'Bad med dusj og toalett'),
],
    text='Ta med eget sengetøy og egne håndklær. Hytta vaskes etter bruk, slik at den er klar til neste gjest.')}
{duo(c, 'hytte-hems-sofa.jpg', 'Hems med rød sovesofa, hvitt bord og lyslenker under skråtaket', 'Egen krok på hemsen',
     '<p>Oppe på hemsen er det sovesofa og egen TV. Et fint sted å trekke seg tilbake, og en ekstra soveplass når dere er flere.</p>', tag='Hems', ratio='4/3')}
{duo(c, 'hytte-veranda.jpg', 'Overbygd veranda med to kurvstoler, lite bord og lykter, med rimfrost i trærne utenfor', 'Kaffe på verandaen',
     '<p>Verandaen er overbygd, med stoler og bord. Her kan du sitte ute også når det snør.</p>', tag='Veranda', flip=True, ratio='3/4')}
{duo(c, 'omr-skuterlopa.jpg', 'Snøskuterløype gjennom snødekt granskog en solskinnsdag, sett fra førersetet', 'Ut i skogen på skuter',
     '<p>Lei snøskuter og henger hos Namsen Utleie og opplev skogen og fjellet rundt Grong. Kjør i merkede løyper, og følg reglene for snøskuterkjøring.</p>',
     tag='Snøskuter', ratio='3/4', extra=f'<div class="row"><a class="btn ghost" href="{c.link("snoskuter")}">Se snøskuterne</a></div>')}
{gallery(c, 'Rundt hytta',
    [('omr-skistua-kveld.jpg', 'Skianlegget en vinterkveld med flomlys og snøproduksjon i bakken', 'Snøproduksjon ved skistua', '4/3'),
     ('omr-grillhytte.jpg', 'Grillhytte med snø på taket, med flomlyst bakke i bakgrunnen', 'Grillhytte ved bakken'),
     ('omr-fjell.jpg', 'Snødekt snaufjell med lav vintersol og skyer', 'Snaufjellet over skoggrensa', '4/3'),
     ('omr-bakke-drone.jpg', 'Alpinbakken sett fra lufta i skumringen, med lys i hyttefeltet på sidene', 'Bakken i skumringen', '4/3'),
     ('omr-preparering.jpg', 'Tråkkemaskin i en nypreparert bakke mellom snødekte trær, sett fra lufta', 'Nypreparert bakke', '4/3'),
     ('omr-skog.jpg', 'Vintersol mellom høye furutrær i snødekt skog', 'Vintersol i skogen'),
     ('omr-skispor.jpg', 'Furutrær og oppkjørt skispor i snøen under blå himmel', 'Skispor mellom furutrærne', '4/3'),
     ('omr-baal.jpg', 'Kaffekopp og pølser på bålpanne en vinterkveld', 'Kaffe og pølser på bålpanna', '4/3'),
     ('omr-bu.jpg', 'Gammel værbitt bu med snø på taket og utsikt over dalen', 'Gammel bu i fjellet'),
     ('omr-anlegg.jpg', 'Skianlegget med parkering, heis og hytter sett fra lufta', 'Skianlegget fra lufta', '4/3')],
    text='Bildene er fra området rundt Grong skisenter.')}
{webcams(c)}
{section(f'''<h2 class="rv">Det praktiske</h2>
  <div class="two">
    <div class="panel"><h3>Nøkkeldata</h3><dl class="spec">
      <dt>Adresse</dt><dd>Dunasetervegen 14, 7870 Grong (ved Grong skisenter)</dd>
      <dt>Soverom</dt><dd>2 + hems</dd>
      <dt>Sengeplasser</dt><dd>Plass til 5: 4 faste (dobbeltseng og køyeseng) + sovesofa på hems</dd>
      <dt>Oppvarming</dt><dd>Elektrisk, gulvvarme i stue, bad og yttergang</dd>
      <dt>Kjøkken</dt><dd>Basis kjøkkenutstyr</dd>
      <dt>Bad</dt><dd>Dusj og toalett</dd>
      <dt>Inn / ut</dt><dd>Inn kl. 14, ut kl. 11 (søndag: ut 16, inn 18)</dd></dl></div>
    <div class="note stack" style="gap:8px"><h3>Dette må du vite</h3><ul class="tick">
      <li>Sengetøy og håndklær må du ta med selv.</li>
      <li>Hytta vaskes etter bruk, slik at den er klar til neste gjest.</li>
      <li>Røyking er ikke tillatt.</li>
      <li>Dyr er tillatt.</li>
      <li>Lading av elbil er ikke tillatt.</li>
      <li>Selvbetjent innsjekk med kodelås.</li></ul></div>
  </div>''', tint=True)}
{section(f'<h2 class="rv">Leievilkår for hytta</h2><div>{terms}</div>')}
{scene(c, 'omr-skuter-fjell.jpg', 'Snøskuter på snødekt fjell med utsikt over dalen en solskinnsdag', ['Klar for', 'en vinterhelg?'],
       sub='Kombiner hytteturen med snøskuter og henger fra Namsen Utleie. Spørsmål? Kontakt oss direkte på <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a>.',
       cta=hytte_book() + f'<a class="btn ghost" href="{c.link("snoskuter")}">Se snøskuterne</a>')}
{tiles(c, 'hytte')}
</main>"""


# ---------- Skjulte gjestesider for hytta ----------
# Bygges til /hytte/info/, /hytte/tv/ og /hytte/utsjekk/. Ikke i menyen, ikke i sitemap, og merket noindex.
# Gjestene får lenken etter bestilling.
HYTTE_ADR = "Dunasetervegen 14, 7870 Grong"
HYTTE_KART = "https://www.google.com/maps/search/?api=1&query=Dunasetervegen+14%2C+7870+Grong"
WIFI_NETT = "Dunasetervegen14"
# Wifi-passordet skal IKKE stå på nettsiden eller i repoet (Andreas 23.12). Gjester får det via Airbnb.
UTSJEKK_SKJEMA = "https://docs.google.com/forms/d/e/1FAIpQLSfjqziGocBXQbcQOA_ZYE62OnLslEbUkvAVjR2JfPbo10xhqA/viewform"  # Lenke til Google Skjema. Når satt, sender /hytte/utsjekk/ gjestene dit.
UTSJEKK_EPOST = "post@namsenutleie.no"  # FormSubmit sender utsjekkene hit. Første innsending gir en aktiveringsepost.
UTSJEKK_OPPGAVER = [
    "Gulv støvsugd og vasket",
    "Bad og toalett vasket",
    "Kjøkken ryddet, oppvask tatt og benker tørket av",
    "Kjøleskap tømt og tørket av",
    "Avfall tatt med og kastet i hytterenovasjonen ved E6",
    "Senger avrevet, eget sengetøy og håndklær tatt med",
    "Hovedkranen for vann skrudd igjen (på badet ved toalettet), og trykket tappet ut av rørene",
    "Varmen står på (skal ikke skrus av)",
    "Vinduer lukket",
    "Døra låst med kodelåsen",
]
UTSJEKK_VARER = ["Zalo", "Oppvasktabletter", "Toalettpapir", "Kluter", "Våtmopper", "Tørrmopper", "Jif-spray"]

GJEST_CSS = """
.gh{background:var(--deep);color:var(--on-deep);padding:22px 0}
.gh .mark{color:var(--on-deep)}
.gtop{background:var(--deep);color:var(--on-deep);padding:40px 0 34px}
.gtop h1{margin:0 0 6px;color:var(--on-deep)}.gtop p{margin:0;color:var(--on-deep-muted)}
.gnav{position:sticky;top:0;z-index:5;background:var(--paper);border-bottom:1px solid var(--line);overflow-x:auto;white-space:nowrap}
.gnav a{display:inline-block;padding:12px 10px;font-weight:600;text-decoration:none;color:var(--brand)}
.gform fieldset{border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:0 0 18px;background:var(--paper)}
.gform legend{font-weight:700;padding:0 6px}
.gform label.cb{display:flex;gap:12px;align-items:flex-start;padding:8px 0;border-bottom:1px solid var(--line);cursor:pointer}
.gform label.cb:last-of-type{border-bottom:0}
.gform input[type=checkbox]{width:22px;height:22px;flex:none;accent-color:var(--brand)}
.gform label.f{display:block;font-weight:600;margin:12px 0 4px}
.gform input[type=text],.gform input[type=date],.gform input[type=tel],.gform textarea{width:100%;padding:10px;border:1px solid var(--line);border-radius:8px;font:inherit;background:var(--paper);color:var(--ink)}
.gform textarea{min-height:90px}
.gform button{width:100%;cursor:pointer;border:0}
dl.spec{display:grid;grid-template-columns:minmax(120px,190px) minmax(0,1fr);gap:0;max-width:820px}
dl.spec dt,dl.spec dd{padding:11px 0;border-top:1px solid var(--line);margin:0}
dl.spec dt{color:var(--ink);font-weight:700;padding-right:18px}
dl.spec dd{text-align:left;font-weight:400;color:var(--ink)}
@media (max-width:560px){dl.spec{grid-template-columns:1fr}dl.spec dt{padding-bottom:0}dl.spec dd{border-top:0;padding-top:2px}}
.nod{max-width:820px;margin-top:22px;background:var(--paper);color:var(--ink);border:1px solid var(--line);border-left:5px solid var(--signal);border-radius:10px;padding:16px 18px}
.nod h3{margin:0 0 10px;font:700 1rem/1.3 var(--body)}
.nod ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}
.nod li{display:flex;flex-direction:column}.nod b{font-size:1.5rem;line-height:1.1}.nod a{color:inherit}
.nod span{font-size:.9rem;color:var(--muted)}
.hp{display:none}
"""


def _gjest_doc(title, body):
    return f"""<!DOCTYPE html>
<html lang="nb"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive"><title>{title} | Namsen Utleie</title>
{FONTS}<link rel="stylesheet" href="{BASE}/style.css?v={CSS_V}"><style>{GJEST_CSS}</style></head>
<body><div class="gh"><div class="wrap"><a class="mark" href="{BASE}/">Namsen <span>Utleie</span></a></div></div>
{body}
<footer class="site-foot"><div class="wrap"><p>Namsen Utleie (AKRI Holding AS) · <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a> · <a href="tel:+4795946855">+47 95 94 68 55</a></p>
<p>Denne siden er for gjester med bekreftet bestilling.</p></div></footer>{JS_LIGHTBOX}</body></html>
"""


def _spec(rows):
    return '<dl class="spec">' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows) + "</dl>"


KAFFE = acc("Slik bruker du kaffetrakteren", (
    '<ol style="margin:0;padding-left:20px;display:grid;gap:6px">'
    '<li>Åpne lokket og fyll vann i vannbeholderen. Bruk graderingen på siden for å se hvor mye vann du har fylt.</li>'
    '<li>Sett det permanente filteret i filterholderen. Det trengs ikke papirfilter.</li>'
    '<li>Ha i kaffe med kaffemålet.</li>'
    '<li>Lukk lokket og sett kannen på varmeplaten.</li>'
    '<li>Trykk <b>On/off</b>. Lampen ved knappen lyser mens kaffen traktes.</li>'
    '<li>Trykk <b>On/off</b> igjen når du er ferdig. Tøm og skyll filteret.</li></ol>'
    '<p class="muted" style="margin:0">Knappene Prog, Hour og Min er til timeren og trengs ikke for vanlig trakting.</p>'))


def p_hytte_info():
    wifi = f"Nettverk: <b>{WIFI_NETT}</b> · Passordet får du av oss før ankomst."
    kort = _spec([
        ("Adresse", f'{HYTTE_ADR} · <a href="{HYTTE_KART}">Åpne i kart</a>'),
        ("Innsjekk", "Fra kl. 14. Søndager fra kl. 18."),
        ("Utsjekk", "Innen kl. 11. Søndager innen kl. 16."),
        ("Nøkkel", "Kodelås på døra. Koden får du tilsendt før ankomst."),
        ("Vann", "Skru på hovedkranen på badet (ved toalettet) når du kommer, og skru den igjen når du drar."),
        ("Wifi", wifi),
        ("Sengeplasser", "Maks 5 gjester: 4 faste sengeplasser, pluss sovesofa på hemsen."),
        ("Ta med", "Sengetøy og håndklær."),
    ])
    ankomst = _spec([
        ("Vann", "Hovedkranen for vann står på badet ved toalettet. Skru den på når du kommer."),
        ("Parkering", "Parkering like ved hytta, på oversida. Er det fullt der, kan du parkere foran hytta, men gi plass til brøyting og til andre biler som skal passere."),
        ("Elbil", "Det er ikke tillatt å lade elbil fra hytta."),
    ])
    hytta = _spec([
        ("Oppvarming", 'Elektrisk, med gulvvarme og panelovn. Se <a href="#varme">Varme i hytta</a>.'),
        ("Kjøkken", "Basis kjøkkenutstyr, vannkoker, kaffetrakter og presskanne."),
        ("Bad", "Bad med dusj og toalett."),
        ("TV i stua", "Smart-TV med apper for strømming. Logg inn med egne kontoer, og husk å logge ut før dere drar."),
        ("TV på hemsen", f'TV med Chromecast. Her velger dere innholdet på telefon eller PC og sender det til TV-en. <a href="{BASE}/hytte/tv/">Slik gjør dere det</a>.'),
        ("Dette finnes", "Støvsuger og vaskesaker, og noe basisvarer: toalettpapir, håndsåpe og oppvasksaker."),
        ("Ta med selv", "Sengetøy (dynetrekk, putevar, laken) og håndklær. Dyner og puter finnes på hytta."),
        ('<span id="senger" style="scroll-margin-top:70px">Sengeplasser</span>', "Maks 5 gjester: 2 i dobbeltsengen, 2 i køyesengen og 1 i sovesofaen på hemsen."),
    ])
    varme = _spec([
        ("Når dere kommer", "Hytta er varmet opp før dere kommer."),
        ("Varmekilder", "Gulvvarme i stua, på badet og i yttergangen, pluss en panelovn i stua."),
        ("Slik justeres varmen", "Juster temperaturen på termostatene med 1–2 grader opp eller ned. Ikke slå av varmen, og ikke bruk ECO-modus. Gulvvarme er treg, og endringer merkes først etter flere timer. Det er derfor best å la temperaturen stå."),
        ("Vinduer og dører", "Hold vinduer og ytterdør lukket. Står de åpne i kulda, slår termostatene av varmen en stund."),
        ("Soverommene", "Soverommene har ikke egen varme. La dørene stå åpne, så kommer varmen inn fra stua."),
        ("Sikkerhet", "Ikke dekk til panelovnen eller tørk klær på den."),
        ("Kaldt eller feil?", 'Er det kaldt, eller viser en termostat feil, <a href="#kontakt">kontakt utleier</a>.'),
        ("Når dere drar", "Ikke skru av varmen. Hytta settes automatisk i sparemodus etter avreise."),
    ])
    regler = ('<ul class="tick"><li>Røyking er ikke tillatt.</li>'
              '<li>Vis vanlig god oppførsel, og ikke vær til sjenanse for naboer eller andre gjester i anlegget.</li>'
              '<li>Dyr er tillatt, men skal ikke ligge i senger eller sofa.</li>'
              '<li>Det er ikke tillatt å lade elbil fra hytta.</li>'
              '<li>Levende lys skal ikke forlates uten tilsyn.</li></ul>')
    avreise = ('<p>Hytta vaskes av gjestene før avreise, slik at den er klar til neste gjest. Vaskeartikler står på hytta.</p>'
               '<p>Vask og rydd først. Ta vannet til slutt, siden dere trenger vannet til vaskingen.</p>'
               '<p><b>Vann:</b> Skru igjen hovedkranen på badet ved toalettet. Åpne deretter en vannkran og la trykket gå ut av rørene.<br>'
               '<b>Varme:</b> Ikke skru av varmen. Hytta settes automatisk i sparemodus etter avreise.</p>'
               '<ul class="tick">' + "".join(f"<li>{x}</li>" for x in UTSJEKK_OPPGAVER) + '</ul>'
               '<p><b>Fyll ut utsjekkskjemaet til slutt.</b> Der krysser du av for det du har gjort og for basisvarer som mangler, '
               'så vi rekker å fylle på til neste gjest.</p>'
               f'<p><a class="btn" href="{BASE}/hytte/utsjekk/">Gå til utsjekkskjemaet</a></p>')
    kontakt = _spec([
        ("Utleier", 'Namsen Utleie · <a href="tel:+4795946855">+47 95 94 68 55</a> · <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a>'),
        ("Bestilling", "Pris, betaling og avbestilling følger bestillingen på Airbnb."),
        ("Skader", "Meld fra til utleier med en gang."),
    ]) + ('<div class="nod"><h3>Nødnumre</h3><ul>'
          '<li><b><a href="tel:110">110</a></b><span>Brann</span></li>'
          '<li><b><a href="tel:112">112</a></b><span>Politi</span></li>'
          '<li><b><a href="tel:113">113</a></b><span>Ambulanse</span></li>'
          '<li><b><a href="tel:116117">116 117</a></b><span>Legevakt</span></li></ul>'
          f'<p style="margin:12px 0 0;font-size:.95rem">Adresse ved nødanrop: <b>{HYTTE_ADR}</b></p></div>')
    nav = "".join(f'<a href="#{a}">{t}</a>' for a, t in [("kort", "Kort fortalt"), ("ankomst", "Ankomst"), ("hytta", "Hytta"), ("varme", "Varme"),
                                                         ("regler", "Husregler"), ("avreise", "Avreise"), ("kontakt", "Kontakt")])
    return (f'<div class="gtop"><div class="wrap"><h1>Velkommen til hytta</h1><p>Praktisk informasjon før og under oppholdet.</p></div></div>'
            f'<nav class="gnav" aria-label="Innhold"><div class="wrap">{nav}</div></nav><main>'
            + section('<h2 id="kort">Kort fortalt</h2>' + kort, tint=True)
            + section('<h2 id="ankomst">Ankomst og parkering</h2>'
                      f'<figure style="margin:0"><img src="{BASE}/images/omr-hyttefelt.jpg" alt="{HF_ALT}" loading="lazy" style="width:100%;height:auto;display:block;border-radius:6px">'
                      '<figcaption style="font-size:.92rem;padding-top:8px">Hyttefeltet ved Grong skisenter. Hytta ligger nær heisen og skistua. Se kartet nedenfor.</figcaption></figure>' + ankomst
                      + f'<figure style="margin:0"><img src="{BASE}/images/hytte-parkering.png" alt="Kart over Dunasetervegen med hytte nr. 14 ringet inn i svart og parkeringsområdene merket med rødt" loading="lazy" style="width:100%;max-width:820px;height:auto;display:block;border-radius:6px;border:1px solid var(--line)">'
                      '<figcaption style="font-size:.92rem;padding-top:8px">Hytta (nr. 14) er ringet inn i svart. Parkering er merket med rødt.</figcaption></figure>')
            + section('<h2 id="hytta">På hytta</h2>' + hytta + KAFFE, tint=True)
            + section('<h2 id="varme">Varme i hytta</h2>' + varme)
            + section('<h2 id="regler">Husregler</h2>' + regler, tint=True)
            + section('<h2 id="avreise">Før avreise</h2>' + avreise)
            + section('<h2 id="kontakt">Kontakt og nødsituasjoner</h2>' + kontakt, tint=True)
            + '</main>')


CAST_HJELP = "https://support.google.com/chromecast/answer/3006709?hl=no"
CAST_HJELP_PC = "https://support.google.com/chromecast/answer/3228332?hl=no"


def p_hytte_tv():
    def steg(*li):
        return '<ol style="margin:0;padding-left:22px;display:grid;gap:10px;max-width:720px">' + "".join(f"<li>{x}</li>" for x in li) + "</ol>"
    ikon = ('<svg viewBox="0 0 24 24" width="22" height="22" role="img" aria-label="Cast-ikonet" style="vertical-align:-5px" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M3 8V6a1 1 0 0 1 1-1h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1h-6"/><path d="M3 12a7 7 0 0 1 7 7M3 15.5A3.5 3.5 0 0 1 6.5 19"/><path d="M3 19h.01"/></svg>')
    return (f'<div class="gtop"><div class="wrap"><h1>TV på hytta</h1><p>Smart-TV i stua og Chromecast på hemsen.</p></div></div><main>'
            + section('<h2>TV i stua</h2><p>TV-en nede er en smart-TV med apper for strømming. Åpne appen på TV-en og logg inn med egen konto. Husk å logge ut før dere drar.</p>', tint=True)
            + section('<h2>TV på hemsen: før dere starter</h2>'
                      '<p>TV-en på hemsen har Chromecast. Dere starter filmen eller serien på telefon, nettbrett eller PC og sender den til TV-en. Det kalles å caste.</p>'
                      + steg('Slå på TV-en, og velg inngangen (HDMI) der Chromecast vises.',
                             f'Koble telefonen eller PC-en til wifi-nettet <b>{WIFI_NETT}</b>. Den må være på samme nett som Chromecast. Mobildata virker ikke.'))
            + section('<h2>Fra telefon eller nettbrett</h2>'
                      + steg('Åpne appen dere vil se fra, for eksempel YouTube eller NRK TV.',
                             f'Trykk på Cast-ikonet {ikon}. Ser dere det ikke, start filmen først. Da kommer det ofte fram i avspilleren.',
                             'Velg Chromecast i listen. Bildet kommer opp på TV-en, og telefonen brukes som fjernkontroll.',
                             'For å avslutte: trykk på Cast-ikonet igjen og velg <b>Koble fra</b>.')
                      + '<p><b>iPhone og iPad:</b> Første gang spør appen om tilgang til lokalt nettverk. Svar ja, ellers finner den ikke TV-en.</p>', tint=True)
            + section('<h2>Fra PC eller Mac</h2>'
                      + steg('Åpne nettleseren Google Chrome, og gå til siden dere vil se.',
                             'Trykk på de tre prikkene øverst til høyre, og velg <b>Cast, lagre og del</b> og deretter <b>Cast…</b>',
                             'Velg Chromecast i listen. Da vises fanen på TV-en. Vil dere vise hele skjermen, velger dere <b>Kilder</b> og <b>Cast skjerm</b> først.',
                             'For å avslutte: trykk på Cast-ikonet ved adressefeltet og velg <b>Stopp casting</b>.'))
            + section('<h2>Hvis det ikke virker</h2><ul class="tick">'
                      f'<li>Sjekk at enheten er på wifi-nettet {WIFI_NETT}, og at VPN er slått av.</li>'
                      '<li>Lukk appen helt og åpne den igjen.</li>'
                      '<li>Noen apper støtter ikke casting fra telefon til alle Chromecast-modeller. Det gjelder blant annet Netflix. Prøv fra Chrome på PC, eller bruk smart-TV-en i stua.</li></ul>'
                      f'<p>Mer hjelp fra Google: <a href="{CAST_HJELP}">caste fra telefon</a> og <a href="{CAST_HJELP_PC}">caste fra PC</a>.</p>'
                      f'<p><a class="btn ghost" href="{BASE}/hytte/info/">Tilbake til gjesteinfo</a></p>', tint=True)
            + '</main>')


def p_hytte_utsjekk():
    if UTSJEKK_SKJEMA:
        return (f'<meta http-equiv="refresh" content="0; url={UTSJEKK_SKJEMA}">'
                '<div class="gtop"><div class="wrap"><h1>Utsjekk</h1><p>Du sendes videre til skjemaet.</p></div></div>'
                f'<main>{section(f"<p><a class=\"btn\" href=\"{UTSJEKK_SKJEMA}\">Åpne utsjekkskjemaet</a></p>")}</main>')
    def cb(n, v):
        return f'<label class="cb"><input type="checkbox" name="{n}" value="{html.escape(v)}"> {v}</label>'
    takk = DOMAIN + "/hytte/utsjekk/takk/"
    form = (f'<form class="gform" action="https://formsubmit.co/{UTSJEKK_EPOST}" method="POST" enctype="multipart/form-data">'
            '<input type="hidden" name="_subject" value="Utsjekk hytte Dunasetervegen 14">'
            f'<input type="hidden" name="_next" value="{takk}">'
            '<input type="hidden" name="_template" value="table">'
            '<input type="text" name="_honey" class="hp" tabindex="-1" autocomplete="off">'
            '<fieldset><legend>Om oppholdet</legend>'
            '<label class="f" for="navn">Navn</label><input type="text" id="navn" name="Navn" required autocomplete="name">'
            '<label class="f" for="tlf">Telefon</label><input type="tel" id="tlf" name="Telefon" autocomplete="tel">'
            '<label class="f" for="fra">Ankomst</label><input type="date" id="fra" name="Ankomst" required>'
            '<label class="f" for="til">Avreise</label><input type="date" id="til" name="Avreise" required></fieldset>'
            '<fieldset><legend>Dette er gjort før avreise</legend>' + "".join(cb("Utført", x) for x in UTSJEKK_OPPGAVER) + '</fieldset>'
            '<fieldset><legend>Dette mangler eller er nesten tomt</legend>' + "".join(cb("Mangler", x) for x in UTSJEKK_VARER)
            + '<label class="f" for="annet">Annet som mangler</label><input type="text" id="annet" name="Mangler (annet)"></fieldset>'
            '<fieldset><legend>Feil, skader eller annet</legend>'
            '<label class="f" for="skader">Er noe ødelagt eller ikke i orden?</label><textarea id="skader" name="Feil og skader"></textarea>'
            '<label class="f" for="bilde">Bilde (valgfritt)</label><input type="file" id="bilde" name="Bilde" accept="image/*">'
            '<label class="f" for="komm">Andre kommentarer</label><textarea id="komm" name="Kommentar"></textarea></fieldset>'
            '<button class="btn" type="submit">Send utsjekk</button></form>')
    return (f'<div class="gtop"><div class="wrap"><h1>Utsjekk</h1><p>Hytta i {HYTTE_ADR}. Det tar under ett minutt.</p></div></div>'
            f'<main>{section(form)}</main>')


def p_hytte_takk():
    return ('<div class="gtop"><div class="wrap"><h1>Takk!</h1><p>Utsjekken er mottatt.</p></div></div>'
            f'<main>{section("<p>Takk for at du tok vare på hytta. God tur hjem!</p>")}</main>')


GJEST_SIDER = {
    "hytte/info": ("Gjesteinfo hytte", p_hytte_info),
    "hytte/tv": ("TV på hytta", p_hytte_tv),
    "hytte/utsjekk": ("Utsjekk hytte", p_hytte_utsjekk),
    "hytte/utsjekk/takk": ("Takk", p_hytte_takk),
}


def p_sim(c):
    return f"""<main>
{scene(c, None, '', ['Racing-simulator', 'til leie'], h='h1', eager=True, cls='half', tag='Simulator',
       sub='Til firmafesten, bursdagen eller helgen. Fullskala simulator med direktedrevet ratt, pedaler i klubbsportklasse og tre 32″ buede skjermer.',
       cta=book(SHOP_P + 'racing-simulator', 'Book nå'))}
{section(f'''<div class="two">
    <div class="panel"><p class="tag">Utstyr</p><h2>Dette får du</h2><dl class="spec">
      <dt>Cockpit</dt><dd>Trak Racer TR160 med Sparco Circuit-sete</dd>
      <dt>Ratt</dt><dd>Fanatec CSL DD 8 Nm, Formula- og Nascar-ratt</dd>
      <dt>Pedaler</dt><dd>Fanatec ClubSport V3 med performance kit</dd>
      <dt>Girspak og håndbrekk</dt><dd>Fanatec</dd>
      <dt>Skjerm</dt><dd>3 × 32″ buede gamingskjermer</dd>
      <dt>PC</dt><dd>Intel Core i9, RTX 2080 Ti, 32 GB RAM</dd></dl></div>
    <div class="panel"><p class="tag">Privat</p><h2>Lei for helgen</h2>
      <p>Perfekt for bursdag eller en helg med trening. Kort opplæring ved utlevering.</p>
      <dl class="spec"><dt>Inntil 4 døgn</dt><dd>{kr(5500)} – minstepris, helgen inkludert</dd><dt>Ekstra døgn</dt><dd>{kr(600)} per døgn</dd><dt>Depositum</dt><dd>{kr(3000)}</dd></dl>
      <p class="price">{kr(5500)} <small>inntil 4 døgn</small></p>{book(SHOP_P + 'racing-simulator', 'Book nå')}</div>
  </div>''')}
{section(f'''<div class="panel"><h2>Bedrift og arrangement</h2>
    <p>Firmafest, messe eller teambuilding – med konkurranse og resultatliste.</p>
    <p>Vi leverer, rigger opp og henter i Namdalen. Pris etter omfang, fra {kr(5500)}.</p>
    <a class="btn ghost" href="{c.link('kontakt')}">Be om tilbud</a></div>
  <p>Utstyret skal stå innendørs og tørt. Se våre <a href="{c.link('vilkar')}">leievilkår</a>.</p>''', tint=True)}
{tiles(c, 'racing-simulator')}
</main>"""


def p_utleie(c):
    rows = [
        ("adria-altea-552-pk-galleri", "adria-eksterior-1.jpg", "Adria Altea 552 PK campingvogn sett utvendig fra front og side",
         "Adria Altea 552 m/3 køyer", "Praktisk campingvogn med 3 køyer og god plass til familieferie. Egenvekt 1310 kg og bredde 230 cm – passer også bak elbil.",
         f"{kr(6500)} <small>per uke · depositum {kr(10000)}</small>"),
        ("snoskuter", "snoskuter-hero.jpg", "To Polaris snøskutere i dyp snø",
         "Snøskuter til leie", "Polaris SKS 800 og PRO RMK 850. Løypeskuter og fjellskuter – alene eller i pakke med henger.",
         f"fra {kr(1990)} <small>per døgn · depositum {kr(5000)}</small>"),
        ("henger", "henger-side.jpg", "Skuter- og varehengeren sett fra siden",
         "Henger til leie", "Skuter- og varehenger. Til snøskuter, flyttelass, hageavfall og annen frakt. Henting i Overhalla.",
         f"fra {kr(700)} <small>per døgn · depositum {kr(2000)}</small>"),
        ("racing-simulator", None, "",
         "Simulator til leie", "Fullskala rigg med tre skjermer. Til bursdagen, helgen eller firmafesten. Levering i Namdalen for bedrifter.",
         f"{kr(5500)} <small>inntil 4 døgn</small>"),
    ]
    if c.live("hytte"):
        rows.insert(0, ("hytte", "hytte-vinter-dag.jpg", "Mørk hytte med snø på taket og overbygd veranda",
                     "Hytte ved Grong skisenter", "Hytte med to soverom og hems, plass til 5. Kort vei til bakken.",
                     ("Pris på Airbnb <small>eller kontakt oss direkte</small>" if AIRBNB_HYTTE else "Pris <small>etter avtale</small>")))
    rows.append(rows.pop(1))  # campingvogna (sommer) sist
    cards = "".join(
        f'<article class="card">{(f'<a class="cardimg" href="{c.link(s)}" tabindex="-1" aria-hidden="true">' + c.img(f, alt) + '</a>') if f else ""}<div class="body"><h2>{t}</h2><p>{d}</p><p class="price">{pr}</p>'
        f'<a class="btn" href="{c.link(s)}">Se detaljer og book</a></div></article>' for s, f, alt, t, d, pr in rows if c.live(s))
    return f"""<main><div class="wrap stack" style="gap:24px">
  <h1>Utleie i Overhalla og Namdalen</h1>
  <p class="lead">Velg utstyr, sjekk tilgjengelighet og betal på nett. Alle priser er inkludert mva.</p>
  <div class="cards" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr))">{cards}</div>
</div></main>"""



def p_om(c):
    return f"""<main><div class="wrap stack">
  <h1>Om oss</h1>
  <p class="lead">Namsen Utleie er et lokalt utleiefirma i Namdalen.</p>
  <p>Vi leier ut en hytte ved Grong skisenter, og campingvogn, snøskuter, henger og praktisk utstyr til privatpersoner og bedrifter. Vi legger vekt på enkel utleie, god tilgjengelighet og ryddige avtaler, enten du trenger utstyret en helg eller over lengre tid.</p>
  <p>Namsen Utleie drives av Andreas K. Rian gjennom AKRI Holding AS og holder til i Overhalla kommune.</p>
  <a class="btn" href="{c.link('kontakt')}">Kontakt oss</a>
</div></main>"""


def p_kontakt(c):
    return f"""<main><div class="wrap stack" style="gap:24px">
  <h1>Kontakt oss</h1>
  <p class="lead">Spørsmål om utstyr, henting eller en bestilling? Send e-post eller ring.</p>
  <div class="two">
    <div class="panel"><h3>E-post</h3><p><a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a></p></div>
    <div class="panel"><h3>Telefon</h3><p><a href="tel:+4795946855">+47 95 94 68 55</a></p></div>
    <div class="panel"><h3>Henting</h3><p>Namsen Utleie (AKRI Holding AS)<br>Svalivegen 84, 7863 Overhalla</p></div>
  </div>
</div></main>"""


TERMS = [
    ("1. Bestilling og betaling", ["Hele leiesummen betales ved bestilling, via digitale betalingsløsninger.", "Bestillingen er bindende når den er bekreftet.", "Depositum kan kreves for enkelte objekter."]),
    ("2. Henting og levering", ["Utstyret hentes og leveres på avtalt sted og til avtalt tid.", "Leietaker skal kontrollere utstyret ved henting.", "Avvik må meldes før bruken starter."]),
    ("3. Ansvar og bruk", ["Leietaker skal bruke utstyret forsvarlig, i tråd med trafikkregler og bruksanvisninger.", "Leietaker må selv sørge for riktig førerkortklasse og tillatt totalvekt.", "Kjøring utenfor Norge krever særskilt avtale."]),
    ("4. Skader og tap", ["Leietaker har fullt erstatningsansvar for skader og mangler i leieperioden.", f"Egenandel ved kaskoskade er inntil {kr(10000)}.", f"Et administrasjonsgebyr på {kr(1000)} kan komme i tillegg."]),
    ("5. Forsinket levering", [f"Ved forsinkelse belastes leietaker {kr(500)} per påbegynt time, med mindre annet er avtalt.", "Hvis forsinkelsen hindrer neste utleieforhold, kan leietaker holdes ansvarlig for utleierens øvrige tap."]),
    ("6. Rengjøring", ["Utstyret skal leveres tilbake rengjort og tømt for avfall.", f"Ved manglende rengjøring faktureres et gebyr etter tidsbruk og omfang, minimum {kr(500)}."]),
    ("7. Særskilte vilkår: Campingvogn", ["Leietaker må være minst 23 år.", "Røyking og husdyr er forbudt innvendig.", f"Toalett og vanntanker må tømmes før retur. Ved brudd belastes {kr(1500)}."]),
    ("8. Særskilte vilkår: Tilhenger", ["Lasten må sikres forsvarlig etter gjeldende forskrifter.", "Maksimal nyttelast må ikke overskrides.", "Skader på drag, lemmer eller lys skal meldes straks."]),
    ("9. Særskilte vilkår: Småutstyr", ["Utstyr som bruker drivstoff leveres tilbake med full tank.", "Bruk av feil drivstoff medfører fullt erstatningsansvar.", "Utstyret skal være rengjort for jord og gress."]),
    ("10. Avbestilling", ["Avbestilling inntil 7 dager før gir full refusjon.", f"Avbestilling 2–7 dager før gir 50{NB}% refusjon.", "Avbestilling senere enn 48 timer før gir ingen refusjon."]),
    ("11. Kansellering fra utleier", ["Ved teknisk svikt eller skade som gjør utstyret uegnet for utleie, kan utleier kansellere bestillingen.", "Leietaker får hele beløpet refundert."]),
    ("12. Kontakt", ['E-post: <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a>', 'Telefon: <a href="tel:+4795946855">+47 95 94 68 55</a>']),
]


def p_vilkar(c):
    secs = "".join(f'<section><h2>{t}</h2><ul class="tick">{"".join(f"<li>{x}</li>" for x in items)}</ul></section>' for t, items in TERMS)
    return f"""<main><div class="wrap stack" style="gap:24px">
  <h1>Vilkår for utleie</h1>
  <p class="lead">Namsen Utleie drives av AKRI Holding AS. Vilkårene er sist oppdatert januar 2026.</p>
  <div class="terms">{secs}</div>
</div></main>"""


PERSONVERN = [
    ("Hvem er ansvarlig", ["AKRI Holding AS (org.nr. 919 050 373), Svalivegen 84, 7863 Overhalla, er behandlingsansvarlig for personopplysninger som behandles i forbindelse med Namsen Utleie og dette nettstedet.",
                           'Kontakt: <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a> eller <a href="tel:+4795946855">+47 95 94 68 55</a>.']),
    ("Henvendelser og bestillinger", ["Når du kontakter oss på e-post eller telefon, bruker vi opplysningene til å svare deg og gjennomføre en eventuell leieavtale. Grunnlaget er avtale og vår berettigede interesse i å svare på henvendelser.",
                                      "Snøskuter, henger og campingvogn bestilles i nettbutikken vår hos Booqable. Hytta bestilles gjennom Airbnb. Der gjelder også Booqables og Airbnbs egne personvernerklæringer. Vi får opplysningene som trengs for å gjennomføre leieforholdet.",
                                      "Opplysninger om bestillinger oppbevares så lenge det er nødvendig for leieforholdet, og ellers så lenge bokføringsregelverket krever."]),
    ("Måling av annonser med Meta Pixel", ["Hvis du godtar det, bruker vi Meta Pixel fra Meta Platforms Ireland Ltd. (Facebook og Instagram). Den måler hvordan annonsene våre virker og gjør det mulig å vise annonser til personer som har besøkt nettstedet.",
                                           "Pixelen lastes ikke før du har trykket «Godta alle» eller krysset av for markedsføring og lagret valget. Uten samtykke sendes ingenting til Meta fra nettstedet vårt.",
                                           "Med samtykke registreres hvilke sider du besøker, når du ser på et utleieobjekt, når du trykker deg videre til bestilling hos Booqable eller Airbnb, og når du trykker på e-postadressen eller telefonnummeret vårt. Meta mottar i tillegg IP-adresse og opplysninger om nettleser og enhet, og setter informasjonskapslene _fbp og _fbc (inntil 90 dager).",
                                           "Vi sender ikke navn, e-postadresse eller telefonnummer til Meta.",
                                           "Merk: Nettbutikken vår hos Booqable (namsen-utleie.booqableshop.com), der snøskuter, henger og campingvogn bestilles, bruker også Meta Pixel. Der lastes den uten at du blir spurt først, fordi Booqable ikke har en samtykkeløsning for butikken. Den registrerer besøk, visning av produkter, handlekurv, start av betaling og fullførte bestillinger med beløp. Valget ditt på denne nettsiden gjelder ikke i nettbutikken.",
                                           "Grunnlaget er samtykke (personvernforordningen artikkel 6 nr. 1 bokstav a, og reglene om informasjonskapsler i ekomloven). Vi og Meta er felles ansvarlige for innsamlingen og overføringen til Meta. Metas videre bruk følger Metas egen personvernerklæring. Meta kan overføre opplysninger til USA. Meta Platforms, Inc. er sertifisert under EU–US Data Privacy Framework.",
                                           'Du kan når som helst trekke tilbake samtykket med knappen «Endre samtykke» øverst på denne siden eller «Informasjonskapsler» nederst på hver side. Da stopper målingen, og informasjonskapslene _fbp og _fbc slettes fra nettleseren.']),
    ("Nettsidestatistikk med Google Analytics", ["Hvis du velger nettsidestatistikk, bruker vi Google Analytics 4 fra Google Ireland Limited for å måle sidevisninger, trafikkilder og klikk videre til Airbnb. Google får nettleser- og enhetsopplysninger, siden som vises, henvisende domene, eventuelle kampanjemerker og en hendelse som viser at du klikket videre til Airbnb. Vi sender ikke selve bestillingen, skjemaopplysninger, navn eller kontaktopplysninger. Klikket er ikke en bekreftet bestilling. Google opplyser at IP-adresser ikke logges eller lagres i GA4.",
                                                "Grunnlaget er samtykke. Analyseinformasjonskapslene (_ga og _ga_*) varer i opptil seks måneder. Du kan trekke tilbake samtykket under Informasjonskapsler; da slås målingen av og analyseinformasjonskapslene slettes fra nettleseren.",
                                                'Google kan behandle opplysninger utenfor EØS. Les mer i <a href="https://policies.google.com/technologies/partner-sites?hl=no">Googles informasjon om partnernettsteder</a>.']),
    ("Annonselenker (UTM)", ["Lenker fra annonsene våre kan inneholde kampanjemerker (utm_source, utm_campaign og lignende). Har du godtatt måling, husker nettleseren disse merkene til du lukker fanen, og de legges på lenkene til nettbutikken hos Booqable. Merkene sier hvilken annonse du kom fra, ikke hvem du er."]),
    ("Lagring i nettleseren", ["Valgene dine for statistikk og markedsføring lagres i nettleserens lokale lagring (nu-samtykke) i 12 måneder, så vi ikke spør på hver side. Dette er nødvendig for å huske valget ditt."]),
    ("Andre tjenester på nettstedet", ["Nettstedet driftes på GitHub Pages (GitHub, Inc.). GitHub behandler IP-adresser for å levere sidene og sikre tjenesten.",
                                       "Skriftene lastes fra Google Fonts. Nettleseren din henter dem fra Googles servere, og Google mottar da IP-adressen din.",
                                       "Webkameraene fra Grong skisenter vises fra tjenesten rtsp.me. Når en side med webkamera lastes, mottar tjenesten IP-adressen din."]),
    ("Dine rettigheter", ["Du har rett til innsyn i, retting og sletting av opplysninger om deg, og til å protestere mot eller begrense behandlingen. Kontakt oss på e-post.",
                          'Du kan klage til <a href="https://www.datatilsynet.no/">Datatilsynet</a> hvis du mener vi behandler personopplysninger i strid med regelverket.']),
]


def p_personvern(c):
    secs = "".join(f'<section><h2>{t}</h2><ul class="tick">{"".join(f"<li>{x}</li>" for x in items)}</ul></section>' for t, items in PERSONVERN)
    knapp = '' if c.preview else '<p><button type="button" class="btn" data-samtykke>Endre samtykke</button></p>'
    return f"""<main><div class="wrap stack" style="gap:24px">
  <h1>Personvern og informasjonskapsler</h1>
  <p class="lead">Slik behandler Namsen Utleie (AKRI Holding AS) personopplysninger. Sist oppdatert 12. desember 2026.</p>
  {knapp}
  <div class="terms">{secs}</div>
</div></main>"""


BODY = {"personvern": p_personvern, "": p_home, "utleie": p_utleie, "adria-altea-552-pk-galleri": p_vogn, "snoskuter": p_skuter, "henger": p_henger, "hytte": p_hytte,
        "racing-simulator": p_sim, "om-oss": p_om, "kontakt": p_kontakt, "vilkar": p_vilkar}

OG_IMG = {"": "hytte-vinter-kveld.jpg", "hytte": "hytte-vinter-kveld.jpg", "snoskuter": "snoskuter-hero.jpg", "henger": "henger-side.jpg",
          "utleie": "hytte-vinter-dag.jpg", "adria-altea-552-pk-galleri": "adria-eksterior-1.jpg"}

# Tittel (helst under ca. 60 tegn) og metabeskrivelse (ca. 120–160 tegn) per side. Lokale søkeord først.
META = {
    "": ("Hytte til leie ved Grong skisenter | Namsen Utleie",
         "Lei hytte ved Grong skisenter, kort vei til heis og skistue. Plass til 5, gulvvarme og kodelås. Snøskuter, henger og campingvogn fra Overhalla."),
    "utleie": ("Utleie i Namdalen: hytte, snøskuter, henger | Namsen Utleie",
               "Hytteutleie ved Grong skisenter, og utleie av snøskuter, henger og campingvogn i Overhalla og Namdalen. Se priser og book på nett."),
    "adria-altea-552-pk-galleri": ("Leie campingvogn i Namdalen | Adria Altea 552 PK",
                                   f"Lei campingvogn i Overhalla og Namdalen. Adria Altea 552 PK med dobbeltseng, tre køyer og eget bad. Sommerutleie, {kr(6500)} per uke."),
    "snoskuter": ("Leie snøskuter i Overhalla og Namdalen | Namsen Utleie",
                  f"Lei Polaris snøskuter i Overhalla, nær Grong. SKS 800 og PRO RMK 850, alene eller i pakke med skuterhenger. Fra {kr(1990)} per døgn."),
    "henger": ("Leie henger i Overhalla – skuter- og varehenger | Namsen Utleie",
               f"Lei skuter- og varehenger i Overhalla. Til snøskuter, flyttelass og hageavfall. Fra {kr(700)} per døgn, henting i Overhalla."),
    "racing-simulator": ("Leie racing-simulator i Namdalen | Namsen Utleie", "Lei profesjonell racing-simulator med Fanatec-utstyr og tre skjermer."),
    "hytte": ("Hytteutleie ved Grong skisenter – hytte for 5 | Namsen Utleie",
              "Lei hytte i Dunasetervegen 14 ved Grong skisenter, nær heis og skistue. To soverom og hems, plass til 5, gulvvarme. Book på Airbnb eller direkte."),
    "om-oss": ("Om Namsen Utleie – utleie i Overhalla og Namdalen", "Namsen Utleie er et lokalt utleiefirma i Overhalla, drevet av AKRI Holding AS. Hytte ved Grong skisenter, snøskuter, henger og campingvogn."),
    "kontakt": ("Kontakt Namsen Utleie i Overhalla", "Kontakt Namsen Utleie på post@namsenutleie.no eller +47 95 94 68 55. Henting i Svalivegen 84, 7863 Overhalla."),
    "personvern": ("Personvern og informasjonskapsler | Namsen Utleie", "Slik behandler Namsen Utleie (AKRI Holding AS) personopplysninger, og hvordan du godtar, avslår eller trekker tilbake samtykke til måling med Meta Pixel."),
    "vilkar": ("Vilkår for utleie | Namsen Utleie", "Vilkår for leie av snøskuter, henger, campingvogn og utstyr hos Namsen Utleie (AKRI Holding AS): betaling, ansvar, rengjøring og avbestilling."),
}

ORG = {
    "@type": "LocalBusiness", "@id": DOMAIN + "/#firma", "name": "Namsen Utleie",
    "legalName": "AKRI Holding AS", "url": DOMAIN + "/", "email": "post@namsenutleie.no", "telephone": "+4795946855",
    "image": DOMAIN + "/images/hytte-vinter-kveld.jpg",
    "address": {"@type": "PostalAddress", "streetAddress": "Svalivegen 84", "postalCode": "7863", "addressLocality": "Overhalla", "addressCountry": "NO"},
    "areaServed": ["Overhalla", "Grong", "Namdalen", "Trøndelag"],
    "identifier": {"@type": "PropertyValue", "propertyID": "Organisasjonsnummer", "value": "919050373"},
}


def jsonld(slug):
    """Strukturerte data (schema.org). Bare fakta som også står på siden."""
    url = DOMAIN + ("/" + slug + "/" if slug else "/")
    g = [ORG, {"@type": "WebSite", "@id": DOMAIN + "/#nettsted", "url": DOMAIN + "/", "name": "Namsen Utleie", "inLanguage": "nb-NO", "publisher": {"@id": ORG["@id"]}}]
    if slug == "hytte":
        hytte = {
            "@type": "House", "@id": url + "#hytta", "name": "Hytte ved Grong skisenter", "url": url,
            "description": "Hytte med to soverom og hems ved Grong skisenter, nær heis og skistue. Plass til 5: fire faste sengeplasser og sovesofa på hemsen.",
            "image": [DOMAIN + "/images/" + f for f in ("hytte-vinter-kveld.jpg", "hytte-vinter-dag.jpg", "hytte-stue-sofa.jpg", "hytte-spis.jpg", "hytte-kjokken.jpg")],
            "address": {"@type": "PostalAddress", "streetAddress": "Dunasetervegen 14", "postalCode": "7870", "addressLocality": "Grong", "addressCountry": "NO"},
            "numberOfRooms": 2, "numberOfBedrooms": 2, "numberOfBathroomsTotal": 1,
            "petsAllowed": True, "smokingAllowed": False,
            "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": n, "value": True}
                               for n in ("Gulvvarme", "Kjøkken", "Bad med dusj", "Overbygd veranda", "Selvbetjent innsjekk med kodelås")],
            "containedInPlace": {"@type": "Place", "name": "Grong skisenter"},
            "provider": {"@id": ORG["@id"]},
        }
        g.append(hytte)
    if slug:
        g.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Hjem", "item": DOMAIN + "/"},
            {"@type": "ListItem", "position": 2, "name": PAGES[slug][1], "item": url}]})
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False) + '</script>'



def header(c, cur):
    def li(s):
        on = ' aria-current="page"' if (s == cur or (s == "utleie" and cur in SUB_NAV)) else ""
        return f'<li><a href="{c.link(s)}"{on}>{PAGES[s][1]}</a></li>'
    over = " over" if cur in HERO else ""
    out = (f'<header class="site-head{over}"><div class="wrap"><a class="mark" href="{c.link("")}">Namsen <span>Utleie</span></a>'
           f'<nav aria-label="Hovedmeny"><ul>{"".join(li(s) for s in MAIN_NAV)}</ul></nav></div></header>')
    if cur == "utleie":
        sub = "".join(f'<li><a href="{c.link(s)}">{PAGES[s][1]}</a></li>' for s in SUB_NAV if c.live(s))
        out += f'<div class="subnav"><div class="wrap"><nav aria-label="Utstyr"><ul>{sub}</ul></nav></div></div>'
    return out


def footer(c):
    return f"""<footer class="site-foot"><div class="wrap">
  <div class="stack"><a class="mark" href="{c.link('')}">Namsen <span>Utleie</span></a>
    <p>Hytte ved Grong skisenter, og utleie av snøskuter, henger, campingvogn{' og racing-simulator' if c.live('racing-simulator') else ''} i Namdalen.</p>
    <p>© 2026 Namsen Utleie (AKRI Holding AS). Alle rettigheter reservert.</p></div>
  <div class="stack"><h2>Kontakt oss</h2>
    <address>Namsen Utleie (AKRI Holding AS)<br>Svalivegen 84, 7863 Overhalla<br>
    <a href="mailto:post@namsenutleie.no">post@namsenutleie.no</a><br><a href="tel:+4795946855">+47 95 94 68 55</a></address></div>
  <div class="stack"><h2>Snarveier</h2>
    <a href="{c.link('utleie')}">Alt utstyr</a><a href="{c.link('vilkar')}">Vilkår</a><a href="{c.link('personvern')}">Personvern</a>{'' if c.preview else '<button type="button" class="lenke" data-samtykke>Informasjonskapsler</button>'}</div>
</div></footer>"""


CSS_V = ""


def build_site():
    dist = os.path.join(ROOT, "dist")
    shutil.rmtree(dist, ignore_errors=True)
    os.makedirs(os.path.join(dist, "images"))
    c = Ctx(False)
    global CSS_V
    CSS_V = hashlib.md5((CSS + SAMTYKKE_CSS).encode()).hexdigest()[:8]
    with open(os.path.join(dist, "style.css"), "w") as f:
        f.write(CSS.strip() + "\n" + SAMTYKKE_CSS.strip() + "\n")
    urls = []
    for slug in PAGES:
        if slug in DRAFT:
            continue
        title, desc = META[slug]
        url = DOMAIN + ("/" + slug + "/" if slug else "/")  # GitHub Pages serverer mapper med skråstrek; uten gir det omdirigering
        urls.append(url)
        og_img = OG_IMG.get(slug, 'adria-eksterior-1.jpg')
        doc = f"""<!DOCTYPE html>
<html lang="nb"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website"><meta property="og:url" content="{url}"><meta property="og:image" content="{DOMAIN}/images/{og_img}">
<meta name="google-site-verification" content="HFI8kC4AWY1dNSrOI0LtaVZHcxh3-1EM1dCLxW9t1O4"><meta property="og:site_name" content="Namsen Utleie"><meta property="og:locale" content="nb_NO"><meta name="twitter:card" content="summary_large_image">
{jsonld(slug)}
{FONTS}<link rel="stylesheet" href="{BASE}/style.css?v={CSS_V}"></head>
<body>{header(c, slug)}{BODY[slug](c)}{footer(c)}{JS_REVEAL}{JS_LIGHTBOX}{samtykke_js(slug)}</body></html>
"""
        doc = re.sub(r'\s*<mark class="todo">.*?</mark>', '', doc)  # gule utfyllingsfelt vises bare i forhåndsvisningen
        d = os.path.join(dist, slug)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w") as f:
            f.write(doc)
    for slug, (title, fn) in GJEST_SIDER.items():
        d = os.path.join(dist, slug)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w") as f:
            f.write(_gjest_doc(title, fn()))
    with open(os.path.join(dist, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"  <url><loc>{u}</loc><lastmod>{datetime.date.today().isoformat()}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    with open(os.path.join(dist, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {DOMAIN}/sitemap.xml\n")
    open(os.path.join(dist, ".nojekyll"), "w").close()
    with open(os.path.join(dist, "index.html")) as f:  # 404-siden skal ikke indekseres som en kopi av forsiden
        side404 = f.read().replace('<link rel="canonical" href="' + DOMAIN + '/">', '<meta name="robots" content="noindex">', 1)
    with open(os.path.join(dist, "404.html"), "w") as f:
        f.write(side404)
    with open(os.path.join(ROOT, "fetch-images.sh"), "w") as f:
        f.write("#!/bin/sh\n# Henter bilder som mangler i images/. Kjøres av GitHub Actions.\nset -u\nmkdir -p images\n")
        for name, src in IMAGES.items():
            f.write(f'[ -s "images/{name}" ] || curl -fsSL --retry 3 -o "images/{name}" "{src}" || echo "MANGLER: {name}"\n')
    src_img = os.path.join(ROOT, "images")
    if os.path.isdir(src_img):
        for fn in os.listdir(src_img):
            sp = os.path.join(src_img, fn)
            if os.path.isdir(sp):
                shutil.copytree(sp, os.path.join(dist, "images", fn))
            else:
                shutil.copy(sp, os.path.join(dist, "images", fn))
    zpath = os.path.join(ROOT, "namsenutleie-nettsted.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(dist):
            for fn in files:
                full = os.path.join(base, fn)
                z.write(full, os.path.relpath(full, dist))
        z.write(os.path.join(ROOT, "build.py"), "kilde/build.py")


def build_preview():
    c = Ctx(True)
    views = "".join(
        f'<div class="view" id="{PAGES[s][0]}" data-title="{html.escape(PAGES[s][1])}">{header(c, s)}{BODY[s](c)}</div>' for s in PAGES)
    names = [PAGES[s][0] for s in PAGES]
    doc = f"""<!DOCTYPE html>
<html lang="nb"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Namsen Utleie nettside</title>
{FONTS}<style>{CSS}
.js .view{{display:none}} .js .view.on{{display:block}} .view{{position:relative}}
.banner{{background:var(--signal);color:#fff;font-size:.9rem;padding:8px 20px;text-align:center}}
</style></head>
<body><div class="banner">Forhåndsvisning, ikke publisert. Gule felt må fylles inn.</div>
{views}{footer(c)}
<script>
(function(){{
  var names={names!r};
  document.documentElement.classList.add('js');
  function show(){{
    var h=(location.hash||'').slice(1); if(names.indexOf(h)<0) h='hjem';
    names.forEach(function(n){{document.getElementById(n).classList.toggle('on',n===h);}});
    window.scrollTo(0,0);
  }}
  window.addEventListener('hashchange',show); show();
}})();
</script>{JS_REVEAL}{JS_LIGHTBOX}</body></html>
"""
    os.makedirs(os.path.join(ROOT, "preview"), exist_ok=True)
    with open(os.path.join(ROOT, "preview", "index.html"), "w") as f:
        f.write(doc)
    pimg = os.path.join(ROOT, "preview", "images")
    shutil.rmtree(pimg, ignore_errors=True)
    os.makedirs(pimg)
    for d in ("images", "utkast-bilder"):
        if os.path.isdir(os.path.join(ROOT, d)):
            for fn in os.listdir(os.path.join(ROOT, d)):
                if os.path.isdir(os.path.join(ROOT, d, fn)):
                    continue
                shutil.copy(os.path.join(ROOT, d, fn), os.path.join(pimg, fn))


if __name__ == "__main__":
    build_site()
    build_preview()
    print("ok")
