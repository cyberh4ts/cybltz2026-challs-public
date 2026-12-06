// "Quantum Radio Code" badge.
//
// Advertises DEVICE_NAME next to a 128-bit service UUID.
//
// One custom service with a single characteristic:
//   read  -> "what's my name?"
//   write -> the player's answer
//   read  -> the flag if that connection wrote DEVICE_NAME, otherwise a nudge
//
// Each connection has its own state, so one team solving it never shows the flag
// to anyone else, and nothing secret is ever advertised. The service is registered
// with NimBLE directly (not NimBLE-Arduino's NimBLECharacteristic) so every read,
// including the follow-up Read Blobs of a long read, is answered from that
// connection's state; NimBLE-Arduino serves one value buffer shared by everyone.
//
// The on-board 0.42" OLED (72x40, SSD1306, SDA GPIO5 / SCL GPIO6) shows crew-facing
// status only, never the flag, since the board sits in plain view.
// The BOOT button (GPIO9) turns the screen on and off.
//
// The serial output is a verbose ESP-IDF-style debug log. The page players find
// is a capture of it, so keep the two in step.

#include <Arduino.h>
#include <NimBLEDevice.h>
#include <host/ble_hs.h>
#include <services/gap/ble_svc_gap.h>
#include <services/gatt/ble_svc_gatt.h>
#include <U8g2lib.h>
#include <Wire.h>

#include <atomic>
#include <map>
#include <mutex>
#include <string>
#include <vector>

#include "logic.h"

// ESP-IDF log line format: "<level> (<ms since boot>) <tag>: <message>"
#define LOG(level, tag, fmt, ...) Serial.printf(level " (%lu) " tag ": " fmt "\n", millis(), ##__VA_ARGS__)

struct Session {
  State state = State::Asking;
  int wrong = 0;
  uint32_t started = 0;
  uint32_t lastSeen = 0;
};

static NimBLEServer* server;
static std::map<uint16_t, Session> sessions;  // keyed by connection handle
// BLE callbacks run on the NimBLE task and loop() on the Arduino task, so
// every touch of `sessions` goes through this lock.
static std::mutex lock;

// Counters for the screen (written from BLE callbacks, read from loop()).
static std::atomic<uint32_t> totalWrites{0}, solves{0}, lastActivity{0};

static U8G2_SSD1306_72X40_ER_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE, /*clock=*/6, /*data=*/5);
static bool oledFound = false, oledOn = true;
constexpr int BOOT_BUTTON = 9;

static std::string hex(const uint8_t* p, size_t n) {
  std::string out;
  out.reserve(n * 3);
  char b[4];
  for (size_t i = 0; i < n; i++) {
    snprintf(b, sizeof b, "%02x ", p[i]);
    out += b;
  }
  if (!out.empty()) out.pop_back();
  return out;
}

static void logParams(const char* what, NimBLEConnInfo& info) {
  LOG("D", "ble", "conn %u %sitvl %.2f ms latency %u timeout %u ms", info.getConnHandle(), what,
      info.getConnInterval() * 1.25f, info.getConnLatency(), info.getConnTimeout() * 10);
}

// The session for a connection, created if a callback beats onConnect to it.
// Call with `lock` held.
static Session& session(uint16_t conn, uint32_t now) {
  auto it = sessions.find(conn);
  if (it == sessions.end()) it = sessions.emplace(conn, Session{State::Asking, 0, now, now}).first;
  return it->second;
}

class ServerCallbacks : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer*, NimBLEConnInfo& info) override {
    uint32_t now = millis();
    Session s;
    s.started = now;
    s.lastSeen = now;
    {
      std::lock_guard<std::mutex> g(lock);
      sessions[info.getConnHandle()] = s;
    }
    lastActivity = now;
    LOG("I", "ble", "conn %u peer %s (%s)", info.getConnHandle(), info.getAddress().toString().c_str(),
        info.getAddress().isRpa() ? "random" : "public");
    logParams("", info);
    // Advertising stops when a central connects; keep it going for other teams.
    // (NimBLE restarts it on disconnect itself, see advertiseOnDisconnect.)
    if (server->getConnectedCount() < CONFIG_BT_NIMBLE_MAX_CONNECTIONS && !NimBLEDevice::startAdvertising())
      LOG("W", "ble", "adv restart failed");
    LOG("D", "ble", "conns %u/%d, adv %s", server->getConnectedCount(), CONFIG_BT_NIMBLE_MAX_CONNECTIONS,
        NimBLEDevice::getAdvertising()->isAdvertising() ? "on" : "off");
  }

  void onMTUChange(uint16_t mtu, NimBLEConnInfo& info) override {
    LOG("D", "ble", "conn %u mtu %u", info.getConnHandle(), mtu);
  }

  void onConnParamsUpdate(NimBLEConnInfo& info) override { logParams("params ", info); }

  void onDisconnect(NimBLEServer*, NimBLEConnInfo& info, int reason) override {
    uint32_t secs = 0;
    {
      std::lock_guard<std::mutex> g(lock);
      auto it = sessions.find(info.getConnHandle());
      if (it != sessions.end()) {
        secs = (millis() - it->second.started) / 1000;
        sessions.erase(it);
      }
    }
    LOG("I", "ble", "disconnect conn %u reason 0x%02x after %lus", info.getConnHandle(), reason & 0xff, secs);
  }
};

static uint16_t chrHandle;
static const NimBLEUUID svcUuid(SERVICE_UUID), chrUuid(CHAR_UUID);

static int onRead(uint16_t conn, os_mbuf* om) {
  // NimBLE calls this for every read and applies the offset itself. The response
  // buffer already holds the ATT header on the first read (offset 0) and is empty
  // for follow-up Read Blobs, which aren't logged or counted as activity.
  bool first = OS_MBUF_PKTLEN(om) > 0;
  State st = State::Asking;
  if (conn != BLE_HS_CONN_HANDLE_NONE) {
    std::lock_guard<std::mutex> g(lock);
    uint32_t now = millis();
    Session& s = session(conn, now);
    st = s.state;
    if (first) s.lastSeen = lastActivity = now;
  }
  const char* r = reply(st);
  if (first) {
    if (st == State::Solved)
      LOG("I", "ble", "rd 0x%04x -> <%u bytes>", chrHandle, (unsigned)strlen(r));
    else
      LOG("I", "ble", "rd 0x%04x -> \"%s\"", chrHandle, r);
  }
  return os_mbuf_append(om, r, strlen(r)) == 0 ? 0 : BLE_ATT_ERR_INSUFFICIENT_RES;
}

static int onWrite(uint16_t conn, os_mbuf* om) {
  // Nothing is stored: the answer is checked and dropped.
  uint8_t buf[64];
  uint16_t n = 0;
  if (ble_hs_mbuf_to_flat(om, buf, sizeof buf, &n) != 0) return BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN;
  totalWrites++;
  std::string v(reinterpret_cast<char*>(buf), n), a = normalise(v);
  bool right = isName(a);
  int wrong = 0;
  {
    std::lock_guard<std::mutex> g(lock);
    uint32_t now = millis();
    Session& s = session(conn, now);
    s.lastSeen = lastActivity = now;
    if (right) {
      if (s.state != State::Solved) solves++;
      s.state = State::Solved;
    } else {
      s.state = State::Wrong;
      wrong = ++s.wrong;
    }
  }
  LOG("D", "ble", "wr 0x%04x len %u: %s", chrHandle, (unsigned)n, hex(buf, n).c_str());
  LOG("I", "ble", "wr 0x%04x <- \"%s\"", chrHandle, a.c_str());
  if (wrong >= MAX_WRONG) {
    LOG("W", "ble", "conn %u: %d bad writes, disconnecting", conn, wrong);
    server->disconnect(conn);
  }
  return 0;
}

static int access(uint16_t conn, uint16_t, ble_gatt_access_ctxt* ctxt, void*) {
  switch (ctxt->op) {
    case BLE_GATT_ACCESS_OP_READ_CHR: return onRead(conn, ctxt->om);
    case BLE_GATT_ACCESS_OP_WRITE_CHR: return onWrite(conn, ctxt->om);
    default: return BLE_ATT_ERR_UNLIKELY;
  }
}

// NimBLE keeps pointers to these for as long as the server runs.
static ble_gatt_chr_def chrs[2];
static ble_gatt_svc_def svcs[2];

// NimBLE-Arduino's server rebuilds the GATT table from its own service list when
// it starts, so start it first (no services of its own), then rebuild the table
// with ours. It only rebuilds again if services are added through it, and none are.
static bool registerGatt() {
  if (!server->start()) return false;
  chrs[0] = {};
  chrs[0].uuid = chrUuid.getBase();
  chrs[0].access_cb = access;
  chrs[0].flags = BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_WRITE;
  chrs[0].val_handle = &chrHandle;
  svcs[0] = {};
  svcs[0].type = BLE_GATT_SVC_TYPE_PRIMARY;
  svcs[0].uuid = svcUuid.getBase();
  svcs[0].characteristics = chrs;
  // start() leaves its register callback pointing at its own stack; don't let
  // our ble_gatts_start() call it.
  ble_hs_cfg.gatts_register_cb = nullptr;
  ble_hs_cfg.gatts_register_arg = nullptr;
  ble_gatts_reset();
  ble_svc_gap_init();
  ble_svc_gatt_init();
  return ble_gatts_count_cfg(svcs) == 0 && ble_gatts_add_svcs(svcs) == 0 && ble_gatts_start() == 0;
}

// "12s", "5m", "3h" (or "--" for never).
static void ago(char* out, size_t n, uint32_t ms, bool never) {
  uint32_t t = ms / 1000;
  if (never) snprintf(out, n, "--");
  else if (t < 60) snprintf(out, n, "%lus", (unsigned long)t);
  else if (t < 3600) snprintf(out, n, "%lum", (unsigned long)(t / 60));
  else snprintf(out, n, "%luh", (unsigned long)(t / 3600));
}

// 72x40 px, 5x7 font: 14 columns x 5 rows.
static void drawStatus(uint32_t now) {
  if (!oledFound || !oledOn) return;
  unsigned conns = server->getConnectedCount();
  bool adv = NimBLEDevice::getAdvertising()->isAdvertising();
  char line[20], t[8];

  oled.clearBuffer();
  oled.setFont(u8g2_font_5x7_tr);
  oled.drawStr(0, 7, DEVICE_NAME);
  oled.drawStr(50, 7, conns >= CONFIG_BT_NIMBLE_MAX_CONNECTIONS ? "FULL" : adv ? "ADV" : "OFF");
  snprintf(line, sizeof line, "conn %u/%d", conns, CONFIG_BT_NIMBLE_MAX_CONNECTIONS);
  oled.drawStr(0, 15, line);
  snprintf(line, sizeof line, "ok %lu wr %lu", (unsigned long)solves.load(), (unsigned long)totalWrites.load());
  oled.drawStr(0, 23, line);
  uint32_t last = lastActivity.load();
  ago(t, sizeof t, now - last, last == 0);  // setup() waits 300 ms, so 0 means never
  snprintf(line, sizeof line, "last %s", t);
  oled.drawStr(0, 31, line);
  uint32_t m = now / 60000;
  snprintf(line, sizeof line, "up %luh%02lum", (unsigned long)(m / 60), (unsigned long)(m % 60));
  oled.drawStr(0, 39, line);
  if ((now / 1000) % 2) oled.drawBox(70, 38, 2, 2);  // blinks once a second while alive
  oled.sendBuffer();
}

void setup() {
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);  // drop log lines rather than stall BLE callbacks if nobody reads USB
  delay(300);

  LOG("I", "app", "fw 0.3.1 (debug build, %s %s)", __DATE__, __TIME__);
  LOG("I", "app", "chip %s rev v%u.%u, %lu MB flash, %u MHz", ESP.getChipModel(), ESP.getChipRevision() / 100,
      ESP.getChipRevision() % 100, (unsigned long)(ESP.getFlashChipSize() >> 20), (unsigned)ESP.getCpuFreqMHz());
  LOG("D", "app", "heap free %lu, min %lu", (unsigned long)ESP.getFreeHeap(), (unsigned long)ESP.getMinFreeHeap());
  LOG("I", "app", "device name \"%s\"", DEVICE_NAME);

  pinMode(BOOT_BUTTON, INPUT_PULLUP);
  oled.begin();
  Wire.beginTransmission(0x3c);
  oledFound = Wire.endTransmission() == 0;
  if (oledFound)
    LOG("I", "app", "oled 72x40 at 0x3c");
  else
    LOG("W", "app", "oled not found at 0x3c");

  NimBLEDevice::init(DEVICE_NAME);
  NimBLEDevice::setPower(TX_POWER_DBM);
  LOG("I", "ble", "nimble host up, addr %s (public)", NimBLEDevice::getAddress().toString().c_str());
  LOG("D", "ble", "tx power %d dBm, max conns %d", NimBLEDevice::getPower(), CONFIG_BT_NIMBLE_MAX_CONNECTIONS);

  server = NimBLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());
  server->advertiseOnDisconnect(true);

  if (!registerGatt()) LOG("E", "ble", "gatt register failed");
  uint16_t svcHandle = 0;
  ble_gatts_find_svc(svcUuid.getBase(), &svcHandle);

  // Flags + service UUID + an 8-character name fill the 31-byte advertisement exactly.
  NimBLEAdvertisementData adv;
  adv.setFlags(BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP);
  adv.addServiceUUID(SERVICE_UUID);
  adv.setName(DEVICE_NAME);
  NimBLEAdvertising* a = NimBLEDevice::getAdvertising();
  a->setAdvertisementData(adv);
  a->enableScanResponse(false);

  const std::vector<uint8_t>& payload = adv.getPayload();
  LOG("D", "ble", "adv data (%u bytes): %s", (unsigned)payload.size(), hex(payload.data(), payload.size()).c_str());
  if (!NimBLEDevice::startAdvertising()) LOG("E", "ble", "adv start failed");

  LOG("D", "ble", "gatt svc %s handle 0x%04x", SERVICE_UUID, svcHandle);
  LOG("D", "ble", "gatt chr %s handle 0x%04x props rd|wr", CHAR_UUID, chrHandle);
  LOG("I", "ble", "adv start, svc %s", SERVICE_UUID);
}

void loop() {
  static uint32_t lastBeat = 0, lastTick = 0;
  static bool buttonWasDown = false;
  uint32_t now = millis();

  // BOOT button toggles the screen (polled every 50 ms, acts on press).
  bool down = digitalRead(BOOT_BUTTON) == LOW;
  if (down && !buttonWasDown && oledFound) {
    oledOn = !oledOn;
    oled.setPowerSave(!oledOn);
    LOG("D", "app", "oled %s", oledOn ? "on" : "off");
  }
  buttonWasDown = down;

  if (now - lastTick >= 1000) {
    lastTick = now;

    // Hang up on idle or overlong connections (only 3 fit at once).
    std::vector<std::pair<uint16_t, const char*>> stale;
    {
      std::lock_guard<std::mutex> g(lock);
      for (auto& [handle, s] : sessions) {
        if (now - s.lastSeen > IDLE_TIMEOUT_MS)
          stale.push_back({handle, "idle"});
        else if (now - s.started > MAX_SESSION_MS)
          stale.push_back({handle, "session limit"});
      }
    }
    for (auto& [h, why] : stale) {
      LOG("W", "ble", "conn %u %s, disconnecting", h, why);
      server->disconnect(h);
    }

    drawStatus(now);
  }

  if (now - lastBeat >= 60000) {
    lastBeat = now;
    LOG("D", "app", "heap free %lu, min %lu, conns %u", (unsigned long)ESP.getFreeHeap(),
        (unsigned long)ESP.getMinFreeHeap(), server->getConnectedCount());
  }
  delay(50);
}
