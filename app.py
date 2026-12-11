import hashlib, ipaddress, os, secrets, socket, sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
import feedparser, requests
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field, HttpUrl

DB=os.getenv("DATABASE_PATH","./data/intelligence.db")
ADMIN_KEY=os.getenv("ADMIN_API_KEY","development-key-change-me")
TIMEOUT=float(os.getenv("FETCH_TIMEOUT_SECONDS","8"))
app=FastAPI(title="Niche Intelligence Subscriptions",version="1.0.0")

def db():
    Path(DB).parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY,name TEXT,url TEXT UNIQUE,permission_confirmed INTEGER,active INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY,source_id INTEGER,title TEXT,link TEXT UNIQUE,published TEXT,summary TEXT,ingested_at TEXT);
    CREATE TABLE IF NOT EXISTS briefings(id INTEGER PRIMARY KEY,title TEXT, niche TEXT, created_at TEXT, item_ids TEXT);
    CREATE TABLE IF NOT EXISTS subscribers(id INTEGER PRIMARY KEY,email TEXT UNIQUE,niche TEXT,status TEXT DEFAULT 'pending',created_at TEXT);
    """)
    return c

def admin(key):
    if not secrets.compare_digest(key or "",ADMIN_KEY): raise HTTPException(401,"Admin API key required")

def check_feed_url(raw):
    p=urlparse(raw)
    if p.scheme!="https" or not p.hostname or p.username or p.password: raise ValueError("Feed URL must use HTTPS and contain no credentials")
    h=p.hostname.lower()
    if h=="localhost" or h.endswith((".local",".internal")): raise ValueError("Local hosts are not allowed")
    try: ips=[ipaddress.ip_address(h)]
    except ValueError:
        try: ips=[ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(h,443,type=socket.SOCK_STREAM)]
        except socket.gaierror: raise ValueError("Feed host cannot be resolved")
    if not ips or any(not x.is_global for x in ips): raise ValueError("Private or reserved IPs are not allowed")
    return raw

class SourceIn(BaseModel):
    name:str=Field(min_length=2,max_length=120)
    url:HttpUrl
    permission_confirmed:bool

class SubscriberIn(BaseModel):
    email:str=Field(min_length=5,max_length=254)
    niche:str=Field(min_length=2,max_length=100)

class BriefingIn(BaseModel):
    title:str=Field(min_length=3,max_length=180)
    niche:str=Field(min_length=2,max_length=100)
    item_ids:list[int]=Field(min_length=1,max_length=50)

@app.get("/")
def home():
    c=db(); stats={t:c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ["sources","items","briefings","subscribers"]}; c.close()
    return {"service":"Niche Intelligence Subscriptions","stats":stats,"docs":"/docs"}

@app.post("/api/admin/sources")
def add_source(s:SourceIn,x_admin_key:str|None=Header(default=None)):
    admin(x_admin_key)
    if not s.permission_confirmed: raise HTTPException(400,"Confirm that feed retrieval and intended use are permitted")
    try: url=check_feed_url(str(s.url))
    except ValueError as e: raise HTTPException(400,str(e))
    c=db()
    try:
        cur=c.execute("INSERT INTO sources(name,url,permission_confirmed) VALUES(?,?,1)",(s.name,url)); c.commit()
        return {"id":cur.lastrowid,"name":s.name,"url":url}
    except sqlite3.IntegrityError: raise HTTPException(409,"Source already registered")
    finally: c.close()

@app.get("/api/sources")
def sources():
    c=db(); rows=c.execute("SELECT id,name,url,active FROM sources ORDER BY name").fetchall(); c.close(); return [dict(x) for x in rows]

@app.post("/api/ingest")
def ingest(x_admin_key:str|None=Header(default=None)):
    admin(x_admin_key)
    c=db(); srcs=c.execute("SELECT * FROM sources WHERE active=1 AND permission_confirmed=1").fetchall(); added=0; errors=[]
    for src in srcs:
        try:
            check_feed_url(src["url"])
            response=requests.get(src["url"],timeout=TIMEOUT,headers={"User-Agent":"NicheIntelligence/1.0"},allow_redirects=False,stream=True)
            if response.is_redirect: raise ValueError("Feed redirects are disabled; register the final HTTPS feed URL")
            response.raise_for_status()
            payload=bytearray()
            for chunk in response.iter_content(32768):
                payload.extend(chunk)
                if len(payload)>1000000: raise ValueError("Feed exceeds 1 MB limit")
            parsed=feedparser.parse(bytes(payload))
            for e in parsed.entries[:100]:
                link=str(e.get("link","")).strip()
                title=str(e.get("title","")).strip()[:500]
                if not link or not title: continue
                published=str(e.get("published","") or e.get("updated",""))[:100]
                summary=str(e.get("summary","") or "")[:1000]
                cur=c.execute("INSERT OR IGNORE INTO items(source_id,title,link,published,summary,ingested_at) VALUES(?,?,?,?,?,?)",(src["id"],title,link,published,summary,datetime.now(timezone.utc).isoformat()))
                added+=cur.rowcount
        except Exception as e: errors.append({"source":src["name"],"error":str(e)[:240]})
    c.commit(); c.close(); return {"sources_checked":len(srcs),"new_items":added,"errors":errors}

@app.get("/api/items")
def items(niche:str|None=None,limit:int=50):
    limit=max(1,min(limit,200)); c=db()
    rows=c.execute("SELECT i.id,s.name AS source,i.title,i.link,i.published,i.summary FROM items i JOIN sources s ON s.id=i.source_id ORDER BY i.id DESC LIMIT ?",(limit,)).fetchall()
    c.close(); return [dict(x) for x in rows]

@app.post("/api/briefings")
def create_briefing(b:BriefingIn,x_admin_key:str|None=Header(default=None)):
    admin(x_admin_key)
    c=db(); ids=sorted(set(b.item_ids))
    placeholders=",".join("?" for _ in ids)
    rows=c.execute(f"SELECT id,title,link,summary FROM items WHERE id IN ({placeholders})",ids).fetchall()
    if len(rows)!=len(ids): c.close(); raise HTTPException(400,"One or more item IDs do not exist")
    cur=c.execute("INSERT INTO briefings(title,niche,created_at,item_ids) VALUES(?,?,?,?)",(b.title,b.niche,datetime.now(timezone.utc).isoformat(),",".join(map(str,ids))))
    bid=cur.lastrowid; c.commit(); c.close()
    return {"id":bid,"title":b.title,"niche":b.niche,"items":[dict(x) for x in rows]}

@app.get("/api/briefings")
def briefings():
    c=db(); rows=c.execute("SELECT id,title,niche,created_at,item_ids FROM briefings ORDER BY id DESC").fetchall(); c.close(); return [dict(x) for x in rows]

@app.post("/api/subscribers")
def subscribe(s:SubscriberIn):
    c=db()
    try:
        cur=c.execute("INSERT INTO subscribers(email,niche,status,created_at) VALUES(?,?,?,?)",(s.email.lower().strip(),s.niche,"pending",datetime.now(timezone.utc).isoformat()))
        c.commit(); return {"id":cur.lastrowid,"status":"pending","message":"Subscription recorded. Payment and email confirmation are not yet connected."}
    except sqlite3.IntegrityError: raise HTTPException(409,"Email already registered")
    finally: c.close()

@app.get("/health")
def health(): return {"status":"ok"}
