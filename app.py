import os, json, uuid, asyncio
from pathlib import Path
from typing import Dict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import firebase_admin
from firebase_admin import auth, credentials
from ptyprocess import PtyProcess

ROOT = Path(os.getenv("WORKSPACE_ROOT", "/workspace")).resolve()
SESSIONS = ROOT / "sessions"
SESSIONS.mkdir(parents=True, exist_ok=True)
ALLOWED = {x.strip() for x in os.getenv("ALLOWED_UIDS", "").split(",") if x.strip()}
procs: Dict[str, PtyProcess] = {}
owners: Dict[str, str] = {}

def init_firebase():
    if firebase_admin._apps:
        return
    raw = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    if raw:
        firebase_admin.initialize_app(credentials.Certificate(json.loads(raw)), {
            "databaseURL": os.getenv("FIREBASE_DATABASE_URL", "https://tempmail-57378-default-rtdb.firebaseio.com")
        })
init_firebase()

app = FastAPI(title="REX Cloud Termux")

def uid_from_token(token):
    if not firebase_admin._apps:
        raise HTTPException(503, "Server Firebase Admin credentials are missing.")
    try:
        uid = auth.verify_id_token(token)["uid"]
    except Exception:
        raise HTTPException(401, "Please sign in again.")
    if ALLOWED and uid not in ALLOWED:
        raise HTTPException(403, "This account is not authorized.")
    return uid

def bearer_uid(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign-in required.")
    return uid_from_token(authorization[7:])

def workdir(uid, sid):
    if not sid.isalnum() or len(sid) > 64:
        raise HTTPException(400, "Invalid session ID.")
    p = (SESSIONS / uid / sid).resolve()
    if not str(p).startswith(str((SESSIONS / uid).resolve())):
        raise HTTPException(400, "Invalid path.")
    p.mkdir(parents=True, exist_ok=True)
    return p

@app.get("/api/health")
def health():
    return {"ok": True, "service": "REX Cloud Termux"}

@app.post("/api/sessions")
def create_session(uid: str = Header(default="", alias="X-User-Id"), authorization: str = Header(default="")):
    actual = bearer_uid(authorization)
    if uid and uid != actual:
        raise HTTPException(403, "Account mismatch.")
    sid = uuid.uuid4().hex
    owners[sid] = actual
    workdir(actual, sid)
    return {"id": sid}

@app.delete("/api/sessions/{sid}")
def delete_session(sid: str, authorization: str = Header(default="")):
    uid = bearer_uid(authorization)
    if owners.get(sid) != uid:
        raise HTTPException(404, "Session not found in this running instance.")
    p = procs.pop(sid, None)
    if p and p.isalive():
        p.terminate(force=True)
    owners.pop(sid, None)
    return {"ok": True}

@app.websocket("/api/terminal/{sid}")
async def terminal(ws: WebSocket, sid: str):
    await ws.accept()
    try:
        uid = uid_from_token(ws.query_params.get("token", ""))
        if sid in owners and owners[sid] != uid:
            await ws.close(code=4403); return
        owners[sid] = uid
        cwd = workdir(uid, sid)
        proc = procs.get(sid)
        if proc is None or not proc.isalive():
            env = os.environ.copy()
            env.update({"HOME": str(cwd), "TERM": "xterm-256color"})
            proc = PtyProcess.spawn(["/bin/bash", "--noprofile", "--norc", "-i"],
                                    cwd=str(cwd), env=env, dimensions=(24, 100))
            procs[sid] = proc
            await ws.send_json({"type":"notice","text":"Linux shell connected. Live output is not saved as logs."})
        else:
            await ws.send_json({"type":"notice","text":"Reconnected to this running shell."})

        async def pump():
            while proc.isalive():
                try:
                    chunk = await asyncio.to_thread(proc.read, 4096)
                    if chunk:
                        await ws.send_json({"type":"output","text":chunk})
                    else:
                        await asyncio.sleep(.05)
                except Exception:
                    break
        reader = asyncio.create_task(pump())
        try:
            while True:
                msg = await ws.receive_json()
                if msg.get("type") == "input":
                    value = str(msg.get("text",""))[:12000]
                    if proc.isalive(): proc.write(value)
                elif msg.get("type") == "resize" and proc.isalive():
                    proc.setwinsize(max(10,min(80,int(msg.get("rows",24)))),
                                    max(40,min(240,int(msg.get("cols",100)))))
        finally:
            reader.cancel()
    except WebSocketDisconnect:
        pass
    except HTTPException as e:
        try:
            await ws.send_json({"type":"error","text":e.detail}); await ws.close(code=4401)
        except Exception: pass
    except Exception:
        try:
            await ws.send_json({"type":"error","text":"Terminal connection failed."}); await ws.close()
        except Exception: pass

@app.get("/")
def index():
    return FileResponse("/app/template/index.html")

@app.get("/{path:path}")
def static_files(path: str):
    candidate = (Path("/app/template") / path).resolve()
    if str(candidate).startswith("/app/template/") and candidate.is_file():
        return FileResponse(candidate)
    return FileResponse("/app/template/index.html")
