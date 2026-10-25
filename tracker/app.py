from __future__ import annotations
import hashlib, json, logging, os, random, sqlite3, sys, time, uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

LOG = logging.getLogger("egyptpost")
TRACK_URL = "https://egyptpost.gov.eg/ar-EG/TrackTrace/GetShipmentDetails"
TRACK_REFERER = "https://egyptpost.gov.eg/ar-eg//Home/EServices/Track-And-Trace"


def now(): return datetime.now(timezone.utc).isoformat()
def first(d, *keys, default=""):
    for k in keys:
        if isinstance(d, dict) and d.get(k) not in (None, ""): return d[k]
    return default

def flatten_events(obj):
    if isinstance(obj, dict):
        # Actual Egypt Post response: {data: {barcode, case, data: [...]}}
        nested = obj.get("data")
        if isinstance(nested, dict) and isinstance(nested.get("data"), list):
            return nested["data"]
        for k in ("Events", "events", "History", "history", "TrackInfo", "trackInfo", "TrackingEvents", "trackingEvents"):
            if isinstance(obj.get(k), list): return obj[k]
        for v in obj.values():
            x = flatten_events(v)
            if x: return x
    return []

@dataclass
class Event:
    event_id: str
    code: str = ""
    description: str = ""
    timestamp: str = ""
    location: str = ""
    raw: dict | None = None

@dataclass
class Shipment:
    tracking_number: str
    current_status: str
    current_status_code: str
    events: list[Event]
    last_checked_at: str
    source_url: str
    retrieval_success: bool = True
    error_message: str = ""


def parse_response(payload, tracking_number, source_url=TRACK_URL):
    if isinstance(payload, str):
        try: payload = json.loads(payload)
        except json.JSONDecodeError as e: raise ValueError(f"response is not JSON: {e}")
    if not isinstance(payload, dict): raise ValueError("response JSON is not an object")
    status = str(first(payload, "Status", "status", "CurrentStatus", "currentStatus", "ShipmentStatus", "shipmentStatus", default="Unknown"))
    status_code = str(first(payload, "StatusCode", "statusCode", "CurrentStatusCode", "currentStatusCode", default=""))
    events=[]
    for i, raw in enumerate(flatten_events(payload)):
        if not isinstance(raw, dict): continue
        code=str(first(raw,"Code","code","EventCode","eventCode",default=""))
        desc=str(first(raw,"Description","description","EventDescription","eventDescription","itemStatus","mainStatus","Status","status",default=""))
        ts=" ".join(str(x) for x in (raw.get("date",""), raw.get("time","")) if x)
        ts=ts or str(first(raw,"EventDate","eventDate","Timestamp","timestamp",default=""))
        loc=str(first(raw,"Location","location","Office","office","city","country",default=""))
        if not any((desc, ts, loc)):
            continue
        if raw.get("isCurrent"):
            status=str(first(raw,"mainStatus","itemStatus",default=status))
            status_code=str(first(raw,"status",default=status_code))
        basis="|".join((code,desc,ts,loc))
        eid=str(first(raw,"Id","ID","id","EventId","eventId",default="")) or hashlib.sha256((tracking_number+"|"+basis).encode()).hexdigest()
        events.append(Event(eid,code,desc,ts,loc,raw))
    return Shipment(tracking_number,status,status_code,events,now(),source_url)

class EgyptPostClient:
    def __init__(self, url=TRACK_URL, timeout=20): self.url, self.timeout = url, timeout
    def fetch(self, tracking_number):
        trace_id=uuid.uuid4().hex
        span_id=uuid.uuid4().hex[:16]
        url=self.url+"?"+urlencode({"barcode":tracking_number})
        headers={
            "Accept":"application/json, text/plain, */*",
            "Accept-Language":os.getenv("EGYPTPOST_ACCEPT_LANGUAGE","en-US,en;q=0.9"),
            "Priority":"u=1, i",
            "request-id":os.getenv("EGYPTPOST_REQUEST_ID",f"|{trace_id}.{span_id}"),
            "traceparent":os.getenv("EGYPTPOST_TRACEPARENT",f"00-{trace_id}-{span_id}-01"),
            "Referer":TRACK_REFERER,
            "User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
            "Sec-Fetch-Site":"same-origin",
            "Sec-Fetch-Mode":"cors",
            "Sec-Fetch-Dest":"empty"
        }
        cookie=os.getenv("EGYPTPOST_COOKIE","")
        if cookie: headers["Cookie"] = cookie
        req=Request(url, headers=headers)
        try:
            with urlopen(req, timeout=self.timeout) as r:
                body=r.read().decode("utf-8", "replace")
                ctype=r.headers.get("content-type","")
                if "json" in ctype or body.lstrip().startswith(("{","[")): return parse_response(body,tracking_number,url)
                raise RuntimeError("official endpoint returned HTML instead of JSON")
        except HTTPError as e:
            if e.code in (403, 429): raise RuntimeError(f"official service blocked request (HTTP {e.code}; likely Cloudflare/CAPTCHA or rate limit)")
            raise RuntimeError(f"official service HTTP {e.code}")
        except (URLError, TimeoutError) as e: raise RuntimeError(f"network error: {e}")

class Store:
    def __init__(self,path):
        Path(path).parent.mkdir(parents=True,exist_ok=True); self.db=sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""CREATE TABLE IF NOT EXISTS shipments(tracking_number TEXT PRIMARY KEY,status TEXT,status_code TEXT,last_success TEXT,last_attempt TEXT,last_error TEXT,enabled INTEGER NOT NULL DEFAULT 1,delivered INTEGER NOT NULL DEFAULT 0,failures INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS events(tracking_number TEXT,event_id TEXT,code TEXT,description TEXT,event_time TEXT,location TEXT,raw TEXT,first_seen TEXT,PRIMARY KEY(tracking_number,event_id));
        CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY AUTOINCREMENT,tracking_number TEXT,payload TEXT,kind TEXT UNIQUE,created_at TEXT,delivered INTEGER DEFAULT 0,attempts INTEGER DEFAULT 0,last_error TEXT);
        """); self.db.commit()
    def state(self,n): return self.db.execute("SELECT * FROM shipments WHERE tracking_number=?",(n,)).fetchone()
    def apply(self,s,initial=False):
        old=self.state(s.tracking_number); old_status=old[1] if old else None
        self.db.execute("INSERT INTO shipments(tracking_number,status,status_code,last_success,last_attempt,last_error,failures) VALUES(?,?,?,?,?,?,0) ON CONFLICT(tracking_number) DO UPDATE SET status=excluded.status,status_code=excluded.status_code,last_success=excluded.last_success,last_attempt=excluded.last_attempt,last_error='',failures=0",(s.tracking_number,s.current_status,s.current_status_code,s.last_checked_at,s.last_checked_at,''))
        changes=[]
        if not initial and old_status is not None and old_status != s.current_status:
            changes.append(("status",old_status,s.current_status))
        for e in s.events:
            previous=self.db.execute("SELECT event_time,location FROM events WHERE tracking_number=? AND code=? AND description=? ORDER BY first_seen DESC LIMIT 1",(s.tracking_number,e.code,e.description)).fetchone()
            cur=self.db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?)",(s.tracking_number,e.event_id,e.code,e.description,e.timestamp,e.location,json.dumps(e.raw or {},ensure_ascii=False),now()))
            if cur.rowcount and not initial:
                changes.append(("event_change" if previous and (previous[0] != e.timestamp or previous[1] != e.location) else "event",e,previous))
        self.db.commit()
        return changes
    def fail(self,n,msg):
        self.db.execute("INSERT INTO shipments(tracking_number,last_attempt,last_error,failures) VALUES(?,?,?,1) ON CONFLICT(tracking_number) DO UPDATE SET last_attempt=excluded.last_attempt,last_error=excluded.last_error,failures=failures+1",(n,now(),msg)); self.db.commit()
    def queue(self,n,kind,payload):
        self.db.execute("INSERT OR IGNORE INTO outbox(tracking_number,payload,kind,created_at) VALUES(?,?,?,?)",(n,json.dumps(payload,ensure_ascii=False),kind,now())); self.db.commit()
    def pending(self): return self.db.execute("SELECT id,tracking_number,payload,attempts FROM outbox WHERE delivered=0 ORDER BY id").fetchall()
    def delivered(self,i): self.db.execute("UPDATE outbox SET delivered=1 WHERE id=?",(i,)); self.db.commit()
    def outbox_fail(self,i,e): self.db.execute("UPDATE outbox SET attempts=attempts+1,last_error=? WHERE id=?",(str(e),i)); self.db.commit()

class Discord:
    def __init__(self,url,timeout=20): self.url,self.timeout=url,timeout
    def send(self,embed):
        if not self.url: return
        data=json.dumps({"embeds":[embed]},ensure_ascii=False).encode()
        req=Request(self.url,data=data,headers={"Content-Type":"application/json","User-Agent":"EgyptPostTracker/1.0"},method="POST")
        with urlopen(req,timeout=self.timeout) as r:
            if r.status not in (200,204): raise RuntimeError(f"Discord HTTP {r.status}")

ICON_BASE="https://cdn.jsdelivr.net/gh/twitter/twemoji@latest/assets/72x72/"
ICONS={"status":"1f4e6.png","event":"1f69a.png","event_change":"1f504.png","customs":"1f6c3.png","delivered":"2705.png","error":"26a0-fe0f.png","waiting":"23f3.png"}
def embed(n, title, desc="", color=3447003, fields=None, kind="event"):
    e={"title":title,"description":desc[:4000],"color":color,"fields":fields or [],"footer":{"text":f"Egypt Post • {n}"},"timestamp":now(),"thumbnail":{"url":ICON_BASE+ICONS.get(kind,ICONS["event"])},"url":f"https://egyptpost.gov.eg/ar-EG/TrackTrace?barcode={n}"}
    return e

def field(name,value,inline=True): return {"name":name,"value":str(value or "—"),"inline":inline}
def raw_field(name,value,inline=True): return {"name":name,"value":str(value),"inline":inline}

def event_kind(status):
    x=(status or "").lower()
    return "customs" if any(k in x for k in ("جمرك","جمارك","custom")) else "event"

def raw_event_fields(e):
    r=e.raw or {}
    # Keep the postal service's original values and wording; do not merge or translate them.
    values=[
        ("Main Status",r.get("mainStatus"),False),
        ("Item Status",r.get("itemStatus"),False),
        ("Date",r.get("date"),True),
        ("Time",r.get("time"),True),
        ("Country",r.get("country"),True),
        ("City",r.get("city"),True),
        ("Location",r.get("location"),False),
    ]
    return [raw_field(label,value,inline) for label,value,inline in values if value not in (None, "")]

def timeline_fields(events):
    fields=[]
    for index,e in enumerate(events,1):
        r=e.raw or {}
        date=str(r.get("date") or "")
        clock=str(r.get("time") or "")
        heading=" • ".join(x for x in (date,clock) if x) or f"Event {index}"
        lines=[]
        for label,key in (("Item Status","itemStatus"),("Main Status","mainStatus"),("Country","country"),("City","city"),("Location","location")):
            value=r.get(key)
            if value not in (None, ""):
                lines.append(f"**{label}:** {value}")
        if lines:
            fields.append(field(f"{index}. {heading}","\n".join(lines),False))
    return fields

def env_bool(k,default=False): return os.getenv(k,str(default)).lower() in ("1","true","yes","on")
def config():
    nums=[x.strip() for x in os.getenv("TRACKING_NUMBERS","LT148565168SG").split(",") if x.strip()]
    return nums,float(os.getenv("POLL_INTERVAL_MINUTES","30")),int(os.getenv("REQUEST_TIMEOUT_SECONDS","20")),os.getenv("DATABASE_PATH","./data/tracker.db"),env_bool("INITIAL_NOTIFICATION",True),env_bool("STOP_ON_DELIVERY",True)

def check_once(client,store,discord,n,initial_notify=True):
    try:
        s=client.fetch(n); old=store.state(n); changes=store.apply(s,old is None)
        latest=next((e for e in reversed(s.events) if e.raw and e.raw.get("isCurrent")), s.events[-1] if s.events else None)
        timeline=timeline_fields(s.events)
        if old is None and initial_notify:
            store.queue(n,"initial",embed(n,"Tracking Started",fields=[field("Current status",s.current_status,False)]+timeline,kind=event_kind(s.current_status)))
        for kind,a,b in changes:
            if kind=="status":
                store.queue(n,f"status:{s.current_status}",embed(n,"Shipment Status Update",color=15844367,fields=[field("Previous status",a),field("Current status",b,False)]+timeline,kind=event_kind(b)))
            else:
                e=a
                title="Tracking Event Updated" if kind=="event_change" else "New Tracking Event"
                color=15105570 if kind=="event_change" else 3066993
                store.queue(n,f"{kind}:{e.event_id}",embed(n,title,color=color,fields=[field("Current status",s.current_status,False)]+timeline+[field("Detected at",now(),False)],kind="event_change" if kind=="event_change" else event_kind(s.current_status)))
        if not changes and old is not None:
            store.queue(n,f"heartbeat:{now()}",embed(n,"No New Update",desc="No change since the previous check.",color=9807270,fields=[field("Current status",s.current_status,False)]+timeline,kind="waiting"))
        for i,tn,payload,attempts in store.pending():
            try: discord.send(json.loads(payload)); store.delivered(i)
            except Exception as e: store.outbox_fail(i,e); LOG.warning("Discord delivery failed for outbox %s: %s",i,e)
        LOG.info("%s: %s; %d event(s)",n,s.current_status,len(s.events))
        return True
    except Exception as e:
        store.fail(n,str(e)); LOG.error("%s check failed: %s",n,e); return False

def load_env(path=".env"):
    p=Path(path)
    if not p.exists(): return
    for line in p.read_text().splitlines():
        line=line.strip()
        if line and not line.startswith("#") and "=" in line:
            k,v=line.split("=",1); os.environ.setdefault(k.strip(),v.strip().strip('"\''))

def main():
    load_env(); logging.basicConfig(level=getattr(logging,os.getenv("LOG_LEVEL","INFO")),format="%(asctime)s %(levelname)s %(message)s")
    nums,minutes,timeout,db,initial,stop=config(); client=EgyptPostClient(os.getenv("EGYPTPOST_TRACK_URL",TRACK_URL),timeout); store=Store(db); discord=Discord(os.getenv("DISCORD_WEBHOOK_URL",""),timeout)
    if not nums: raise SystemExit("TRACKING_NUMBERS is empty")
    LOG.info("monitoring %s every %g minute(s)",", ".join(nums),minutes)
    if "--once" in sys.argv:
        for n in nums: check_once(client,store,discord,n,initial)
        return
    while True:
        for n in nums: check_once(client,store,discord,n,initial)
        time.sleep(max(60,minutes*60 + random.uniform(-5,5)))

if __name__=="__main__": main()
