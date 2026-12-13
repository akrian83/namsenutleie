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
      <h2 id="hytte-kalender-tittel">Når vil du til Bjørgan?</h2>
      <p>Velg datoer for å se om noen av nettene er sperret. Airbnb bekrefter pris og tilgjengelighet.</p>
      <div class="row" id="hytte-datovalg" style="display:none"><label>Ankomst <input type="date" id="hytte-ankomst"></label>
        <label>Avreise <input type="date" id="hytte-avreise"></label></div>
      <p role="status" id="hytte-datostatus">Sjekk oppdaterte datoer direkte på Airbnb.</p>
      <small id="hytte-sist-oppdatert"></small>
      <div class="row"><a class="btn" id="hytte-kalender-book" href="{url}">Se pris og bestill på Airbnb</a></div>
      </section>''' + SCRIPT


SCRIPT = """<script>
(() => {
  const box = document.getElementById('hytte-kalender');
  const {updated, through, blocked} = JSON.parse(box.dataset.availability);
  const status = document.getElementById('hytte-datostatus');
  const stamp = Date.parse(updated);
  if (!Number.isFinite(stamp) || stamp > Date.now() + 300000 || Date.now() - stamp > 6 * 3600000) {
    status.textContent = 'Kalenderen er ikke nylig oppdatert. Sjekk datoene direkte på Airbnb.';
    return;
  }
  const a = document.getElementById('hytte-ankomst');
  const b = document.getElementById('hytte-avreise');
  const link = document.getElementById('hytte-kalender-book');
  const base = link.href;
  const today = new Intl.DateTimeFormat('sv-SE', {timeZone:'Europe/Oslo', year:'numeric', month:'2-digit', day:'2-digit'}).format(new Date());
  function nextDay(v) { const d=new Date(v+'T00:00:00Z'); d.setUTCDate(d.getUTCDate()+1); return d.toISOString().slice(0,10); }
  const dateText = v => new Intl.DateTimeFormat('nb-NO', {dateStyle:'medium', timeZone:'UTC'}).format(new Date(v+'T00:00:00Z'));
  a.min=today; a.max=through; b.min=nextDay(today); b.max=through;
  document.getElementById('hytte-datovalg').style.removeProperty('display');
  document.getElementById('hytte-sist-oppdatert').textContent='Sist hentet fra Airbnb: '+new Intl.DateTimeFormat('nb-NO',{dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Oslo'}).format(stamp);
  const upcoming=blocked.filter(([,end])=>end>today).slice(0,4);
  const defaultText=upcoming.length ? 'Nærmeste sperringer (ankomst til avreise): '+upcoming.map(([start,end])=>dateText(start<today?today:start)+' til '+dateText(end)).join('; ')+'.' : 'Velg ankomst og avreise for å sjekke nettene.';
  function update() {
    link.href=base;
    b.min=nextDay(a.value && a.value>=today ? a.value : today);
    if (!a.value || !b.value) { status.textContent=defaultText; return; }
    if (!(a.value >= today && a.value < b.value && b.value <= through)) {
      status.textContent='Velg en avreise etter ankomst og innenfor perioden som vises.'; return;
    }
    const hit = blocked.some(([start, end]) => start < b.value && end > a.value);
    if (hit) { status.textContent='Minst én natt i perioden er sperret. Prøv andre datoer.'; return; }
    status.textContent='Ingen sperringer registrert for disse nettene. Bekreft på Airbnb.';
    const url = new URL(base);
    url.searchParams.set('check_in',a.value); url.searchParams.set('check_out',b.value);
    link.href=url.href;
  }
  a.addEventListener('change',update); b.addEventListener('change',update); update();
})();
</script>"""
