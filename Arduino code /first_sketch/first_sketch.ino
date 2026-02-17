#include <HardwareSerial.h>
#include <ESP32Servo.h>

// --- CONFIGURATION ---
// HC-05: Connect TX to GPIO 16 (RX2), RX to GPIO 17 (TX2)
// Use a voltage divider on TX2 -> HC-05 RX (HC-05 is 3.3V logic tolerant but double-check your module)
HardwareSerial bluetooth(2); // UART2

Servo elbowServo;

// Pins
const int EMG_PIN   = 34; // ADC1_CH6 - input only, good for analog
const int ECG_PIN   = 35; // ADC1_CH7 - input only, good for analog
const int SERVO_PIN = 18; // PWM capable GPIO

// Constants
// NOTE: ESP32 ADC is 12-bit (0-4095) vs Arduino's 10-bit (0-1023)
// Original thresholds scaled by factor of ~4
const int EMG_THRESHOLD = 1200; // ~300 on Arduino (adjust per patient strength)
const int HR_MAX_LIMIT  = 120;  // Safety BPM limit
const int ECG_THRESHOLD = 2800; // ~700 on Arduino (R-peak detection threshold)

// Variables for Heart Rate
unsigned long lastPeakTime = 0;
int heartRate = 75;

// Variables for Motion
int currentAngle = 0;
int targetAngle  = 0;
unsigned long lastMoveTime = 0;
bool safetyHalt = false;

void setup() {
  Serial.begin(115200);              // USB Serial for debugging (ESP32 typically uses 115200)
  bluetooth.begin(9600, SERIAL_8N1, 16, 17); // HC-05: RX=GPIO16, TX=GPIO17

  // Allocate a PWM timer for the servo (ESP32Servo requirement)
  ESP32PWM::allocateTimer(0);
  elbowServo.setPeriodHertz(50);     // Standard 50Hz servo signal
  elbowServo.attach(SERVO_PIN, 500, 2400); // Min/max pulse width in µs
  elbowServo.write(0);               // Initialize to neutral 0 degrees

  Serial.println("Rehab Robot Initialized...");
}

void loop() {
  // 1. READ SENSORS
  int emgValue = analogRead(EMG_PIN);
  int ecgValue = analogRead(ECG_PIN);

  // 2. CALCULATE HEART RATE (Peak Detection)
  if (ecgValue > ECG_THRESHOLD && (millis() - lastPeakTime > 450)) {
    unsigned long timeBetweenPeaks = millis() - lastPeakTime;
    heartRate = 60000 / timeBetweenPeaks; // Convert ms to BPM
    lastPeakTime = millis();
  }

  // 3. SAFETY CHECK (Supervisory Logic)
  safetyHalt = (heartRate > HR_MAX_LIMIT);

  // 4. CONTROL LOGIC (Modes)
  if (safetyHalt) {
    // Mode: Safety Hold - stay at current position
  }
  else if (emgValue > EMG_THRESHOLD) {
    // Mode: Active-Assisted - robot assists to 90 degrees
    targetAngle = 90;
  }
  else {
    // Mode: Passive - gently cycle between 0 and 60 degrees
    if (millis() - lastMoveTime > 3000) {
      targetAngle = (targetAngle == 0) ? 60 : 0;
      lastMoveTime = millis();
    }
  }

  // Smooth Servo Movement (prevents jerky motion)
  if (currentAngle < targetAngle) currentAngle++;
  if (currentAngle > targetAngle) currentAngle--;
  elbowServo.write(currentAngle);

  // 5. DATA PACKAGING & TRANSMISSION ("EMG,HR,ANGLE\n")
  bluetooth.print(emgValue);
  bluetooth.print(",");
  bluetooth.print(heartRate);
  bluetooth.print(",");
  bluetooth.println(currentAngle);

  // USB Serial Debugging
  Serial.print("BT Data: ");
  Serial.print(emgValue);  Serial.print(",");
  Serial.print(heartRate); Serial.print(",");
  Serial.println(currentAngle);

  delay(50);
}