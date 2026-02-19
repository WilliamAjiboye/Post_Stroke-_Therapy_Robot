// =============================================================================
// rehab_robot_esp32.ino — ESP32 Firmware
// =============================================================================
// WHAT THIS DOES:
//   1. Reads EMG (muscle activity) and ECG (heart signal) from analog pins
//   2. Calculates heart rate by detecting R-peaks in the ECG waveform
//   3. Decides operating mode: Safety Hold / Active-Assisted / Passive
//   4. Moves the servo accordingly with smooth interpolation
//   5. Streams "EMG,HR,ANGLE\n" over Bluetooth (HC-05) to the Python dashboard
//   6. Listens for commands from Python: "HALT\n", "SET_MAX:90\n"
//
// WIRING:
//   EMG sensor OUT → GPIO 34
//   ECG sensor OUT → GPIO 35
//   Servo signal   → GPIO 18
//   HC-05 TX       → GPIO 16 (ESP32 RX2)
//   HC-05 RX       → GPIO 17 (ESP32 TX2) [use voltage divider if HC-05 is 5V]
// =============================================================================

#include <HardwareSerial.h>
#include <ESP32Servo.h>

// --- BLUETOOTH SERIAL (UART2) ---
HardwareSerial bluetooth(2);

// --- SERVO ---
Servo elbowServo;

// --- PIN DEFINITIONS ---
const int EMG_PIN   = 34;
const int ECG_PIN   = 35;
const int SERVO_PIN = 18;

// --- THRESHOLDS (match config.py on Python side) ---
// ESP32 ADC is 12-bit (0–4095). Arduino equivalents are ~4x smaller.
const int EMG_ACTIVE_THRESHOLD = 1200;   // Active-Assisted mode trigger
const int ECG_PEAK_THRESHOLD   = 2800;   // R-peak detection
const int HR_MAX_LIMIT         = 120;    // Safety BPM limit

// --- HEART RATE ---
unsigned long lastPeakTime  = 0;
unsigned long peakInterval  = 800;       // ms between peaks, initialised to 75 BPM
int heartRate               = 75;        // BPM, starts at a safe default
const unsigned long MIN_PEAK_INTERVAL = 400;  // caps HR at 150 BPM max (physiological guard)

// --- MOTION ---
int currentAngle      = 0;
int targetAngle       = 0;
int commandedMaxAngle = 90;       // Can be overridden by Python via Bluetooth command
unsigned long lastMoveTime = 0;
bool safetyHalt       = false;
bool sessionEnabled   = false;

// --- WATCHDOG ---
// If no valid sensor data for WATCHDOG_MS, halt the servo
unsigned long lastValidRead  = 0;
const unsigned long WATCHDOG_MS = 5000;

// --- TRANSMISSION TIMING ---
// ESP32 loop is fast. We only send data every SEND_INTERVAL_MS.
unsigned long lastSendTime = 0;
const unsigned long SEND_INTERVAL_MS = 50;   // 20 Hz → matches Python's expectations


// =============================================================================
// SETUP
// =============================================================================
void setup() {
    Serial.begin(115200);
    bluetooth.begin(9600, SERIAL_8N1, 16, 17);

    ESP32PWM::allocateTimer(0);
    elbowServo.setPeriodHertz(50);
    elbowServo.attach(SERVO_PIN, 500, 2400);
    elbowServo.write(0);

    lastValidRead = millis();
    Serial.println("[BOOT] Rehab Robot ESP32 Ready");
}


// =============================================================================
// MAIN LOOP
// =============================================================================
void loop() {

    // -------------------------------------------------------------------------
    // 1. RECEIVE COMMANDS FROM PYTHON (non-blocking)
    // -------------------------------------------------------------------------
    // Python can send: "HALT\n" or "SET_MAX:90\n"
    // This lets the Python dashboard push safety commands down to the ESP32
    if (bluetooth.available()) {
        String cmd = bluetooth.readStringUntil('\n');
        cmd.trim();

        if (cmd == "HALT" || cmd == "STOP_SESSION" || cmd.startsWith("SESSION_STOP:")) {
            sessionEnabled = false;
            safetyHalt = true;
            Serial.println("[CMD] Remote HALT received");
        }
        else if (cmd == "RESUME" || cmd == "START_SESSION" || cmd.startsWith("SESSION_START:")) {
            sessionEnabled = true;
            safetyHalt = false;
            Serial.println("[CMD] Remote RESUME received");
        }
        else if (cmd.startsWith("SET_MAX:")) {
            int val = cmd.substring(8).toInt();
            if (val >= 0 && val <= 120) {
                commandedMaxAngle = val;
                Serial.print("[CMD] Max angle set to: ");
                Serial.println(commandedMaxAngle);
            }
        }
    }

    // -------------------------------------------------------------------------
    // 2. READ SENSORS
    // -------------------------------------------------------------------------
    int emgValue = analogRead(EMG_PIN);
    int ecgValue = analogRead(ECG_PIN);

    // Basic sanity check: ADC should never read exactly 0 or 4095 for bio signals
    // (those values usually indicate a disconnected electrode)
    bool sensorsOk = (emgValue > 10 && emgValue < 4085 &&
                      ecgValue > 10 && ecgValue < 4085);

    if (sensorsOk) {
        lastValidRead = millis();
    }

    // -------------------------------------------------------------------------
    // 3. HEART RATE — R-PEAK DETECTION
    // -------------------------------------------------------------------------
    // We look for the rising edge of the R-peak (the tall spike in ECG).
    // The MIN_PEAK_INTERVAL guard prevents noise from being counted as a peak.
    unsigned long now = millis();

    if (ecgValue > ECG_PEAK_THRESHOLD && (now - lastPeakTime > MIN_PEAK_INTERVAL)) {
        peakInterval = now - lastPeakTime;

        // Sanity clamp: intervals outside 300–2000ms are physiologically implausible
        if (peakInterval >= 300 && peakInterval <= 2000) {
            heartRate = 60000 / peakInterval;   // Convert ms interval to BPM
        }
        lastPeakTime = now;
    }

    // Stale HR guard: if no peak detected for 3 seconds, we've lost the ECG signal
    if ((now - lastPeakTime) > 3000) {
        heartRate = 0;  // 0 tells Python the signal is lost
    }

    // -------------------------------------------------------------------------
    // 4. SAFETY CHECKS
    // -------------------------------------------------------------------------
    bool hardwareFault = (now - lastValidRead > WATCHDOG_MS);

    if (hardwareFault) {
        safetyHalt = true;
        Serial.println("[WATCHDOG] Sensor timeout — halting servo");
    }

    if (!sessionEnabled) {
        safetyHalt = true;
    } else {
        if (heartRate > HR_MAX_LIMIT && heartRate != 0) {
            safetyHalt = true;
        } else if (heartRate <= HR_MAX_LIMIT && heartRate != 0 && !hardwareFault) {
            // Only auto-resume if HR is back in range AND sensors are working
            safetyHalt = false;
        }
    }

    // -------------------------------------------------------------------------
    // 5. CONTROL LOGIC — Decide Target Angle
    // -------------------------------------------------------------------------
    if (safetyHalt) {
        // Safety Hold: freeze at current position (don't move toward any target)
        targetAngle = currentAngle;
    }
    else if (emgValue > EMG_ACTIVE_THRESHOLD) {
        // Active-Assisted: patient is trying to move → help them to max angle
        targetAngle = commandedMaxAngle;    // Python can lower this per patient
    }
    else {
        // Passive: gently cycle between 0° and 60° on a 3-second timer
        if (now - lastMoveTime > 3000) {
            targetAngle = (targetAngle == 0) ? 60 : 0;
            lastMoveTime = now;
        }
        // Also respect commanded max in passive mode
        targetAngle = min(targetAngle, commandedMaxAngle);
    }

    // -------------------------------------------------------------------------
    // 6. SMOOTH SERVO MOVEMENT (1° per loop iteration)
    // -------------------------------------------------------------------------
    if (currentAngle < targetAngle) currentAngle++;
    if (currentAngle > targetAngle) currentAngle--;
    elbowServo.write(currentAngle);

    // -------------------------------------------------------------------------
    // 7. TRANSMIT DATA (rate-limited to SEND_INTERVAL_MS)
    // -------------------------------------------------------------------------
    if (now - lastSendTime >= SEND_INTERVAL_MS) {
        // Format: "EMG,HR,ANGLE\n"
        // Python splits on comma, expects exactly 3 integers
        bluetooth.print(emgValue);
        bluetooth.print(",");
        bluetooth.print(heartRate);
        bluetooth.print(",");
        bluetooth.println(currentAngle);

        // Mirror to USB serial for debugging
        Serial.print("BT: ");
        Serial.print(emgValue);  Serial.print(",");
        Serial.print(heartRate); Serial.print(",");
        Serial.println(currentAngle);

        lastSendTime = now;
    }

    // No delay() — the loop runs as fast as possible and timing is handled
    // by SEND_INTERVAL_MS above. This keeps sensor reads responsive.
}
