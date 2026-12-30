#!/usr/local/CyberCP/bin/python3
"""THIETKEVIP Signed HTTPS VPS Agent (Python 3.6+ compatible, localhost-only daemon).

Listens ONLY on 127.0.0.1:9443 behind OpenLiteSpeed HTTPS (https://vps-agent.thietkevip.com).
Security guarantees:
- Ed25519 asymmetric request signature verification using the CRM public key.
- 60-second timestamp skew check + 120-second anti-replay nonce cache.
- NO arbitrary shell execution endpoint — only 4 fixed, allowlisted actions:
  1. GET  /v1/health     (read-only disk/inodes/RAM/PHP/DB/WP-CLI/stg-* list)
  2. POST /v1/provision  (strictly stg-*.thietkevip.com + stg_* DB + resource guard)
  3. POST /v1/export-db  (strictly stg-*.thietkevip.com, streaming wp db export -)
  4. POST /v1/cleanup    (strictly stg-*.thietkevip.com + stg_* DB)
"""
import base64
import hashlib
import io
import json
import os
import posixpath
import re
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

BIND_HOST = os.environ.get("TKV_AGENT_BIND", "127.0.0.1")
BIND_PORT = int(os.environ.get("TKV_AGENT_PORT", "9443"))
PUBKEY_PATH = os.environ.get("TKV_AGENT_PUBKEY_PATH", "/etc/tkv-vps-agent/authorized_pubkey.pub")
STAGING_PREFIX = os.environ.get("TKV_VPS_STAGING_PREFIX", "stg-").strip().lower()
STAGING_SUFFIX = os.environ.get("TKV_VPS_STAGING_DOMAIN_SUFFIX", "thietkevip.com").strip().lower().lstrip(".")
PHP_BIN = os.environ.get("TKV_VPS_PHP_BIN", "/usr/local/lsws/lsphp83/bin/php")
CYBERPANEL_PHP = os.environ.get("TKV_VPS_CYBERPANEL_PHP", "8.3")
WP_BIN = os.environ.get("TKV_VPS_WP_BIN", "/usr/bin/wp")
MIN_FREE_DISK_MB = int(os.environ.get("TKV_VPS_MIN_FREE_DISK_MB", "1024"))
MIN_FREE_INODES = int(os.environ.get("TKV_VPS_MIN_FREE_INODES", "15000"))
MIN_AVAIL_RAM_MB = int(os.environ.get("TKV_VPS_MIN_AVAIL_RAM_MB", "250"))
MAX_SKEW_SECONDS = 60
MAX_BODY_BYTES = 2 * 1024 * 1024

APPROVED_WP_PLUGINS = frozenset([
    "litespeed-cache",
    "wpforms-lite",
    "seo-schema-lite",
    "wordpress-seo",
    "rank-math",
    "contact-form-7",
    "wordfence",
    "updraftplus",
    "polylang",
    "wp-mail-smtp",
])

_NONCE_LOCK = threading.Lock()
_SEEN_NONCES = {}
_PUBKEY = None


def load_public_key():
    global _PUBKEY
    with open(PUBKEY_PATH, "rb") as fh:
        raw = fh.read().strip()
    key = serialization.load_ssh_public_key(raw)
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("Authorized key must be Ed25519")
    _PUBKEY = key
    return key


def _b64u_decode(val):
    pad = "=" * ((4 - len(val) % 4) % 4)
    return base64.urlsafe_b64decode((val + pad).encode("ascii"))


def verify_signed_request(method, path, headers, body_bytes):
    if _PUBKEY is None:
        return False, "Agent public key not loaded"
    ts_raw = (headers.get("X-TKV-Timestamp") or "").strip()
    nonce = (headers.get("X-TKV-Nonce") or "").strip()
    sig_b64 = (headers.get("X-TKV-Signature") or "").strip()
    if not ts_raw or not nonce or not sig_b64:
        return False, "Missing authentication headers"
    if not re.match(r"^[A-Za-z0-9_-]{12,80}$", nonce):
        return False, "Invalid nonce"
    try:
        ts = int(ts_raw)
    except ValueError:
        return False, "Invalid timestamp"
    now = int(time.time())
    if abs(now - ts) > MAX_SKEW_SECONDS:
        return False, "Request timestamp expired"

    with _NONCE_LOCK:
        expired = [k for k, v in _SEEN_NONCES.items() if (now - v) > (MAX_SKEW_SECONDS * 2)]
        for k in expired:
            _SEEN_NONCES.pop(k, None)
        if nonce in _SEEN_NONCES:
            return False, "Replay nonce rejected"
        _SEEN_NONCES[nonce] = now

    body_sha = hashlib.sha256(body_bytes or b"").hexdigest()
    canonical = "{0}\n{1}\n{2}\n{3}\n{4}".format(method.upper(), path, ts_raw, nonce, body_sha).encode("utf-8")
    try:
        sig = _b64u_decode(sig_b64)
        _PUBKEY.verify(sig, canonical)
    except Exception:
        return False, "Invalid Ed25519 signature"
    return True, "ok"


def validate_staging_domain(domain):
    dom = (domain or "").strip().lower().rstrip(".")
    tail = "." + STAGING_SUFFIX
    if not dom or ".." in dom or "/" in dom or dom == STAGING_SUFFIX or not dom.endswith(tail):
        raise ValueError("Forbidden domain outside staging zone: " + dom)
    label = dom[:-len(tail)]
    if "." in label or not label.startswith(STAGING_PREFIX):
        raise ValueError("Forbidden domain missing staging prefix: " + dom)
    slug = label[len(STAGING_PREFIX):]
    if not re.match(r"^[a-z0-9](?:[a-z0-9-]{0,26}[a-z0-9])?$", slug):
        raise ValueError("Invalid staging slug: " + slug)
    return dom


def validate_db_name(db_name):
    dbn = (db_name or "").strip()
    if not re.match(r"^stg_[a-z0-9_]{4,20}$", dbn):
        raise ValueError("Forbidden database identifier outside stg_ scope: " + dbn)
    return dbn


MYSQL_PASS_FILE = os.environ.get("TKV_MYSQL_PASS_FILE", "/etc/cyberpanel/mysqlPassword")


def mysql_env():
    env = dict(os.environ)
    if os.path.isfile(MYSQL_PASS_FILE):
        try:
            with open(MYSQL_PASS_FILE, "r") as fh:
                pw = fh.read().strip()
            if pw:
                env["MYSQL_PWD"] = pw
        except OSError:
            pass
    return env


def run_cmd(args, timeout=90, input_text=None, check=True, env=None):
    r = subprocess.run(
        args,
        input=input_text,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        timeout=timeout,
        env=env,
    )
    if check and r.returncode != 0:
        msg = (r.stderr or r.stdout or "").strip()[:400]
        raise RuntimeError("Command failed ({0}): {1}".format(" ".join(args[:4]), msg))
    return r


def _download_and_extract_zip(url, dest_dir, strip_prefix="", skip_prefixes=()):
    """Download an official WordPress.org ZIP in memory and extract with ZipSlip protection (no PHP ZipArchive needed)."""
    req = urllib.request.Request(url, headers={"User-Agent": "THIETKEVIP-VPS-Agent/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    os.makedirs(dest_dir, exist_ok=True)
    dest_real = os.path.realpath(dest_dir)
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if strip_prefix:
                if not name.startswith(strip_prefix):
                    continue
                name = name[len(strip_prefix):]
            if not name or name.endswith("/"):
                continue
            if any(name.startswith(sp) for sp in skip_prefixes):
                continue
            target = os.path.realpath(os.path.join(dest_dir, name))
            if not (target == dest_real or target.startswith(dest_real + os.sep)):
                raise ValueError("ZipSlip path blocked: " + info.filename)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(info, "r") as src, open(target, "wb") as dst:
                dst.write(src.read())


def collect_health():
    disk_out = run_cmd(["df", "-Pm", "/"], timeout=10, check=False).stdout.strip().splitlines()
    disk_total = disk_used = disk_avail = disk_pct = 0
    if len(disk_out) >= 2:
        parts = disk_out[-1].split()
        if len(parts) >= 5 and parts[1].isdigit():
            disk_total, disk_used, disk_avail = int(parts[1]), int(parts[2]), int(parts[3])
            disk_pct = int(parts[4].rstrip("%")) if parts[4].rstrip("%").isdigit() else 0

    in_out = run_cmd(["df", "-Pi", "/"], timeout=10, check=False).stdout.strip().splitlines()
    in_total = in_used = in_free = in_pct = 0
    if len(in_out) >= 2:
        parts = in_out[-1].split()
        if len(parts) >= 5 and parts[1].isdigit():
            in_total, in_used, in_free = int(parts[1]), int(parts[2]), int(parts[3])
            in_pct = int(parts[4].rstrip("%")) if parts[4].rstrip("%").isdigit() else 0

    ram_out = run_cmd(["free", "-m"], timeout=10, check=False).stdout.splitlines()
    ram_total = ram_avail = 0
    for ln in ram_out:
        if ln.startswith("Mem:"):
            parts = ln.split()
            if len(parts) >= 7 and parts[1].isdigit() and parts[6].isdigit():
                ram_total, ram_avail = int(parts[1]), int(parts[6])
            break

    php_line = run_cmd([PHP_BIN, "-v"], timeout=10, check=False).stdout.splitlines()
    php_m = re.search(r"PHP\s+(\d+\.\d+\.\d+)", php_line[0] if php_line else "")
    php_ver = php_m.group(1) if php_m else "unknown"

    db_line = run_cmd(["mysql", "--version"], timeout=10, check=False).stdout.strip()
    db_m = re.search(r"(\d+\.\d+\.\d+)-?MariaDB|Ver\s+(\d+\.\d+\.\d+)", db_line, re.I)
    db_ver = (db_m.group(1) or db_m.group(2)) if db_m else "unknown"
    db_engine = "mariadb" if "mariadb" in db_line.lower() else "mysql"
    db_ping = run_cmd(["mysql", "-u", "root", "-e", "SELECT 1;"], timeout=10, check=False, env=mysql_env())
    db_root_ok = (db_ping.returncode == 0)

    wp_line = run_cmd([PHP_BIN, WP_BIN, "--version", "--allow-root"], timeout=10, check=False).stdout.strip()
    wp_m = re.search(r"WP-CLI\s+(\d+\.\d+\.\d+)", wp_line)
    wp_ver = wp_m.group(1) if wp_m else "not_found"

    cp_ver = "unknown"
    if os.path.isfile("/usr/local/CyberCP/version.txt"):
        try:
            with open("/usr/local/CyberCP/version.txt", "r") as fh:
                cp_obj = json.loads(fh.read().strip())
                cp_ver = "{0} (build {1})".format(cp_obj.get("version", ""), cp_obj.get("build", "")).strip()
        except Exception:
            pass

    total_sites = 0
    managed_stg = []
    # Query CyberPanel's MariaDB website table directly (~20ms vs 5-18s Django CLI cold start!)
    db_sites = run_cmd(
        ["mysql", "-u", "root", "-N", "-e", "SELECT domain FROM cyberpanel.websiteFunctions_websites ORDER BY domain;"],
        timeout=10,
        check=False,
        env=mysql_env(),
    )
    if db_sites.returncode == 0 and db_sites.stdout.strip():
        doms = [ln.strip().lower() for ln in db_sites.stdout.splitlines() if ln.strip()]
        total_sites = len(doms)
        for d in doms:
            try:
                managed_stg.append(validate_staging_domain(d))
            except ValueError:
                pass
    else:
        sites_raw = run_cmd(["cyberpanel", "listWebsitesJson"], timeout=25, check=False).stdout.strip()
        if sites_raw:
            try:
                parsed = json.loads(sites_raw)
                if isinstance(parsed, str):
                    parsed = json.loads(parsed)
                if isinstance(parsed, list):
                    total_sites = len(parsed)
                    for item in parsed:
                        d = str((item or {}).get("domain") or "").strip().lower()
                        try:
                            managed_stg.append(validate_staging_domain(d))
                        except ValueError:
                            pass
            except Exception:
                pass

    blockers = []
    warnings = []
    if disk_avail < MIN_FREE_DISK_MB:
        blockers.append(
            "Ổ cứng VPS còn quá ít ({0} MB trống / {1}% đã dùng — cần tối thiểu {2} MB để dựng WordPress an toàn).".format(
                disk_avail, disk_pct, MIN_FREE_DISK_MB
            )
        )
    elif disk_pct >= 85:
        warnings.append("Ổ cứng VPS đang ở mức cao ({0}% đã dùng, còn {1} MB trống).".format(disk_pct, disk_avail))
    if in_free < MIN_FREE_INODES:
        blockers.append(
            "Số lượng tệp tin hệ thống (Inodes) gần chạm trần (chỉ còn {0:,} inodes / {1}% — cần tối thiểu {2:,} inodes).".format(
                in_free, in_pct, MIN_FREE_INODES
            )
        )
    elif in_pct >= 85:
        warnings.append("Inodes đang ở mức cao ({0}%, còn {1:,} inodes).".format(in_pct, in_free))
    if ram_avail < MIN_AVAIL_RAM_MB:
        blockers.append("RAM khả dụng trên VPS thấp ({0} MB — cần tối thiểu {1} MB).".format(ram_avail, MIN_AVAIL_RAM_MB))
    if wp_ver in ("not_found", ""):
        blockers.append("Chưa tìm thấy WP-CLI (/usr/bin/wp) trên VPS.")
    if not db_root_ok:
        blockers.append("Chưa xác thực được MariaDB root trên VPS (kiểm tra /etc/cyberpanel/mysqlPassword).")

    return {
        "configured": True,
        "reachable": True,
        "transport": "signed_https_agent",
        "disk_total_mb": disk_total,
        "disk_used_mb": disk_used,
        "disk_avail_mb": disk_avail,
        "disk_use_pct": disk_pct,
        "inodes_total": in_total,
        "inodes_used": in_used,
        "inodes_free": in_free,
        "inodes_use_pct": in_pct,
        "ram_total_mb": ram_total,
        "ram_avail_mb": ram_avail,
        "php_version": php_ver,
        "db_engine": db_engine,
        "db_version": db_ver,
        "db_root_ok": db_root_ok,
        "wp_cli_version": wp_ver,
        "cyberpanel_version": cp_ver,
        "total_websites_count": total_sites,
        "managed_staging_sites": sorted(managed_stg),
        "safe_to_provision": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
    }


def handle_provision(payload):
    dom = validate_staging_domain(payload.get("staging_domain"))
    dbn = validate_db_name(payload.get("db_name"))
    dbu = validate_db_name(payload.get("db_user") or dbn)
    dbp = str(payload.get("db_pass") or "").strip()
    wp_user = str(payload.get("wp_admin_user") or "quantri_tkv").strip()
    wp_pass = str(payload.get("wp_admin_pass") or "").strip()
    wp_email = str(payload.get("wp_admin_email") or "vanhoai@gmail.com").strip()
    site_title = str(payload.get("site_title") or dom).strip()[:120]
    staging_url = "https://" + dom
    theme_slug = str(payload.get("theme_slug") or "").strip().lower()
    if not re.match(r"^tkv-[a-z0-9-]{2,40}-child$", theme_slug):
        raise ValueError("Invalid theme_slug: " + theme_slug)
    if len(dbp) < 16 or len(wp_pass) < 12 or "'" in dbp or "\\" in dbp:
        raise ValueError("Invalid generated credential parameters")

    plugins = [str(p).strip().lower() for p in (payload.get("plugins") or []) if str(p).strip()]
    disallowed = [p for p in plugins if p not in APPROVED_WP_PLUGINS]
    if disallowed:
        raise ValueError("Disallowed plugins: " + ", ".join(disallowed))
    if not plugins:
        plugins = ["litespeed-cache", "wpforms-lite"]

    health = collect_health()
    if not health.get("safe_to_provision"):
        raise RuntimeError("RESOURCE_GUARD: " + " | ".join(health.get("blockers") or ["VPS resources too low"]))

    pub = "/home/{0}/public_html".format(dom)
    created_new_site = False
    if not os.path.isdir(pub):
        run_cmd([
            "cyberpanel", "createWebsite",
            "--package", "Default",
            "--owner", "admin",
            "--domainName", dom,
            "--email", wp_email,
            "--php", CYBERPANEL_PHP,
            "--ssl", "1",
            "--dkim", "0",
            "--openBasedir", "1",
        ], timeout=120)
        created_new_site = True
        idx_html = os.path.join(pub, "index.html")
        if os.path.exists(idx_html):
            os.remove(idx_html)

    try:
        sql_init = (
            "CREATE DATABASE IF NOT EXISTS `{0}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\n"
            "CREATE USER IF NOT EXISTS '{1}'@'localhost' IDENTIFIED BY '{2}';\n"
            "ALTER USER '{1}'@'localhost' IDENTIFIED BY '{2}';\n"
            "GRANT ALL PRIVILEGES ON `{0}`.* TO '{1}'@'localhost';\n"
            "FLUSH PRIVILEGES;\n"
        ).format(dbn, dbu, dbp)
        run_cmd(["mysql", "-u", "root"], timeout=30, input_text=sql_init, env=mysql_env())

        def wp_cmd(*extra, check=True):
            return run_cmd([PHP_BIN, WP_BIN, "--allow-root", "--path=" + pub] + list(extra), timeout=120, check=check)

        if not os.path.isfile(os.path.join(pub, "wp-includes", "version.php")):
            _download_and_extract_zip(
                "https://wordpress.org/latest.zip",
                pub,
                strip_prefix="wordpress/",
                skip_prefixes=("wp-content/themes/", "wp-content/plugins/akismet/", "wp-content/plugins/hello.php"),
            )

        wp_cmd("config", "create", "--dbname=" + dbn, "--dbuser=" + dbu, "--dbpass=" + dbp, "--dbhost=localhost", "--force")
        os.chmod(os.path.join(pub, "wp-config.php"), 0o640)
        wp_cmd("config", "set", "DISALLOW_FILE_EDIT", "true", "--raw")

        installed = wp_cmd("core", "is-installed", check=False).returncode == 0
        if not installed:
            wp_cmd(
                "core", "install",
                "--url=" + staging_url,
                "--title=" + site_title,
                "--admin_user=" + wp_user,
                "--admin_password=" + wp_pass,
                "--admin_email=" + wp_email,
                "--skip-email",
            )
        else:
            wp_cmd("option", "update", "blogname", site_title)
            wp_cmd("user", "update", wp_user, "--user_pass=" + wp_pass, check=False)

        themes_root = os.path.join(pub, "wp-content", "themes")
        if not os.path.isdir(os.path.join(themes_root, "astra")):
            _download_and_extract_zip(
                "https://downloads.wordpress.org/theme/astra.latest-stable.zip",
                themes_root,
            )

        plugins_root = os.path.join(pub, "wp-content", "plugins")
        for pl in plugins:
            if not os.path.isdir(os.path.join(plugins_root, pl)):
                try:
                    _download_and_extract_zip(
                        "https://downloads.wordpress.org/plugin/{0}.latest-stable.zip".format(pl),
                        plugins_root,
                    )
                except Exception:
                    continue
            wp_cmd("plugin", "activate", pl, check=False)

        pages = payload.get("pages") or []
        home_id = ""
        for p in pages[:8]:
            title = str((p or {}).get("title") or "Trang")[:80]
            slug = re.sub(r"[^a-z0-9-]+", "-", str((p or {}).get("slug") or "").strip("/").lower()).strip("-") or "trang-chu"
            existing = wp_cmd("post", "list", "--post_type=page", "--name=" + slug, "--field=ID", check=False).stdout.strip()
            if existing:
                pid = existing.splitlines()[0].strip()
            else:
                pid = wp_cmd(
                    "post", "create",
                    "--post_type=page",
                    "--post_status=publish",
                    "--post_title=" + title,
                    "--post_name=" + slug,
                    "--porcelain",
                ).stdout.strip()
            if slug in ("trang-chu", "home") and not home_id:
                home_id = pid

        if home_id.isdigit():
            wp_cmd("option", "update", "show_on_front", "page")
            wp_cmd("option", "update", "page_on_front", home_id)

        wp_cmd("option", "update", "blog_public", "0")
        wp_cmd("rewrite", "structure", "/%postname%/", "--hard")

        # Write Child Theme files strictly inside theme directory
        theme_dir = os.path.join(pub, "wp-content", "themes", theme_slug)
        os.makedirs(theme_dir, exist_ok=True)
        theme_files = payload.get("theme_files") or {}
        for fname, content_b64 in theme_files.items():
            clean_name = posixpath.basename(str(fname))
            if not re.match(r"^[A-Za-z0-9._-]{1,64}$", clean_name):
                raise ValueError("Invalid theme file name: " + str(fname))
            dest = os.path.join(theme_dir, clean_name)
            raw = base64.b64decode(content_b64.encode("ascii"))
            with open(dest, "wb") as fh:
                fh.write(raw)
            os.chmod(dest, 0o644)

        st = os.stat(pub)
        for root_d, dirs, files in os.walk(pub):
            os.chown(root_d, st.st_uid, st.st_gid)
            for fn in files:
                fp = os.path.join(root_d, fn)
                try:
                    os.chown(fp, st.st_uid, st.st_gid)
                except OSError:
                    pass
        os.chmod(os.path.join(pub, "wp-config.php"), 0o640)

        wp_cmd("theme", "activate", theme_slug)
        wp_cmd("cache", "flush", check=False)
    except Exception:
        if created_new_site:
            # Roll back empty vhost & isolated stg_* DB so failed provision never leaves a 404 orphan!
            run_cmd(["cyberpanel", "deleteWebsite", "--domainName", dom], timeout=90, check=False)
            sql_rb = (
                "DROP DATABASE IF EXISTS `{0}`;\n"
                "DROP USER IF EXISTS '{1}'@'localhost';\n"
                "FLUSH PRIVILEGES;\n"
            ).format(dbn, dbu)
            run_cmd(["mysql", "-u", "root"], timeout=30, input_text=sql_rb, check=False, env=mysql_env())
        raise

    return {
        "ok": True,
        "staging_domain": dom,
        "staging_url": staging_url,
        "theme_slug": theme_slug,
        "db_name": dbn,
    }


def handle_export_db(payload):
    dom = validate_staging_domain(payload.get("staging_domain"))
    pub = "/home/{0}/public_html".format(dom)
    if not os.path.isdir(pub):
        raise RuntimeError("Staging directory not found on VPS: " + dom)
    r = run_cmd([PHP_BIN, WP_BIN, "--allow-root", "--path=" + pub, "db", "export", "-", "--add-drop-table", "--single-transaction"], timeout=90)
    sql_text = r.stdout
    if len(sql_text.encode("utf-8")) > 2 * 1024 * 1024:
        raise RuntimeError("SQL dump exceeds 2 MB limit")
    return {"ok": True, "staging_domain": dom, "sql_content": sql_text}


def handle_cleanup(payload):
    dom = validate_staging_domain(payload.get("staging_domain"))
    dbn = validate_db_name(payload.get("db_name"))
    run_cmd(["cyberpanel", "deleteWebsite", "--domainName", dom], timeout=90, check=False)
    sql_drop = (
        "DROP DATABASE IF EXISTS `{0}`;\n"
        "DROP USER IF EXISTS '{0}'@'localhost';\n"
        "FLUSH PRIVILEGES;\n"
    ).format(dbn)
    run_cmd(["mysql", "-u", "root"], timeout=30, input_text=sql_drop, env=mysql_env())
    return {"ok": True, "deleted_domain": dom, "dropped_db": dbn}


class AgentHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stdout.write("[tkv-vps-agent] {0} {1}\n".format(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), fmt % args))
        sys.stdout.flush()

    def _send_json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Robots-Tag", "noindex, nofollow, noarchive")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-TKV-Server-Time", str(int(time.time())))
        self.end_headers()
        self.wfile.write(body)

    def _dispatch(self, method):
        clen = int(self.headers.get("Content-Length") or "0")
        if clen > MAX_BODY_BYTES:
            return self._send_json(413, {"error": "Payload too large"})
        raw_body = self.rfile.read(clen) if clen > 0 else b""
        path = self.path.split("?", 1)[0]

        ok, reason = verify_signed_request(method, path, self.headers, raw_body)
        if not ok:
            return self._send_json(403, {"error": reason})

        try:
            payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except Exception:
            return self._send_json(400, {"error": "Invalid JSON body"})

        try:
            if method == "GET" and path == "/v1/health":
                return self._send_json(200, collect_health())
            if method == "POST" and path == "/v1/provision":
                return self._send_json(200, handle_provision(payload))
            if method == "POST" and path == "/v1/export-db":
                return self._send_json(200, handle_export_db(payload))
            if method == "POST" and path == "/v1/cleanup":
                return self._send_json(200, handle_cleanup(payload))
            return self._send_json(404, {"error": "Not found"})
        except ValueError as exc:
            return self._send_json(403, {"error": str(exc)})
        except Exception as exc:
            return self._send_json(500, {"error": str(exc)[:500]})

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


def main():
    load_public_key()
    srv = ThreadedHTTPServer((BIND_HOST, BIND_PORT), AgentHandler)
    sys.stdout.write("[tkv-vps-agent] Listening on {0}:{1} (Ed25519 signed API)\n".format(BIND_HOST, BIND_PORT))
    sys.stdout.flush()
    srv.serve_forever()


if __name__ == "__main__":
    main()
