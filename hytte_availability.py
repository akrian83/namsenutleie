"""Read-only availability for one Airbnb listing. Never export event metadata."""
import datetime as dt
import html
import json
import os
import re
import urllib.request
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc
OSLO = ZoneInfo("Europe/Oslo")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def blocked_ranges(payload, today):
    lines = re.sub(r"\r?\n[ \t]", "", payload).splitlines()
    if not lines or lines[0] != "BEGIN:VCALENDAR" or lines[-1] != "END:VCALENDAR":
        raise ValueError("invalid calendar")
    span = []
    event = None
    limit = today + dt.timedelta(days=180)
    for line in lines:
        if line == "BEGIN:VEVENT":
            if event is not None:
                raise ValueError("nested event")
            event = {}
        elif line == "END:VEVENT":
            if event is None:
                raise ValueError("invalid event")
            if event.get("STATUS") != "CANCELLED" and event.get("TRANSP") != "TRANSPARENT":
                if event.keys() & {"RRULE", "RDATE", "EXDATE", "RECURRENCE-ID"}:
                    raise ValueError("recurrence not supported")
                def date(key):
                    value = event[key]
                    if not re.fullmatch(r"\d{8}", value):
                        raise ValueError("expected all-day date")
                    return dt.datetime.strptime(value, "%Y%m%d").date()
                start, end = date("DTSTART"), date("DTEND")
                if end <= start:
                    raise ValueError("invalid range")
                if end > today and start < limit:
                    span.append((max(start, today), min(end, limit)))
            event = None
        elif event is not None and ":" in line:
            key, value = line.split(":", 1)
            key = key.split(";")[0].upper()
            if key in {"DTSTART", "DTEND", "STATUS", "TRANSP", "RRULE", "RDATE", "EXDATE", "RECURRENCE-ID"}:
                if key in event:
                    raise ValueError("duplicate date field")
                event[key] = value
    if event is not None:
        raise ValueError("unfinished event")
    merged = []
    for start, end in sorted(span):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return {"through": limit.isoformat(), "blocked": [[a.isoformat(), b.isoformat()] for a, b in merged]}


def snapshot(url):
    if not url:
        return None
    try:
        u = urlsplit(url.strip())
        if (u.scheme != "https" or u.netloc not in {"www.airbnb.com", "www.airbnb.no", "airbnb.com", "airbnb.no"}
                or u.path != "/calendar/ical/1830544246660846177.ics" or u.fragment):
            raise ValueError("wrong calendar source")
        with urllib.request.build_opener(NoRedirect()).open(url.strip(), timeout=12) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("calendar too large")
        now = dt.datetime.now(UTC)
        return dict(blocked_ranges(raw.decode("utf-8-sig"), now.astimezone(OSLO).date()), updated=now.isoformat())
    except Exception:
        # Do not display URL, third-party response text or reservation data.
        print("Airbnb calendar unavailable; keeping direct booking link.")
        return None


CALENDAR = snapshot(os.getenv("AIRBNB_HYTTE_ICAL_URL"))



def calendar_markup(booking_url):
    if not CALENDAR or not booking_url:
        return ""
    data = html.escape(json.dumps(CALENDAR), quote=True)
    url = html.escape(booking_url, quote=True)
    return f'''<section class="panel" id="hytte-kalender" data-availability="{data}" aria-labelledby="hytte-kalender-tittel">
      <h2 id="hytte-kalender-tittel">Kalenderglimt</h2>
      <p>Se hvilke netter som er sperret. Airbnb bekrefter ledighet, pris og bestilling.</p>
      <div class="hc-month" id="hc-month" hidden>
        <div class="hc-nav"><button type="button" id="hc-prev" aria-label="Forrige måned">&larr;</button>
        <strong id="hc-title" aria-live="polite"></strong><button type="button" id="hc-next" aria-label="Neste måned">&rarr;</button></div>
        <table aria-labelledby="hc-title"><thead><tr>
          <th scope="col" aria-label="Mandag">Ma</th><th scope="col" aria-label="Tirsdag">Ti</th>
          <th scope="col" aria-label="Onsdag">On</th><th scope="col" aria-label="Torsdag">To</th>
          <th scope="col" aria-label="Fredag">Fr</th><th scope="col" aria-label="Lørdag">Lø</th><th scope="col" aria-label="Søndag">Sø</th>
        </tr></thead><tbody id="hc-days"></tbody></table>
        <div class="hc-legend"><span><b class="hc-open" aria-hidden="true"></b> Ikke sperret</span>
          <span><b class="hc-block" aria-hidden="true"></b> Sperret</span></div>
      </div>
      <small id="hc-note" role="status">Sjekk oppdaterte datoer direkte på Airbnb.</small>
      <div class="row"><a class="btn" href="{url}">Se pris og bestill på Airbnb</a></div>
      </section>''' + STYLE + SCRIPT


STYLE = """<style>
#hytte-kalender .hc-month{max-width:30rem;width:100%}
#hytte-kalender .hc-nav{display:flex;align-items:center;justify-content:space-between;gap:.5rem;margin-bottom:.25rem}
#hytte-kalender .hc-nav button{background:var(--paper);color:var(--ink);border:1px solid var(--line);border-radius:4px;width:44px;height:44px;font:inherit;cursor:pointer}
#hytte-kalender .hc-nav button:disabled{opacity:.4;cursor:default}
#hytte-kalender table{width:100%;table-layout:fixed;border-collapse:separate;border-spacing:4px}
#hytte-kalender th{font-size:.8rem;font-weight:600;color:var(--muted)}
#hytte-kalender td{text-align:center;height:2.1rem;font-size:.9rem;border-radius:4px}
#hytte-kalender .hc-open{background:#dcece3;color:#183b2c}
#hytte-kalender .hc-block{background:#ead9d1;color:#713c32;text-decoration:line-through}
#hytte-kalender .hc-inactive{color:var(--muted);opacity:.65}
#hytte-kalender .hc-legend{display:flex;flex-wrap:wrap;gap:1rem;font-size:.85rem;margin-top:.35rem}
#hytte-kalender .hc-legend span{display:flex;align-items:center;gap:.4rem}
#hytte-kalender .hc-legend b{width:1em;height:1em;border-radius:3px}
</style>"""


SCRIPT = """<script>
(() => {
  const box = document.getElementById('hytte-kalender');
  const {updated, through, blocked} = JSON.parse(box.dataset.availability);
  const stamp = Date.parse(updated);
  const note = document.getElementById('hc-note');
  if (!Number.isFinite(stamp) || stamp > Date.now() + 300000 || Date.now() - stamp > 6 * 3600000) {
    note.textContent = 'Kalenderen er ikke nylig oppdatert. Sjekk datoene direkte på Airbnb.';
    return;
  }
  const today = new Intl.DateTimeFormat('sv-SE', {timeZone:'Europe/Oslo',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
  const first = new Date(today.slice(0,7)+'-01T00:00:00Z');
  const monthName = new Intl.DateTimeFormat('nb-NO',{month:'long',year:'numeric',timeZone:'UTC'});
  const dayName = new Intl.DateTimeFormat('nb-NO',{dateStyle:'long',timeZone:'UTC'});
  const prev = document.getElementById('hc-prev'), next = document.getElementById('hc-next');
  const days = document.getElementById('hc-days');
  let offset = 0;
  function month(i){return new Date(Date.UTC(first.getUTCFullYear(),first.getUTCMonth()+i,1));}
  function render(){
    const m=month(offset), stop=month(offset+1);
    const pad=(m.getUTCDay()+6)%7;
    const count=Math.round((stop-m)/86400000);
    const rows=document.createDocumentFragment();
    for(let i=0;i<Math.ceil((pad+count)/7)*7;i++){
      if(i%7===0)rows.appendChild(document.createElement('tr'));
      const n=i-pad+1, cell=document.createElement('td');
      if(n>=1&&n<=count){
        const date=new Date(Date.UTC(m.getUTCFullYear(),m.getUTCMonth(),n));
        const key=date.toISOString().slice(0,10);
        const invalid=key<today||key>=through;
        const hit=!invalid&&blocked.some(([start,end])=>start<=key&&key<end);
        const state=invalid?'Utenfor visningsperioden':hit?'Sperret':'Ikke sperret';
        cell.className=invalid?'hc-inactive':hit?'hc-block':'hc-open';
        cell.textContent=String(n);
        cell.setAttribute('aria-label',dayName.format(date)+': '+state);
        cell.title=state;
      }
      rows.lastChild.appendChild(cell);
    }
    days.replaceChildren(rows);
    document.getElementById('hc-title').textContent=monthName.format(m);
    prev.disabled=offset===0;
    next.disabled=stop.toISOString().slice(0,10)>=through;
  }
  prev.addEventListener('click',()=>{if(offset>0){offset--;render();}});
  next.addEventListener('click',()=>{if(!next.disabled){offset++;render();}});
  render();
  document.getElementById('hc-month').hidden=false;
  note.textContent='Sist hentet fra Airbnb: '+new Intl.DateTimeFormat('nb-NO',{dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Oslo'}).format(stamp);
})();
</script>"""
