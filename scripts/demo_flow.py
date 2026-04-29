"""
Demo script: simulates a full cross-channel conversation journey.

Flow:
  1. Login as admin → get JWT
  2. Start a VOICE conversation for customer "cust-demo-001"
  3. Send a voice message
  4. Start a WHATSAPP conversation for the same customer
  5. Send a WhatsApp message — AI should have voice history in context
  6. Print the dashboard summary

Run with: python -m scripts.demo_flow
Requires the server to be running: uvicorn app.main:app --reload
"""
import httpx
import json

BASE = "http://127.0.0.1:8000"
CUSTOMER_ID = "cust-demo-001"

def pretty(label: str, data: dict) -> None:
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")
    print(json.dumps(data, indent=2, default=str))


def main() -> None:
    client = httpx.Client(base_url=BASE)

    # ── 1. Login ──────────────────────────────────────────────────
    resp = client.post("/auth/login", json={"email": "admin@demo.com", "password": "Admin1234!"})
    resp.raise_for_status()
    token_data = resp.json()
    token = token_data["access_token"]
    pretty("1. Login", token_data)

    headers = {"Authorization": f"Bearer {token}"}

    # ── 2. Create VOICE conversation ───────────────────────────────
    resp = client.post(
        "/api/conversations",
        json={"customer_id": CUSTOMER_ID, "channel": "voice", "customer_name": "Jane Demo", "language": "en"},
        headers=headers,
    )
    resp.raise_for_status()
    voice_conv = resp.json()
    pretty("2. Voice conversation created", voice_conv)
    voice_id = voice_conv["id"]

    # ── 3. Send voice message ──────────────────────────────────────
    resp = client.post(
        f"/api/conversations/{voice_id}/messages",
        json={"content": "Hi, I want to reset my account password."},
        headers=headers,
    )
    resp.raise_for_status()
    voice_reply = resp.json()
    pretty("3. Voice message + AI reply", voice_reply)

    # ── 4. Create WHATSAPP conversation (same customer) ────────────
    resp = client.post(
        "/api/conversations",
        json={"customer_id": CUSTOMER_ID, "channel": "whatsapp", "customer_name": "Jane Demo", "language": "en"},
        headers=headers,
    )
    resp.raise_for_status()
    wa_conv = resp.json()
    pretty("4. WhatsApp conversation created", wa_conv)
    wa_id = wa_conv["id"]

    # ── 5. Send WhatsApp follow-up ─────────────────────────────────
    resp = client.post(
        f"/api/conversations/{wa_id}/messages",
        json={"content": "Hi again, I am following up on my earlier issue."},
        headers=headers,
    )
    resp.raise_for_status()
    wa_reply = resp.json()
    pretty("5. WhatsApp message + AI reply (should reference voice history)", wa_reply)

    print(f"\n  memory_messages_used = {wa_reply.get('memory_messages_used')}")
    print("  (If > 0, cross-channel history was loaded into the AI context)")

    # ── 6. Dashboard summary ──────────────────────────────────────
    resp = client.get("/api/dashboard/summary", headers=headers)
    resp.raise_for_status()
    pretty("6. Dashboard summary", resp.json())

    print("\n✅ Demo complete.")


if __name__ == "__main__":
    main()
