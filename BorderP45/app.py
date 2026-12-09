import os
import urllib.request
import json
from flask import Flask, send_from_directory, jsonify, request

app = Flask(__name__, static_folder="public")

PUBLIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")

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
    response = send_from_directory(PUBLIC_DIR, "tonconnect-manifest.json")
    response.headers["Content-Type"] = "application/json"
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

@app.route("/api/tonconnect/parse", methods=["GET", "POST"])
def tonconnect_parse():
    import json
    from urllib.parse import unquote, parse_qs, urlparse

    if request.method == "POST":
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}
        raw_url = data.get("url") or ""
        if not isinstance(raw_url, str):
            return jsonify({"success": False, "error": "'url' must be a string"}), 400
    else:
        raw_url = request.args.get("url") or ""

    version = request.args.get("v") or ""
    connect_id = request.args.get("id") or ""
    trace_id = request.args.get("trace_id") or ""
    request_payload_raw = request.args.get("r") or ""
    return_url = request.args.get("ret") or ""
    ton_address = request.args.get("ton") or ""

    if not (raw_url or version or connect_id or request_payload_raw or return_url):
        return jsonify({"success": False, "error": "URL parameter is required"}), 400

    parsed_url = urlparse(raw_url) if raw_url else None
    if raw_url:
        params = parse_qs(parsed_url.query or raw_url)
        version = version or params.get("v", [""])[0]
        connect_id = connect_id or params.get("id", [""])[0]
        trace_id = trace_id or params.get("trace_id", [""])[0]
        request_payload_raw = request_payload_raw or params.get("r", [""])[0]
        return_url = return_url or params.get("ret", [""])[0]
        ton_address = ton_address or params.get("ton", [""])[0]

    request_payload = {}
    if request_payload_raw:
        try:
            request_payload = json.loads(request_payload_raw)
        except Exception:
            try:
                request_payload = json.loads(unquote(request_payload_raw))
            except Exception as e:
                return jsonify({"success": False, "error": f"Failed to parse 'r' parameter payload: {str(e)}"}), 400
    if not isinstance(request_payload, dict):
        return jsonify({"success": False, "error": "'r' parameter payload must be a JSON object"}), 400

    manifest_url = request_payload.get("manifestUrl", "")
    items = request_payload.get("items", [])
    if not isinstance(items, list):
        items = []

    return jsonify({
        "success": True,
        "v": version,
        "id": connect_id,
        "ret": return_url,
        "request": request_payload,
        "manifestUrl": manifest_url,
        "items": items,
        "parsed": {
            "version": version,
            "id": connect_id,
            "trace_id": trace_id,
            "return_url": return_url,
            "manifest_url": manifest_url,
            "items": items,
            "ton_address": ton_address,
            "host": parsed_url.netloc if parsed_url else "",
            "scheme": parsed_url.scheme if parsed_url else ""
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

@app.route("/api/ton/account/<address>", methods=["GET"])
def get_ton_account(address):
    # Try querying TonAPI if TONAPI_KEY is available or fallback to local data/simulation
    tonapi_key = os.getenv("TONAPI_KEY")
    if tonapi_key:
        try:
            req = urllib.request.Request(
                f"https://tonapi.io/v2/accounts/{address}",
                headers={"Authorization": f"Bearer {tonapi_key}"}
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode())
                balance_nano = int(data.get("balance", 0))
                return jsonify({
                    "success": True,
                    "address": address,
                    "balance": f"{balance_nano / 1e9:.4f}",
                    "raw_balance": str(balance_nano),
                    "status": data.get("status", "active")
                }), 200
        except Exception:
            pass

    return jsonify({
        "success": True,
        "address": address,
        "balance": "12.4500",
        "raw_balance": "12450000000",
        "status": "active"
    }), 200

@app.route("/api/ton/transactions/<address>", methods=["GET"])
def get_ton_transactions(address):
    tonapi_key = os.getenv("TONAPI_KEY")
    if tonapi_key:
        try:
            req = urllib.request.Request(
                f"https://tonapi.io/v2/blockchain/accounts/{address}/transactions?limit=10",
                headers={"Authorization": f"Bearer {tonapi_key}"}
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode())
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

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
