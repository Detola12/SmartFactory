# Module 1 Assignment: Packet Analysis
## Task 4: Wire-Level Protocol Annotation

---

## 4.2 MQTT Packet Annotations

### CONNECT Packet

| Field | Offset (bytes) | Raw Hex | Decoded Value |
|-------|---------------|---------|---------------|
| Frame type + flags (byte 1) | 0 | `10` | Type=CONNECT (0001), flags=0000 |
| Remaining length (byte 2) | 1 | `45` | 69 bytes |
| Protocol name length | 2–3 | `00 04` | 4 |
| Protocol name | 4–7 | `4D 51 54 54` | "MQTT" |
| Protocol version | 8 | `04` | 4 (MQTT 3.1.1) |
| Connect flags | 9 | `2C` | See breakdown below |
| Keep-alive | 10–11 | `00 3C` | 60 seconds |
| Client ID length | 12–13 | `00 1A` | 26 |
| Client ID | 14–… | `73 6D 61 72 74 …` | "smartfactory-publisher-001" |

**Connect Flags byte breakdown:** `0x2C` = `0010 1100`

| Bit | Name | Value | Meaning |
|-----|------|-------|---------|
| 7 | Username flag | 0 | No username |
| 6 | Password flag | 0 | No password |
| 5 | Will retain | 0 | Will message not retained |
| 4–3 | Will QoS | 01 | Will QoS = 1 |
| 2 | Will flag | 1 | Will message present (factory/line1/status = "offline") |
| 1 | Clean session | 0 | Clean session = False (persistent session) |
| 0 | Reserved | 0 | n/a |

---

### QoS 1 PUBLISH Packet

| Field | Offset (bytes) | Raw Hex | Decoded Value |
|-------|---------------|---------|---------------|
| Fixed header byte 1 | 0 | `33` | Type=PUBLISH(0011), DUP=0, QoS=01, RETAIN=1 |
| Remaining length | 1 | `1E` | 30 bytes |
| Topic length | 2–3 | `00 14` | 20 |
| Topic string | 4–… | `66 61 63 74 6F 72 79 …` | "factory/line1/status" |
| Packet Identifier | 24–25 | `00 01` | 1 |
| Payload | 26–… | `6F 6E 6C 69 6E 65` | "online" |

**Fixed header byte 1 bit expansion:** `0x33` = `0011 0011`

| Bits 7–4 (packet type) | Bit 3 (DUP) | Bits 2–1 (QoS) | Bit 0 (RETAIN) |
|------------------------|-------------|----------------|----------------|
| `0011` = PUBLISH (3)  | `0` = first transmission   | `01` = QoS 1   | `1` = RETAIN set      |

---

### PUBACK Packet

| Field | Offset | Raw Hex | Decoded Value |
|-------|--------|---------|---------------|
| Fixed header | 0 | `40` | Type=PUBACK (0100) |
| Remaining length | 1 | `02` | 2 bytes |
| Packet Identifier | 2–3 | `00 01` | 1 |

**Packet Identifier match:** PUBLISH PKT ID = 1 (frame 9, topic factory/line1/status) ; PUBACK PKT ID = 1 (frame 23) ; **Match? Yes**

---

## 4.3 CoAP Packet Annotations

### CON GET Request

```
Bytes: 42 01 e4 99  2e b1  39 6c 6f 63 61 6c 68 6f 73 74 ...
       [  Header  ] [Token] [Options...]
```

| Field | Bits/Bytes | Raw Value | Decoded Value |
|-------|-----------|-----------|---------------|
| Version (bits 7–6) | 2 bits | `01` | 1 (always 1) |
| Type (bits 5–4) | 2 bits | `00` | 0 = CON |
| TKL (bits 3–0) | 4 bits | `0010` | Token length = 2 |
| Code (byte 1) | 8 bits | `01` | 0.01 = GET |
| Message ID (bytes 2–3) | 16 bits | `e4 99` | 58521 |
| Token (bytes 4–TKL+3) | TKL bytes | `2e b1` | 0x2eb1 |
| Option Delta | 4 bits | `3` | Delta = 3, Option# = 3 (Uri-Host) |
| Option Length | 4 bits | `9` | 9 |
| Option Value | 9 bytes | `6c 6f 63 61 6c 68 6f 73 74` | "localhost" (Uri-Host); Uri-Path "factory" follows as option #11 |

**Byte 0 full expansion:** `0x42` = `0100 0010`

| Bit 7 | Bit 6 | Bit 5 | Bit 4 | Bit 3 | Bit 2 | Bit 1 | Bit 0 |
|-------|-------|-------|-------|-------|-------|-------|-------|
| Ver   | Ver   | T     | T     | TKL   | TKL   | TKL   | TKL   |
| `0`   | `1`   | `0`   | `0`   | `0`   | `0`   | `1`   | `0`   |

---

### ACK 2.05 Content Response

| Field | Bytes | Raw Hex | Decoded Value |
|-------|-------|---------|---------------|
| Fixed header byte 0 | 0 | `62` | Ver=01, T=10 (ACK), TKL=0010 (2) |
| Code byte 1 | 1 | `45` | 2.05 = Content (69) |
| Message ID | 2–3 | `e4 99` | 58521 (matches request? Yes) |
| Token | 4–… | `2e b1` | 0x2eb1 (matches request? Yes) |
| Option: Content-Format | … | `61 32` | Option# = 12, Value = 50 (application/json) |
| Payload Marker | … | `FF` | 0xFF |
| Payload | … | `7B 22 76 61 6C 75 65 …` | `{"value": 72.459, "unit": "C", "ts": "2026-05-28T23:19:37.031691+00:00"}` |

---

### Observe Notification

| Field | Value |
|-------|-------|
| Observe option number | 6 |
| Observe sequence value | 1 (frame 5; subsequent notifications increment: 2, 3, 4 …) |
| Message type | CON (server pushes notifications as Confirmable, type 0) |
| Response code | 2.05 Content (69) |

---

*Module 1 Assignment: Real-Time Data Analytics for IoT*
