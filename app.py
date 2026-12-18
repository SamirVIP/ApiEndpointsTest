from flask import Flask, jsonify, request, render_template
import requests
import gzip
import zlib
import binascii
import json
import re
import time
import base64
import os
import threading
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

app = Flask(__name__)

# ============================================================
# CONFIGURATION
# ============================================================

VERSION_API = "https://ff-version.vercel.app/update"
DECODER_API = "https://protobuf-decoder-seven.vercel.app/decode"
JWT_API = os.getenv("JWT_API", "https://toxicff-jwt-ob56.vercel.app/token").strip()

CLIENTS = {
    "client_ind": "https://client.ind.freefiremobile.com",
    "client_bp": "https://loginbp.ppmainecoonghj.com",
    "client_us": "https://client.us.freefiremobile.com"
}

REGIONS = {
    "ind": {"client": CLIENTS["client_ind"], "uid": "4836172902", "password": "RAGHAV_RAGHAV_duQOYin3"},
    "br": {"client": CLIENTS["client_us"], "uid": "4113330289", "password": "FA684A835410A8AFFE785552154AD87A4CB928C03D8870DEE37AB7C019B2D162"},
    "na": {"client": CLIENTS["client_us"], "uid": "4139196327", "password": "FA680B796474B22907BFD3DF2AFA29577FA43C5B2068417AA24453F25212B854"},
    "sac": {"client": CLIENTS["client_us"], "uid": "4113343938", "password": "F7F739FCFB96A09B019D87C6B45174B76FAE406A4CD7A785F187E46C7F7A71FF"},
    "latam": {"client": CLIENTS["client_us"], "uid": "4113343938", "password": "F7F739FCFB96A09B019D87C6B45174B76FAE406A4CD7A785F187E46C7F7A71FF"},
    "mea": {"client": CLIENTS["client_bp"], "uid": "4103849657", "password": "EF315D040E99F9B63D79C7AEE6DC697F297D298EF384BAA4E50E003DB56514C4"},
    "vn": {"client": CLIENTS["client_bp"], "uid": "3688702515", "password": "18E3450FC131F6414A775896EDA8075A37818FEFEE7A795ED4BC7764346A5EEF"},
    "bd": {"client": CLIENTS["client_bp"], "uid": "4139230703", "password": "6C2D5409593C61CFD31CDA18146054D05E72F261F24343CDEA75AEF38ADF5C95"},
    "pk": {"client": CLIENTS["client_bp"], "uid": "4139224003", "password": "1812098F2587DCAEF5CC21EAD93FAA751D212CD81C586CFD4B4F48C1B49D2A88"},
    "sg": {"client": CLIENTS["client_bp"], "uid": "4139211052", "password": "3BA22FEF36B7118B9FB1E1EB3E5A6DD84BDE696BD66B494269496E9834F00F3B"},
    "id": {"client": CLIENTS["client_bp"], "uid": "4109659017", "password": "7CE44389FE7D03FF892E682D00C5BE586B12789019CCCB466080CED41806DBAB"},
    "cis": {"client": CLIENTS["client_bp"], "uid": "3437100093", "password": "BIQQMXFAUK7MU1BSFEN1EGSNFBVPMX46VQ5BE1TJHARZHGVAVHAKIXBHUMWIBF2J"},
    "th": {"client": CLIENTS["client_bp"], "uid": "4113415247", "password": "2542DD73DD60B33E183C6A894F9F6A2FC7DAEC457B826C71D44BFD4470788BBB"},
    "tw": {"client": CLIENTS["client_bp"], "uid": "4113375272", "password": "6AB01F7FB110A4C9EB95DBA21BD0E63E622DF8E566157811910F81E54394A17D"},
    "eu": {"client": CLIENTS["client_bp"], "uid": "4139177376", "password": "E29B0A5C48E8B426BE3E9D977927606842310E2F14EB108F2B5D7F73D9C4B105"}
}

ENDPOINT_HEX_PAYLOADS = {
    "logingetdesc": "19d87e64f15e9db87392bc99506f0b94",
    "logingetaccountinfo": "701ab6a8dcd2e32bde5efd87d0da7545",
    "getmaillist": "59f0b3e90a6ff6ffed2f612996c74b04",
    "getlimitedeventopeninfo": "1a725b2c56ec52ba7d09623454c0a003",
    "getcustomeventopeninfo": "9aeaea80bb2ba264078712b7c32a4116",
    "getbpalldescs": "1a725b2c56ec52ba7d09623454c0a003",
    "getcollabdesc": "1a725b2c56ec52ba7d09623454c0a003"
}

VERSION_CACHE = {"version": None}
BASE_LINK = "https://dl.dir.freefiremobile.com/common/"
VALID_EXTENSIONS = (
    "png", "jpg", "jpeg", "webp", "gif", "bmp", "ktx",
    "html", "json", "mp4", "mp3", "wav", "ogg", "webm"
)

# ============================================================
# HTTP SESSION
# ============================================================

SESSION = requests.Session()

# Retry only safe GET requests for transient server errors. Never retry
# HTTP 429 automatically, and never automatically replay Garena POST requests.
retry_strategy = Retry(
    total=2,
    connect=2,
    read=0,
    status=0,
    backoff_factor=0.5,
    status_forcelist=[],
    allowed_methods=frozenset(["GET"]),
    respect_retry_after_header=True,
    raise_on_status=False
)

adapter = HTTPAdapter(
    max_retries=retry_strategy,
    pool_connections=50,
    pool_maxsize=50
)

SESSION.mount("http://", adapter)
SESSION.mount("https://", adapter)

BASE_HEADERS = {
    "Accept": "*/*",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
    "Content-Type": "application/x-www-form-urlencoded",
    "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
    "X-GA": "v1 1",
    "X-Unity-Version": "2022.3.47f1"
}

# ============================================================
# JWT SETTINGS
# ============================================================

# JWT generation can be slow, so do NOT use the old 10-second timeout.
JWT_CONNECT_TIMEOUT = float(os.getenv("JWT_CONNECT_TIMEOUT", "10"))
JWT_READ_TIMEOUT = float(os.getenv("JWT_READ_TIMEOUT", "45"))
JWT_TOTAL_WAIT = float(os.getenv("JWT_TOTAL_WAIT", "60"))
JWT_RETRY_DELAY = float(os.getenv("JWT_RETRY_DELAY", "5"))
JWT_MAX_ATTEMPTS = max(1, int(os.getenv("JWT_MAX_ATTEMPTS", "2")))

# A 429 response places this process in a cooldown. This is deliberately
# not an automatic retry: the upstream provider must be allowed to recover.
_jwt_cooldown_until = 0.0
_jwt_cooldown_lock = threading.Lock()


def safe_error_text(response):
    """Extract a useful error from a JWT/API response without crashing."""
    try:
        data = response.json()

        if isinstance(data, dict):
            for key in (
                "error",
                "message",
                "detail",
                "msg",
                "reason",
                "status"
            ):
                value = data.get(key)
                if value not in (None, ""):
                    return str(value)

            return json.dumps(data, ensure_ascii=False)[:1000]

        if data not in (None, ""):
            return str(data)[:1000]

    except Exception:
        pass

    text = (response.text or "").strip()
    return text[:1000] if text else f"HTTP {response.status_code}"


def _retry_after_seconds(response, default=60.0):
    """Read Retry-After as seconds or an HTTP date, with a safe upper bound."""
    value = response.headers.get("Retry-After", "").strip()
    if not value:
        return default
    try:
        return max(1.0, min(float(value), 900.0))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            seconds = (retry_at - datetime.now(timezone.utc)).total_seconds()
            return max(1.0, min(seconds, 900.0))
        except (TypeError, ValueError, OverflowError):
            return default


def get_token(region_data, release_version=None):
    """Request a JWT without hammering an upstream service during rate limits."""
    global _jwt_cooldown_until

    from urllib.parse import urlencode

    if not JWT_API:
        return None, "JWT_API is not configured"
    if not region_data.get("uid") or not region_data.get("password"):
        return None, "JWT credentials are missing for the selected region"

    with _jwt_cooldown_lock:
        remaining_cooldown = _jwt_cooldown_until - time.monotonic()
    if remaining_cooldown > 0:
        return None, (
            "JWT API is in rate-limit cooldown. Try again in "
            f"approximately {int(remaining_cooldown + 0.99)} seconds."
        )

    # The provider's current interface expects uid/password query parameters.
    url = f"{JWT_API}?{urlencode({'uid': region_data['uid'], 'password': region_data['password']})}"
    started = time.monotonic()
    last_error = "JWT API did not return a usable token"

    for attempt in range(1, JWT_MAX_ATTEMPTS + 1):
        remaining = JWT_TOTAL_WAIT - (time.monotonic() - started)
        if remaining <= 0:
            break
        timeout = (min(JWT_CONNECT_TIMEOUT, remaining), min(JWT_READ_TIMEOUT, remaining))

        try:
            response = SESSION.get(url, timeout=timeout)
            print(f"[JWT] HTTP {response.status_code}; attempt {attempt}/{JWT_MAX_ATTEMPTS}")

            if response.status_code == 429:
                wait_seconds = _retry_after_seconds(response)
                with _jwt_cooldown_lock:
                    _jwt_cooldown_until = max(
                        _jwt_cooldown_until, time.monotonic() + wait_seconds
                    )
                return None, (
                    "JWT API rate limited this application (HTTP 429). "
                    f"Wait approximately {int(wait_seconds + 0.99)} seconds "
                    "before trying again. No repeated request was sent."
                )

            if response.status_code >= 400:
                detail = safe_error_text(response)
                if response.status_code in (408, 425, 500, 502, 503, 504):
                    last_error = f"JWT API temporary error HTTP {response.status_code}: {detail}"
                    if attempt < JWT_MAX_ATTEMPTS:
                        time.sleep(min(JWT_RETRY_DELAY * attempt, 15.0))
                        continue
                else:
                    return None, f"JWT API returned HTTP {response.status_code}: {detail}"
                break

            try:
                data = response.json()
            except ValueError:
                data = None

            # This provider returns the Garena JWT under `jwt_token`. Its `access_token`
            # field may be an opaque value, so only accept fields that are actually
            # three-part JWT strings. Search nested wrappers without logging secrets.
            token_keys = ("jwt_token", "token", "jwt", "access_token", "accessToken", "auth_token")
            error_keys = ("error", "message", "detail", "msg", "reason")

            def is_jwt(value):
                if not isinstance(value, str):
                    return False
                value = value.strip().strip('"')
                parts = value.split(".")
                return len(parts) == 3 and all(parts)

            def find_jwt(obj, depth=0):
                if depth > 8:
                    return None
                if isinstance(obj, str):
                    return obj.strip().strip('"') if is_jwt(obj.strip().strip('"')) else None
                if isinstance(obj, dict):
                    # Prefer explicit token fields before descending into wrappers.
                    for key in token_keys:
                        value = obj.get(key)
                        if is_jwt(value.strip().strip('"')) if isinstance(value, str) else False:
                            return value.strip().strip('"')
                    for value in obj.values():
                        found = find_jwt(value, depth + 1)
                        if found:
                            return found
                elif isinstance(obj, list):
                    for value in obj:
                        found = find_jwt(value, depth + 1)
                        if found:
                            return found
                return None

            token = find_jwt(data)
            if not token and data is None:
                plain_body = (response.text or "").strip().strip('"')
                if is_jwt(plain_body):
                    token = plain_body

            if token:
                print(f"[JWT] JWT received on attempt {attempt}")
                return token, None

            # Return safe diagnostics (JSON type and field names only); do not
            # expose response bodies, credentials, or possible secret values.
            if isinstance(data, dict):
                shape = "JSON object; fields=" + ",".join(str(k) for k in list(data.keys())[:20])
                for key in error_keys:
                    value = data.get(key)
                    if isinstance(value, (str, int, float)) and str(value).strip():
                        last_error = f"JWT API returned HTTP 200 without a JWT; provider message: {str(value)[:250]}"
                        break
                else:
                    last_error = "JWT API returned HTTP 200 but no recognized JWT field was found (" + shape + ")"
            elif isinstance(data, list):
                last_error = f"JWT API returned HTTP 200 with a JSON list ({len(data)} item(s)) but no JWT"
            elif isinstance(data, str):
                last_error = "JWT API returned HTTP 200 with a string that is not a three-part JWT"
            elif data is None:
                content_type = response.headers.get("Content-Type", "unknown")
                last_error = f"JWT API returned HTTP 200 but body was not valid JSON or JWT (Content-Type: {content_type})"
            else:
                last_error = f"JWT API returned HTTP 200 with unsupported response type: {type(data).__name__}"

        except requests.exceptions.Timeout:
            last_error = "JWT API request timed out"
        except requests.exceptions.RequestException as exc:
            # Avoid printing URLs or credentials in exception logs.
            last_error = f"JWT network request failed: {type(exc).__name__}"
        except Exception as exc:
            last_error = f"JWT response processing failed: {type(exc).__name__}"

        if attempt < JWT_MAX_ATTEMPTS:
            time.sleep(min(JWT_RETRY_DELAY * attempt, 15.0))

    elapsed = time.monotonic() - started
    return None, f"JWT token was not received after {elapsed:.1f}s. {last_error}"


# ============================================================
# HELPERS
# ============================================================

def post_garena_with_retry(url, headers, raw_payload, allow_500_retry=False):
    """Send a POST request to Garena with bounded backoff retry on transient 5xx errors."""
    backoffs = (0.5, 1.5)
    response = None
    for attempt in range(len(backoffs) + 1):
        response = SESSION.post(
            url,
            headers=headers,
            data=raw_payload,
            timeout=(10, 30),
        )
        retryable = response.status_code in (502, 503, 504) or (
            allow_500_retry and response.status_code == 500
        )
        if not retryable or attempt == len(backoffs):
            return response
        time.sleep(backoffs[attempt])
    return response


def decompress_data(data):
    try:
        return gzip.decompress(data)
    except Exception:
        pass

    try:
        return zlib.decompress(data)
    except Exception:
        pass

    try:
        return zlib.decompress(data, -zlib.MAX_WBITS)
    except Exception:
        pass

    return data


def get_release_version():
    if VERSION_CACHE["version"]:
        return VERSION_CACHE["version"]

    try:
        response = SESSION.get(VERSION_API, timeout=(5, 15))
        response.raise_for_status()

        version = response.json().get("latest_release_version")

        if version:
            VERSION_CACHE["version"] = version
            return version

    except Exception as exc:
        print(f"[VERSION] Failed: {exc}")

    return "OB53"


def get_payload_for_endpoint(endpoint_name):
    if not endpoint_name:
        return "19d87e64f15e9db87392bc99506f0b94"

    clean_name = endpoint_name.strip().lower()

    return ENDPOINT_HEX_PAYLOADS.get(
        clean_name,
        "19d87e64f15e9db87392bc99506f0b94"
    )


def sanitize_and_format_url(val):
    """
    1. Converts .ff_extend and .ktxp extensions to .jpg.
    2. Strips trailing binary garbage after extension.
    3. Cleans leading dashes/symbols before folder names.
    4. Prepends BASE_LINK for relative paths.
    """

    if not val or not isinstance(val, str):
        return None

    cleaned = val.strip(\'\'"* \t\n\r\')

    if not cleaned:
        return None

    cleaned = re.sub(
        r'\.ff_extend\b',
        '.jpg',
        cleaned,
        flags=re.IGNORECASE
    )

    cleaned = re.sub(
        r'\.ktxp\b',
        '.jpg',
        cleaned,
        flags=re.IGNORECASE
    )

    ext_pattern = (
        r'(\.(?:png|jpg|jpeg|webp|gif|bmp|ktx|html|json|'
        r'mp4|mp3|wav|ogg|webm))'
    )

    match = re.search(ext_pattern, cleaned, re.IGNORECASE)

    if not match:
        if cleaned.lower().startswith(("http://", "https://")):
            return re.sub(r'[^\x20-\x7E].*$', '', cleaned)

        return None

    ext_end_idx = match.end()
    remainder = cleaned[ext_end_idx:]

    if remainder.startswith("?") or remainder.startswith("#"):
        valid_query = re.match(
            r'^[\?#a-zA-Z0-9_\-=&%.]+',
            remainder
        )

        if valid_query:
            cleaned = (
                cleaned[:ext_end_idx] +
                valid_query.group(0)
            )
        else:
            cleaned = cleaned[:ext_end_idx]
    else:
        cleaned = cleaned[:ext_end_idx]

    if cleaned.lower().startswith(("http://", "https://")):
        cleaned = re.sub(
            r'/(common|client)/\-+',
            r'/\1/',
            cleaned,
            flags=re.IGNORECASE
        )

        cleaned = re.sub(
            r'(https?://[^/]+/)\-+',
            r'\1',
            cleaned,
            flags=re.IGNORECASE
        )

        return cleaned

    clean_path = cleaned.lstrip('/- _*+%#@!&:=')
    clean_path = re.sub(r'^\-+', '', clean_path)

    if clean_path.lower().startswith("common/"):
        clean_path = re.sub(
            r'^common/\-+',
            'common/',
            clean_path,
            flags=re.IGNORECASE
        )

        return "https://dl.dir.freefiremobile.com/" + clean_path

    return BASE_LINK + clean_path


def decode_protobuf(raw_hex):
    try:
        decoder_response = SESSION.post(
            DECODER_API,
            json={"data": raw_hex},
            timeout=(5, 30)
        )

        if decoder_response.status_code == 200:
            decoder_json = decoder_response.json()
            protobuf = decoder_json.get("protobuf", {})

            if isinstance(protobuf, str):
                try:
                    protobuf = json.loads(protobuf)
                except Exception:
                    protobuf = {}

            if isinstance(protobuf, dict):
                return protobuf

    except Exception as exc:
        print(f"[DECODER] Failed: {exc}")

    return {}


# ============================================================
# ROUTES
# ============================================================

@app.route("/")
@app.route("/api")
def home():
    return render_template("ui.html")


@app.route("/get_version")
@app.route("/api/get_version")
def get_version_route():
    try:
        version = get_release_version()
        return jsonify({"version": version})

    except Exception as exc:
        return jsonify({
            "version": "OB53",
            "warning": str(exc)
        })


@app.route("/run_script")
@app.route("/api/run_script")
def run_script():
    start_time = time.time()

    try:
        server = request.args.get("server", "ind").lower()
        api_name = request.args.get("name")
        version_param = request.args.get("version")
        payload_override = (request.args.get("payload") or "").strip()

        if server not in REGIONS:
            return jsonify({
                "error": f"Invalid server region '{server}'"
            }), 400

        if not api_name:
            return jsonify({
                "error": "Missing endpoint target parameter 'name'"
            }), 400

        api_path = (
            urlparse(api_name).path.lstrip("/")
            if "://" in api_name
            else api_name.lstrip("/")
        )

        clean_api_name = api_path.split("/")[-1]
        allow_500_retry = clean_api_name.lower().startswith("get")

        payload_hex = payload_override or get_payload_for_endpoint(
            clean_api_name
        )

        release_version = (
            version_param
            if version_param
            else get_release_version()
        )

        region_data = REGIONS[server]

        # ========================================================
        # JWT: WAIT FOR REAL RESPONSE
        # ========================================================

        token, jwt_error = get_token(
            region_data,
            release_version
        )

        if not token:
            return jsonify({
                "success": False,
                "error": jwt_error or (
                    f"Authentication token generation failed "
                    f"for {server.upper()}"
                ),
                "stage": "jwt",
                "server": server,
                "version": release_version
            }), 502

        # ========================================================
        # GARANA REQUEST
        # ========================================================

        headers = BASE_HEADERS.copy()
        headers["Authorization"] = f"Bearer {token}"
        headers["ReleaseVersion"] = release_version

        url = f"{region_data['client']}/{api_path}"

        try:
            raw_payload = binascii.unhexlify(payload_hex)

            response = post_garena_with_retry(
                url,
                headers,
                raw_payload,
                allow_500_retry=allow_500_retry
            )

        except requests.exceptions.Timeout:
            return jsonify({
                "error": (
                    f"Timeout connecting to Garena server "
                    f"[{server.upper()}]"
                ),
                "stage": "garena"
            }), 504

        except requests.exceptions.RequestException as req_err:
            return jsonify({
                "error": f"Garena Connection Fault: {str(req_err)}",
                "stage": "garena"
            }), 502

        except (binascii.Error, ValueError) as hex_err:
            return jsonify({
                "error": f"Invalid hex payload: {str(hex_err)}",
                "stage": "payload"
            }), 400

        # ========================================================
        # TOKEN REFRESH ON 401
        # ========================================================

        if response.status_code == 401:
            print(
                f"[GARANA] 401 received for {server.upper()}, "
                f"refreshing JWT..."
            )

            token, jwt_error = get_token(
                region_data,
                release_version
            )

            if not token:
                return jsonify({
                    "success": False,
                    "error": (
                        jwt_error or
                        "JWT refresh failed after Garena returned 401"
                    ),
                    "stage": "jwt_refresh"
                }), 502

            headers["Authorization"] = f"Bearer {token}"

            try:
                response = post_garena_with_retry(
                    url,
                    headers,
                    raw_payload,
                    allow_500_retry=allow_500_retry
                )

            except requests.exceptions.Timeout:
                return jsonify({
                    "error": "Timeout during authenticated retry",
                    "stage": "garena_retry"
                }), 504

            except requests.exceptions.RequestException as exc:
                return jsonify({
                    "error": f"Garena retry failed: {str(exc)}",
                    "stage": "garena_retry"
                }), 502

        # ========================================================
        # GARANA RESPONSE CHECK
        # ========================================================

        if response.status_code != 200:
            # Include a short upstream explanation for diagnosis, but never
            # include request headers or the bearer token in the response.
            upstream_detail = safe_error_text(response)
            content_type = response.headers.get("Content-Type", "unknown")
            print(
                f"[GARANA] HTTP {response.status_code} server={server} "
                f"path={api_path} ver={release_version} ct={content_type} "
                f"bytes={len(response.content)} detail={upstream_detail[:300]}"
            )

            if response.status_code == 401:
                message = (
                    "Garena rejected the JWT (HTTP 401). The token generator "
                    "may be returning an expired/invalid token, or the "
                    "configured credentials/client region may not match. "
                    "Check the Vercel function logs and confirm the JWT source "
                    "is authorized and current."
                )
            else:
                message = f"Garena Endpoint returned HTTP {response.status_code}"

            http_status = 502 if response.status_code >= 500 else response.status_code
            return jsonify({
                "success": False,
                "error": message,
                "upstream_status": response.status_code,
                "upstream_detail": upstream_detail[:500],
                "stage": "garena",
                "server": server,
                "version": release_version
            }), http_status

        raw_bytes = decompress_data(response.content)

        if not raw_bytes:
            return jsonify({
                "success": False,
                "error": "Empty payload stream returned."
            }), 502

        raw_hex = raw_bytes.hex()
        raw_b64 = base64.b64encode(raw_bytes).decode("utf-8")
        decoded_ascii = raw_bytes.decode(
            "utf-8",
            errors="ignore"
        )

        protobuf_data = decode_protobuf(raw_hex)

        clean_strings = set()
        urls_set = set()

        # ========================================================
        # EXTRACT STRINGS FROM PROTOBUF JSON
        # ========================================================

        def extract_from_json_obj(obj):
            if isinstance(obj, dict):
                for val in obj.values():
                    extract_from_json_obj(val)

            elif isinstance(obj, list):
                for item in obj:
                    extract_from_json_obj(item)

            elif isinstance(obj, str):
                s_val = obj.strip()

                if s_val.startswith(("{", "[")):
                    try:
                        extract_from_json_obj(
                            json.loads(s_val)
                        )
                        return
                    except Exception:
                        pass

                formatted = sanitize_and_format_url(s_val)

                if formatted:
                    clean_strings.add(s_val)
                    urls_set.add(formatted)

        extract_from_json_obj(protobuf_data)

        # ========================================================
        # REGEX FALLBACK
        # ========================================================

        found_paths = re.findall(
            r'(https?://[^\s"\'()<>]+|'
            r'[\w\-_/]+\.(?:png|jpg|jpeg|webp|gif|bmp|ktx|html|'
            r'json|mp4|mp3|wav|ogg|webm|ff_extend|ktxp)(?:\d+)?)',
            decoded_ascii,
            re.IGNORECASE
        )

        for path in found_paths:
            formatted = sanitize_and_format_url(path)

            if formatted:
                clean_strings.add(path.strip())
                urls_set.add(formatted)

        urls_list = sorted(list(urls_set))

        execution_time_ms = round(
            (time.time() - start_time) * 1000,
            2
        )

        clean_endpoint_filename = re.sub(
            r'[^a-zA-Z0-9_\-]',
            '_',
            clean_api_name
        )

        return jsonify({
            "success": True,
            "endpoint": clean_endpoint_filename,
            "server": server,
            "version": release_version,
            "count": len(clean_strings),
            "raw_count": len(urls_list),
            "byte_size": len(raw_bytes),
            "execution_ms": execution_time_ms,
            "strings": sorted(list(clean_strings)),
            "urls": urls_list,
            "protobuf": protobuf_data,
            "raw_hex": raw_hex,
            "raw_b64": raw_b64,
            "raw_response": decoded_ascii
        })

    except Exception as exc:
        print(f"[RUN_SCRIPT] Internal error: {exc}")

        return jsonify({
            "success": False,
            "error": f"Internal Script Error: {str(exc)}"
        }), 500


# ============================================================
# CORS
# ============================================================

@app.after_request
def after_request(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = (
        "Content-Type,Authorization"
    )
    response.headers["Access-Control-Allow-Methods"] = (
        "GET,POST,OPTIONS"
    )
    return response


# ============================================================
# START
# ============================================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
        threaded=True
    )
