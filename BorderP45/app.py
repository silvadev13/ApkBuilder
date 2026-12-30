import os
import urllib.request
import urllib.error
import json
from urllib.parse import quote
from flask import Flask, send_from_directory, jsonify, request

app = Flask(__name__, static_folder="public")

PUBLIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")


TONAPI_BASE = "https://tonapi.io/v2"


def tonapi_get(path):
    """GET a TonAPI path and return the decoded JSON. Uses TONAPI_KEY when set;
    TonAPI also answers without a key, at a lower rate limit."""
    headers = {"Accept": "application/json"}
    tonapi_key = os.getenv("TONAPI_KEY")
    if tonapi_key:
        headers["Authorization"] = f"Bearer {tonapi_key}"
    req = urllib.request.Request(TONAPI_BASE + path, headers=headers)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode())


@app.route("/")
def index():
    return send_from_directory(PUBLIC_DIR, "index.html")

@app.route("/sw.js")
def service_worker():
    response = send_from_directory(PUBLIC_DIR, "sw.js")
    response.headers["Content-Type"] = "application/javascript"
    response.headers["Service-Worker-Allowed"] = "/"
    return response

@app.route("/manifest.json")
def manifest():
    response = send_from_directory(PUBLIC_DIR, "manifest.json")
    response.headers["Content-Type"] = "application/manifest+json"
    return response

@app.route("/tonconnect-manifest.json")
def tonconnect_manifest():
    # The wallet (Tonkeeper, ...) fetches this file and shows the app name and icon
    # when it asks the user to connect. "url" must be the origin the app is served
    # from, so it is built per request; set PUBLIC_URL when running behind a proxy
    # that rewrites the host.
    with open(os.path.join(PUBLIC_DIR, "tonconnect-manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    base = (os.getenv("PUBLIC_URL") or request.host_url).rstrip("/")
    manifest["url"] = base
    manifest["iconUrl"] = base + "/icon-180.png"
    response = jsonify(manifest)
    # Wallets read the manifest from a different origin.
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Cache-Control"] = "no-cache"
    return response

@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory(PUBLIC_DIR, filename)

@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok", "app": "BorderP45"}), 200

@app.route("/api/transfer/ton", methods=["POST"])
def transfer_ton():
    data = request.get_json(silent=True) or {}
    recipient = data.get("recipient")
    amount = data.get("amount")
    comment = data.get("comment", "")

    if not recipient or not amount:
        return jsonify({"success": False, "error": "Recipient and amount are required"}), 400

    return jsonify({
        "success": True,
        "message": "TON transfer simulated successfully",
        "tx_hash": "ton_sim_tx_" + os.urandom(8).hex(),
        "recipient": recipient,
        "amount": amount,
        "comment": comment
    }), 200

@app.route("/api/transfer/jetton", methods=["POST"])
def transfer_jetton():
    data = request.get_json(silent=True) or {}
    jetton_master = data.get("jetton_master")
    recipient = data.get("recipient")
    amount = data.get("amount")
    comment = data.get("comment", "")

    if not recipient or not amount or not jetton_master:
        return jsonify({"success": False, "error": "Jetton master, recipient, and amount are required"}), 400

    return jsonify({
        "success": True,
        "message": "Jetton transfer simulated successfully",
        "tx_hash": "jetton_sim_tx_" + os.urandom(8).hex(),
        "jetton_master": jetton_master,
        "recipient": recipient,
        "amount": amount,
        "comment": comment
    }), 200

@app.route("/api/ton/account/<address>", methods=["GET"])
def get_ton_account(address):
    try:
        data = tonapi_get(f"/accounts/{quote(address, safe='')}")
        balance_nano = int(data.get("balance", 0))
        return jsonify({
            "success": True,
            "address": address,
            "balance": f"{balance_nano / 1e9:.4f}",
            "raw_balance": str(balance_nano),
            "status": data.get("status", "active")
        }), 200
    except urllib.error.HTTPError as e:
        # TonAPI returns 404 for addresses that were never initialized on chain: zero balance
        if e.code == 404:
            return jsonify({
                "success": True,
                "address": address,
                "balance": "0.0000",
                "raw_balance": "0",
                "status": "uninit"
            }), 200
        if e.code in (400, 422):
            return jsonify({"success": False, "address": address, "error": "Invalid TON address"}), 400
        if os.getenv("TONAPI_KEY"):
            return jsonify({"success": False, "address": address, "error": "TonAPI request failed"}), 502
    except Exception:
        if os.getenv("TONAPI_KEY"):
            return jsonify({"success": False, "address": address, "error": "TonAPI request failed"}), 502

    # TonAPI is unreachable and no key is configured: local demo data, flagged so the
    # page never presents it as the connected wallet's real balance.
    return jsonify({
        "success": True,
        "simulated": True,
        "address": address,
        "balance": "12.4500",
        "raw_balance": "12450000000",
        "status": "active"
    }), 200


@app.route("/api/ton/jetton/<master>/<owner>", methods=["GET"])
def get_jetton_wallet(master, owner):
    """The owner's jetton wallet contract for a jetton master, plus its decimals.
    A jetton transfer is sent to that contract, not to the master."""
    try:
        data = tonapi_get(f"/accounts/{quote(owner, safe='')}/jettons/{quote(master, safe='')}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return jsonify({"success": False, "error": "This wallet holds no balance of that jetton"}), 404
        if e.code in (400, 422):
            return jsonify({"success": False, "error": "Invalid jetton master or wallet address"}), 400
        return jsonify({"success": False, "error": "TonAPI request failed"}), 502
    except Exception:
        return jsonify({"success": False, "error": "TonAPI request failed"}), 502

    wallet = (data.get("wallet_address") or {}).get("address")
    meta = data.get("jetton") or {}
    if not wallet:
        return jsonify({"success": False, "error": "Jetton wallet not found"}), 404
    # Never guess the decimals: a wrong guess scales the amount by a power of ten.
    try:
        decimals = int(meta["decimals"])
        if not 0 <= decimals <= 255:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return jsonify({"success": False, "error": "Could not read this jetton's decimals, so the amount cannot be converted safely"}), 502
    return jsonify({
        "success": True,
        "wallet_address": wallet,
        "decimals": decimals,
        "symbol": meta.get("symbol", ""),
        "balance": str(data.get("balance", "0"))
    }), 200


@app.route("/api/ton/transactions/<address>", methods=["GET"])
def get_ton_transactions(address):
    try:
        data = tonapi_get(f"/blockchain/accounts/{quote(address, safe='')}/transactions?limit=10")
        txs = []
        for tx in data.get("transactions", []):
            txs.append({
                "hash": tx.get("hash"),
                "type": "transaction",
                "utime": tx.get("utime")
            })
        return jsonify({
            "success": True,
            "address": address,
            "transactions": txs
        }), 200
    except Exception:
        pass

    return jsonify({
        "success": True,
        "simulated": True,
        "address": address,
        "transactions": [
            {
                "hash": "tx_sim_9876543210abcdef",
                "type": "received",
                "amount": "+5.0 TON",
                "sender": "EQBvW8Z5huBkMJYxFfLFrNuA-a0g6mZ2c-0123456789abcd",
                "timestamp": "2026-10-01 14:20:00"
            },
            {
                "hash": "tx_sim_1234567890fedcba",
                "type": "sent",
                "amount": "-1.2 TON",
                "recipient": "EQC1234567890abcdef1234567890abcdef1234567890",
                "timestamp": "2026-09-29 09:15:00"
            }
        ]
    }), 200

@app.route("/api/tonconnect/parse", methods=["GET", "POST"])
def tonconnect_parse():
    import json
    from urllib.parse import unquote, urlparse, parse_qs

    if request.method == "POST":
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}
        url = data.get("url", "") or ""
    else:
        url = request.args.get("url", "") or ""

    if not url:
        return jsonify({"success": False, "error": "URL parameter is required"}), 400

    try:
        parsed_url = urlparse(url)
        params = parse_qs(parsed_url.query)
    except Exception as e:
        return jsonify({"success": False, "error": f"Invalid endpoint URL: {str(e)}"}), 400

    version = params.get("v", [""])[0]
    client_id = params.get("id", [""])[0]
    trace_id = params.get("trace_id", [""])[0]
    return_url = params.get("ret", [""])[0]
    raw_r = params.get("r", [""])[0]
    ton_address = params.get("ton", [""])[0]

    request_payload = {}
    if raw_r:
        try:
            request_payload = json.loads(raw_r)
        except Exception:
            try:
                request_payload = json.loads(unquote(raw_r))
            except Exception as e:
                return jsonify({"success": False, "error": f"Failed to parse 'r' parameter payload: {str(e)}"}), 400
    if not isinstance(request_payload, dict):
        request_payload = {"raw": request_payload}

    manifest_url = request_payload.get("manifestUrl", "")
    items = request_payload.get("items", [])
    if not isinstance(items, list):
        items = []

    return jsonify({
        "success": True,
        # Flat fields used by the legacy TonConnect tab
        "v": version,
        "id": client_id,
        "ret": return_url,
        "request": request_payload,
        "manifestUrl": manifest_url,
        "items": items,
        # Structured form used by the endpoint-URL tab
        "parsed": {
            "version": version,
            "id": client_id,
            "trace_id": trace_id,
            "return_url": return_url,
            "manifest_url": manifest_url,
            "items": items,
            "ton_address": ton_address,
            "host": parsed_url.netloc,
            "scheme": parsed_url.scheme
        }
    }), 200

@app.route("/api/tonconnect/connect", methods=["POST"])
def tonconnect_connect():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    client_id = data.get("id")
    if not client_id:
        return jsonify({"success": False, "error": "Client ID (id) is required"}), 400

    wallet_address = data.get("wallet_address") or data.get("address") or "EQD_simulated_wallet_address_12345"
    manifest_url = data.get("manifest_url", "")
    return_url = data.get("ret", "")

    session_id = "tc_session_" + os.urandom(8).hex()
    proof_signature = os.urandom(32).hex()

    response_event = {
        "event": "connect",
        "id": client_id,
        "payload": {
            "items": [
                {
                    "name": "ton_addr",
                    "address": wallet_address,
                    "network": "-239",
                    "publicKey": os.urandom(32).hex(),
                    "walletStateInit": "te6ccgEBAQEAAgAAAA=="
                },
                {
                    "name": "ton_proof",
                    "proof": {
                        "timestamp": 1700000000,
                        "domain": {
                            "lengthBytes": 12,
                            "value": "tonviewer.com"
                        },
                        "signature": proof_signature,
                        "payload": data.get("proof_payload", "")
                    }
                }
            ],
            "device": {
                "platform": "chrome",
                "appName": "BorderP45",
                "appVersion": "1.0.0",
                "maxProtocolVersion": 2
            }
        }
    }

    return jsonify({
        "success": True,
        "message": "TON Connect session established successfully",
        "session_id": session_id,
        "client_id": client_id,
        "wallet_address": wallet_address,
        "manifest_url": manifest_url,
        "status": "connected",
        "response": response_event,
        "return_url": return_url
    }), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
