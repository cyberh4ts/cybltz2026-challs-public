from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import jwt as pyjwt
import base64
import pickle
import pickletools
import re
import secrets
import subprocess
import pymysql

JWT_SECRET = secrets.token_hex(32)
JWT_ALGORITHM = "HS256"

DB_CONFIG = {
    "unix_socket": "/run/mysqld/mysqld.sock",
    "user": "apiapt",
    "password": "c088586b9d7712073bd45964a3bb86418f0d3b95",
    "database": "apiapt",
    "charset": "utf8mb4",
}


def get_db():
    return pymysql.connect(**DB_CONFIG)


def _seed_database():
    global JWT_SECRET
    conn = get_db()
    try:
        cursor = conn.cursor()

        # Keep the signing secret in the same database as the tokens it signs.
        # The process picks a fresh secret at import, but a restart keeps the DB,
        # so without this the stored tokens would no longer verify. Generated once
        # per instance; unreadable until a player already has the foothold.
        cursor.execute("SELECT v FROM config WHERE k = 'jwt_secret'")
        row = cursor.fetchone()
        if row:
            JWT_SECRET = row[0]
        else:
            cursor.execute(
                "INSERT INTO config (k, v) VALUES ('jwt_secret', %s)", (JWT_SECRET,)
            )
            conn.commit()

        cursor.execute("SELECT COUNT(*) FROM JWTs")
        if cursor.fetchone()[0] > 0:
            return

        cursor.execute("INSERT INTO JWTs (role) VALUES ('admin')")
        admin_id = cursor.lastrowid
        admin_token = pyjwt.encode(
            {"id": admin_id, "role": "admin"},
            JWT_SECRET,
            algorithm=JWT_ALGORITHM,
        )
        cursor.execute(
            "UPDATE JWTs SET token = %s WHERE id = %s", (admin_token, admin_id)
        )

        for _ in range(100):
            cursor.execute("INSERT INTO JWTs (role) VALUES ('victim')")
            jwt_id = cursor.lastrowid
            token = pyjwt.encode(
                {"id": jwt_id, "role": "victim"},
                JWT_SECRET,
                algorithm=JWT_ALGORITHM,
            )
            cursor.execute("UPDATE JWTs SET token = %s WHERE id = %s", (token, jwt_id))

        conn.commit()
    finally:
        conn.close()


@asynccontextmanager
async def lifespan(_app):
    _seed_database()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


def decode_jwt(token_str):
    try:
        return pyjwt.decode(token_str, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="token expired")
    except pyjwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail=f"invalid token: {e}")


def require_auth(request: Request):
    auth = request.headers.get("Authorization")
    if not auth:
        raise HTTPException(status_code=401, detail="missing Authorization header")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="malformed Authorization header")
    return decode_jwt(auth[7:])


def require_admin(request: Request):
    payload = require_auth(request)
    if payload.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail=f"insufficient privileges. current role: '{payload.get('role')}'. required role: 'admin'",
        )
    return payload


def check_pickle_safety(raw_bytes):
    try:
        dangerous = {
            "GLOBAL",
            "INST",
            "REDUCE",
            "NEWOBJ",
            "NEWOBJ_EX",
            "STACK_GLOBAL",
            "BUILD",
        }
        for opcode, _arg, _pos in pickletools.genops(raw_bytes):
            if opcode.name in dangerous:
                return False
        return True
    except Exception:
        return False


@app.exception_handler(404)
async def not_found(request: Request, exc):
    return JSONResponse(
        status_code=404,
        content={"error": f"route not found: {request.method} {request.url.path}"},
    )


@app.exception_handler(405)
async def method_not_allowed(request: Request, exc):
    return JSONResponse(
        status_code=405,
        content={
            "error": f"method not allowed: {request.method} {request.url.path}",
        },
    )


# ---- routes ----


@app.get("/api")
async def api_root():
    return {
        "service": "API-APT C2 backend",
    }


@app.get("/api/routes")
async def list_routes():
    return {
        "routes": [
            {"method": "GET", "path": "/api/routes"},
            {"method": "POST", "path": "/api/install_rat"},
            {"method": "POST", "path": "/api/fingerprint"},
            {"method": "POST", "path": "/api/console"},
            {"method": "POST", "path": "/api/encrypt"},
            {"method": "POST", "path": "/api/decrypt"},
        ]
    }


@app.post("/api/install_rat")
async def install_rat(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={
                "error": "invalid JSON body. expected Content-Type: application/json"
            },
        )

    expected_schema = {"ip": "str", "timestamp": "int", "machine_id": "str"}

    for field in ("ip", "timestamp", "machine_id"):
        if field not in body:
            return JSONResponse(
                status_code=400,
                content={
                    "error": f"field missing '{field}', type {expected_schema[field]}",
                },
            )

    ip = str(body["ip"])
    if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", ip):
        return JSONResponse(
            status_code=400,
            content={
                "error": f"validation failed for field 'ip': '{ip}' is not a valid IPv4 address"
            },
        )

    if not isinstance(body["timestamp"], int):
        return JSONResponse(
            status_code=400,
            content={
                "error": f"validation failed for field 'timestamp': expected integer, got {type(body['timestamp']).__name__}"
            },
        )

    mid = str(body["machine_id"])
    if not re.match(r"^[0-9a-fA-F]{32}$", mid):
        return JSONResponse(
            status_code=400,
            content={
                "error": f"validation failed for field 'machine_id': '{mid}' is not a valid 32-character hex string"
            },
        )

    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO JWTs (role) VALUES ('victim')")
        conn.commit()
        jwt_id = cursor.lastrowid

        token = pyjwt.encode(
            {"id": jwt_id, "role": "victim"}, JWT_SECRET, algorithm=JWT_ALGORITHM
        )
        cursor.execute("UPDATE JWTs SET token = %s WHERE id = %s", (token, jwt_id))
        conn.commit()

        return {"id": jwt_id, "token": token}

    except Exception as e:
        return JSONResponse(
            status_code=500, content={"error": "database error", "detail": str(e)}
        )

    finally:
        conn.close()


@app.post("/api/fingerprint")
async def fingerprint_submit(request: Request):
    require_auth(request)

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={
                "error": "invalid JSON body. expected Content-Type: application/json"
            },
        )

    outer_schema = {
        "id": "integer",
        "data": "string",
    }

    for field in ("id", "data"):
        if field not in body:
            return JSONResponse(
                status_code=400,
                content={
                    "error": f"field missing '{field}', type {outer_schema[field]}. full expected object:",
                    "schema": outer_schema,
                },
            )

    try:
        raw = base64.b64decode(body["data"])
    except Exception:
        return JSONResponse(status_code=400, content={"error": "base64 decode failed"})

    try:
        list(pickletools.genops(raw))
    except Exception:
        return JSONResponse(
            status_code=400, content={"error": "not a valid python pickle"}
        )

    if not check_pickle_safety(raw):
        return JSONResponse(
            status_code=400, content={"error": "suspicious pickle flagged"}
        )

    try:
        data = pickle.loads(raw)
    except Exception:
        return JSONResponse(
            status_code=400, content={"error": "not a valid python pickle"}
        )

    if not isinstance(data, dict):
        return JSONResponse(
            status_code=400,
            content={
                "error": f"deserialized object is {type(data).__name__}, expected dict"
            },
        )

    fp_schema = {
        "FINGERPRINT_ID": "string (UUID format)",
        "TIMESTAMP": "integer (unix timestamp)",
        "OS_VERSION": "string (e.g. 'Windows 10 Pro 21H2')",
        "DESKTOP_USERNAME": "string (e.g. 'DESKTOP-ABC\\\\Administrator')",
        "DESKTOP_HASH": "string (system hash identifier)",
    }

    for field in fp_schema:
        if field not in data:
            return JSONResponse(
                status_code=400,
                content={
                    "error": f"field missing '{field}', type {fp_schema[field]}.",
                    "schema": fp_schema,
                },
            )

    conn = get_db()
    try:
        cursor = conn.cursor()
        query = (
            "INSERT INTO fingerprints "
            "(FINGERPRINT_ID, TIMESTAMP, OS_VERSION, DESKTOP_USERNAME, DESKTOP_HASH) "
            "VALUES ("
            f"'{data['FINGERPRINT_ID']}', "
            f"'{data['TIMESTAMP']}', "
            f"'{data['OS_VERSION']}', "
            f"'{data['DESKTOP_USERNAME']}', "
            f"'{data['DESKTOP_HASH']}')"
        )

        print(f"[!] {query=}")
        cursor.execute(query)
        conn.commit()
        return {
            "status": "success",
            "message": f"fingerprint {data['FINGERPRINT_ID']} recorded",
            "rows_affected": cursor.rowcount,
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "error": "database error",
                "detail": str(e),
            },
        )
    finally:
        conn.close()


@app.post("/api/console")
async def console(request: Request):
    require_admin(request)

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={
                "error": "invalid JSON body. expected Content-Type: application/json"
            },
        )

    if "cmd" not in body:
        return JSONResponse(
            status_code=400,
            content={
                "error": "field missing 'cmd', type string",
            },
        )

    try:
        result = subprocess.run(
            body["cmd"],
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return {"status": "ok", "output": result.stdout}
        else:
            return {
                "status": "error",
                "returncode": result.returncode,
                "stderr": result.stderr,
                "stdout": result.stdout,
            }
    except subprocess.TimeoutExpired:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "detail": "command execution timed out (30s limit)",
            },
        )


@app.post("/api/encrypt")
async def encrypt():
    return JSONResponse(status_code=503, content={"status": "TEMPORARILY DOWN"})


@app.post("/api/decrypt")
async def decrypt():
    return JSONResponse(status_code=503, content={"status": "TEMPORARILY DOWN"})
