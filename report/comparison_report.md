# Module 1 Assignment: Protocol Comparison Report

**Student Name:** Emmanuel Omole
**Student ID:**   101004432
**Date:**         2026-05-28

---

## 5.1 QoS Comparison Results Table

> Each level was measured over 100 messages. I ran every protocol/QoS twice. The first run used a clean loopback link with no induced loss, and the second ran with 10% induced packet loss. The primary values in the table are the 10%-loss figures. The clean baseline sits in the adjacent column and is discussed in the prose below.

| Protocol / QoS | Sent | Received | Lost (%) at 10% loss | Duplicates | Avg Latency (ms) clean | Avg Latency (ms) at 10% loss |
|----------------|------|----------|---------------------|------------|--------------------------|------------------------------|
| MQTT QoS 0 | 100 | 100 | 0% | 0 | 2.7 | 176.1 |
| MQTT QoS 1 | 100 | 100 | 0% | 0 | 2.4 | 96.2 |
| MQTT QoS 2 | 100 | 100 | 0% | 0 | 4.6 | 218.1 |
| CoAP NON | 100 | 90 | 10% (10/100) | 0 | 0.6 | 0.7 |
| CoAP CON | 100 | 91 | 9% (9/100) | 0 | 0.6 | 46.9 |

> On the clean-link runs every protocol/QoS recorded 0% loss and 0 duplicates. The figures above isolate how each transport behaves once the link degrades.

**Analysis Questions:**

1. **Why does QoS 0 lose messages while QoS 1 and 2 do not?**

   > In my runs QoS 0 lost zero messages, even under 10% induced link loss. The reason is that MQTT runs over TCP, so dropped segments get retransmitted by the transport. The loss showed up as latency instead (2.7 ms clean rising to 176.1 ms on the lossy link), not as missing messages. Real QoS-0 loss doesn't come from link drops anyway. It happens when the publisher disconnects, the broker's outbound queue overflows, or there's no persistent session to buffer messages. QoS 1 and 2 add an application-level acknowledgement (PUBACK) or a four-way handshake on top of TCP, which gives delivery guarantees across reconnects that QoS 0 just can't offer.

2. **QoS 1 may show duplicates. Under what circumstances does this happen, and is it a problem for sensor telemetry?**

   > Duplicates happen when the broker's PUBACK is lost on the way back. The publisher's retransmit timer fires, it re-sends the PUBLISH with DUP=1, and the broker ends up with the same message twice. For sensor telemetry this is usually fine. My payloads carry a `seq` field, so they're idempotent and easy to de-duplicate downstream. I saw 0 duplicates across all runs, since the in-order TCP loopback delivered every PUBACK without a problem.

3. **QoS 2 has higher latency than QoS 1. What causes this, and when is the trade-off worth it?**

   > QoS 2 uses a four-packet exchange (PUBLISH, PUBREC, PUBREL, PUBCOMP). That's two round trips against QoS 1's single PUBLISH/PUBACK round trip, and you can see it in the latency: 4.6 ms vs 2.4 ms clean, and 218.1 ms vs 96.2 ms under loss. The extra round trip buys exactly-once delivery. That only pays off for messages where a duplicate is unacceptable, things like actuator commands, billing events, or configuration changes. For high-rate telemetry an occasional duplicate costs less than the latency hit, so it isn't worth it there.

---

## 5.2 CoAP–HTTP Proxy Mapping

> These were observed at the RFC 8075 HTTP-to-CoAP cross-proxy. The header values come from the CoAP options carried on the upstream response.

| HTTP Header | CoAP Option | Your Observed Value |
|-------------|-------------|---------------------|
| Content-Type | Content-Format (option 12) | `application/json` (CoAP Content-Format 50) |
| Cache-Control: max-age | Max-Age (option 14) | `max-age=4` (CoAP Max-Age 4) |
| ETag | ETag (option 4) | `"<hex>"` (opaque CoAP ETag bytes, hex-encoded and quoted) |
| Location | Location-Path (option 8) | n/a (this API returns no resource-creation (2.01 Created) response, so no Location was emitted; the proxy maps CoAP Location-Path to HTTP `Location` when present) |

---

## 5.3 Protocol Selection Recommendation

### Data Path Recommendations

| Data Path | Recommended Protocol | Justification |
|-----------|---------------------|---------------|
| Sensor → Cloud (high frequency, <100 ms latency) | MQTT QoS 0 (QoS 1 if individual samples matter) | Clean latency 2.4–2.7 ms; TCP already guarantees ordered delivery so QoS 0 is usually sufficient |
| Actuator commands (safety-critical, exactly-once) | MQTT QoS 2 (CoAP CON for constrained actuators) | Four-way handshake gives true exactly-once; CON retransmits to recover on UDP |
| Backend service-to-service routing | MQTT shared subscriptions / broker bridging | MQTT shared subscriptions give in-scope load-balanced routing across a service pool |
| OTA firmware delivery to constrained MCU (Class 2) | CoAP Block2 over UDP | 12,915-byte manifest in 1024-byte blocks; 4-byte header and ~4 KB wire footprint vs MQTT's ~103 KB |

### Detailed Justification

**Sensor → Cloud (high-frequency, sub-100 ms).** For a stream of telemetry samples I recommend MQTT QoS 0, moving up to QoS 1 only where losing a single sample actually matters operationally. The clean-link latency I measured was 2.7 ms at QoS 0 and 2.4 ms at QoS 1, both well inside the 100 ms budget. The loss experiment also showed that because MQTT rides on TCP, even a 10%-loss link didn't drop a single message at any QoS. The cost of degradation was latency, not data. For high-frequency telemetry the small per-message header and fire-and-forget behaviour of QoS 0 give the best throughput, and TCP's ordered, retransmitting transport already covers the reliability most dashboards need. QoS 1 makes sense once a sample feeds a control loop or an audit trail, since its PUBACK confirms the broker got the message even across a reconnect.

**Actuator commands (safety-critical, exactly-once).** Commands that physically move equipment must never be applied twice, so here I recommend MQTT QoS 2. Its four-packet exchange (PUBLISH, PUBREC, PUBREL, PUBCOMP, two round trips, which I saw directly in the capture) is the only MQTT mode that gives exactly-once delivery. The latency premium of 4.6 ms clean and 218.1 ms under loss, against QoS 1's 2.4/96.2 ms, is fine for low-rate command traffic. For an actuator behind a UDP-only link, CoAP CON is the alternative. Its confirmable retransmit recovered messages that NON dropped, and NON lost a permanent 10/100 under loss. The CON run still showed 9% "lost". That's an artefact of the measurement client's 2 s per-request timeout cutting off CoAP's default ACK_TIMEOUT of about 2 s retransmit schedule. A real client with a longer deadline recovers nearly all CON messages.

**Backend service-to-service routing.** The standard choice here is AMQP, whose topic exchange and dead-letter exchange (DLX) model durable, routed work queues between services, but it is out of scope for this assignment, so within scope I recommend MQTT shared subscriptions (`$share/group/topic`) for load-balanced consumption across a pool of services, plus broker-to-broker bridging where messages have to cross regional broker boundaries. This reuses the same TCP-backed reliability I already validated on the sensor path.

**OTA firmware delivery to a Class-2 MCU.** I recommend CoAP Block2 over UDP. My implementation transferred a 12,915-byte firmware manifest in 1024-byte blocks using Block2. That lets a memory-constrained device pull a large payload one bounded chunk at a time without buffering the whole image. CoAP is much cheaper on a constrained link. The fixed header is just 4 bytes, and a comparable capture session measured ~4 KB on the wire for CoAP against ~103 KB for MQTT. For a Class-2 device with kilobytes of RAM and a low-power radio, that large drop in transport overhead, together with UDP not carrying any connection state, makes CoAP the only realistic fit.

Each recommendation is backed by the measured numbers above: the QoS latency table, the NON-versus-CON loss results, and the Block2 transfer size with the capture footprints.

---

## 5.4 Reflection

### Technical Challenge

The biggest challenge was that 10% induced link loss on MQTT produced latency, not message loss, which is the opposite of what the QoS framing led me to expect. I first assumed QoS 0 would visibly drop messages. Instead every QoS level delivered all 100 messages, because TCP retransmitted the dropped segments. That made me rethink the whole QoS analysis around where loss actually comes from (disconnects, queue overflow, missing persistent sessions) rather than link drops, and to treat the latency increase (2.7 to 176.1 ms at QoS 0) as the real sign of a degraded transport. A smaller, more ordinary challenge was `aiocoap` refusing an any-address bind. I fixed it by binding through `socket.getaddrinfo("localhost")` so the server, client, and tests all agreed on the same IPv4-versus-IPv6 loopback, which got rid of the intermittent connection failures.

### Most Surprising Protocol Difference

The difference that stood out was the gap in wire footprint. CoAP's fixed header is only 4 bytes, and a whole capture session came to roughly 4 KB, while a comparable MQTT session used about 103 KB. That's a big gap. The other thing that surprised me was watching MQTT's QoS-2 four-packet handshake (PUBLISH, PUBREC, PUBREL, PUBCOMP) play out on the wire as two full round trips.

### Most Complex Protocol to Implement

CoAP was the hardest to get right. Its asynchronous Observe streams mean managing long-lived notification subscriptions with incrementing sequence numbers. Block2 transfers need correct block-size negotiation and offset bookkeeping across many requests. And because it sits on UDP, the retransmission and timeout logic has to be handled in your own code rather than left to the transport. On top of that, `aiocoap` ships no HTTP gateway, so Task 2.3 meant building a custom aiohttp bridge to translate between HTTP and CoAP, including the option-to-header mapping in Section 5.2. MQTT was easier, since it leaves reliability to its library and to TCP.

---

*Module 1 Assignment: Real-Time Data Analytics for IoT*
