import hashlib
import hmac
import os
from functools import wraps

import requests
from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.middleware.proxy_fix import ProxyFix

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v27.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"

app = Flask(__name__, static_folder=".", static_url_path="")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
app.secret_key = os.getenv("SECRET_KEY", "development-only-change-this")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "true").lower() == "true",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
)


def json_error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


def require_login(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not os.getenv("DASHBOARD_PASSWORD"):
            return json_error("Chưa cấu hình DASHBOARD_PASSWORD trên máy chủ.", 503)
        if not session.get("dashboard_logged_in"):
            return json_error("Vui lòng đăng nhập dashboard.", 401)
        return fn(*args, **kwargs)
    return wrapped


def meta_get(path, params=None):
    page_token = os.getenv("FB_PAGE_ACCESS_TOKEN")
    if not page_token:
        raise RuntimeError("Chưa cấu hình FB_PAGE_ACCESS_TOKEN.")
    query = dict(params or {})
    query["access_token"] = page_token
    try:
        response = requests.get(f"{GRAPH_BASE}/{path.lstrip('/')}", params=query, timeout=20)
        payload = response.json()
    except requests.RequestException as exc:
        raise RuntimeError(f"Không thể kết nối Meta: {exc}") from exc
    except ValueError as exc:
        raise RuntimeError("Meta trả về dữ liệu không hợp lệ.") from exc
    if response.status_code >= 400 or "error" in payload:
        error = payload.get("error", {})
        detail = error.get("message", "Meta Graph API từ chối yêu cầu.")
        raise RuntimeError(detail)
    return payload


@app.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/api/auth/status")
def auth_status():
    return jsonify({
        "password_configured": bool(os.getenv("DASHBOARD_PASSWORD")),
        "authenticated": bool(session.get("dashboard_logged_in")),
    })


@app.post("/api/auth/login")
def auth_login():
    password = os.getenv("DASHBOARD_PASSWORD")
    if not password:
        return json_error("Chủ website cần đặt DASHBOARD_PASSWORD trong Environment.", 503)
    supplied = str((request.get_json(silent=True) or {}).get("password", ""))
    if not hmac.compare_digest(supplied, password):
        return json_error("Mật khẩu không chính xác.", 401)
    session.clear()
    session.permanent = True
    session["dashboard_logged_in"] = True
    return jsonify({"ok": True})


@app.post("/api/auth/logout")
@require_login
def auth_logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/facebook/status")
@require_login
def facebook_status():
    configured = bool(os.getenv("FB_PAGE_ID") and os.getenv("FB_PAGE_ACCESS_TOKEN"))
    return jsonify({
        "configured": configured,
        "page_id": os.getenv("FB_PAGE_ID", ""),
        "graph_version": GRAPH_VERSION,
    })


@app.get("/api/facebook/overview")
@require_login
def facebook_overview():
    page_id = os.getenv("FB_PAGE_ID")
    if not page_id:
        return json_error("Chưa cấu hình FB_PAGE_ID.", 503)
    try:
        page = meta_get(page_id, {"fields": "id,name,fan_count,followers_count,link"})
        posts = meta_get(f"{page_id}/posts", {
            "fields": "id,message,created_time,permalink_url,full_picture,shares,comments.limit(0).summary(true),reactions.limit(0).summary(true)",
            "limit": 10,
        }).get("data", [])
        return jsonify({"ok": True, "page": page, "posts": posts})
    except RuntimeError as exc:
        return json_error(str(exc), 502)


@app.get("/api/facebook/posts")
@require_login
def facebook_posts():
    page_id = os.getenv("FB_PAGE_ID")
    if not page_id:
        return json_error("Chưa cấu hình FB_PAGE_ID.", 503)
    try:
        result = meta_get(f"{page_id}/posts", {
            "fields": "id,message,created_time,permalink_url,full_picture,shares,comments.limit(0).summary(true),reactions.limit(0).summary(true)",
            "limit": min(max(request.args.get("limit", 10, type=int), 1), 25),
        })
        return jsonify({"ok": True, **result})
    except RuntimeError as exc:
        return json_error(str(exc), 502)


@app.get("/api/facebook/posts/<path:post_id>/comments")
@require_login
def facebook_comments(post_id):
    try:
        result = meta_get(f"{post_id}/comments", {
            "fields": "id,message,created_time,from,like_count",
            "limit": 25,
        })
        return jsonify({"ok": True, **result})
    except RuntimeError as exc:
        return json_error(str(exc), 502)


@app.get("/api/facebook/insights")
@require_login
def facebook_insights():
    page_id = os.getenv("FB_PAGE_ID")
    if not page_id:
        return json_error("Chưa cấu hình FB_PAGE_ID.", 503)
    try:
        result = meta_get(f"{page_id}/insights", {
            "metric": "page_post_engagements,page_impressions",
            "period": "day",
        })
        return jsonify({"ok": True, **result})
    except RuntimeError as exc:
        return json_error(
            "Không lấy được Page Insights. Kiểm tra quyền read_insights/pages_read_engagement "
            f"và metric Meta hiện hỗ trợ. Chi tiết: {exc}", 502
        )


@app.get("/api/facebook/conversations")
@require_login
def facebook_conversations():
    page_id = os.getenv("FB_PAGE_ID")
    if not page_id:
        return json_error("Chưa cấu hình FB_PAGE_ID.", 503)
    try:
        result = meta_get(f"{page_id}/conversations", {
            "fields": "id,updated_time,participants,messages.limit(1){id,message,created_time,from}",
            "platform": "messenger",
            "limit": 15,
        })
        return jsonify({"ok": True, **result})
    except RuntimeError as exc:
        return json_error(
            "Không lấy được Messenger. Kiểm tra pages_messaging, pages_manage_metadata "
            f"và quyền MESSAGING trên Fanpage. Chi tiết: {exc}", 502
        )


@app.get("/webhooks/facebook")
def facebook_webhook_verify():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge", "")
    expected = os.getenv("FB_VERIFY_TOKEN", "")
    if mode == "subscribe" and expected and hmac.compare_digest(token or "", expected):
        return challenge, 200
    return "Verification failed", 403


@app.post("/webhooks/facebook")
def facebook_webhook_receive():
    # Meta sends change notifications here. The dashboard currently reads
    # current data from Graph API when a user opens the Facebook section.
    secret = os.getenv("FB_APP_SECRET", "")
    if not secret:
        return "Webhook app secret is not configured", 503
    signature = request.headers.get("X-Hub-Signature-256", "")
    expected = "sha256=" + hmac.new(secret.encode(), request.get_data(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return "Invalid signature", 403
    payload = request.get_json(silent=True) or {}
    if payload.get("object") != "page":
        return "Ignored", 404
    return "EVENT_RECEIVED", 200


@app.get("/health")
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
