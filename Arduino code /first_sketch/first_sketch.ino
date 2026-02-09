#include <SoftwareSerial.h>
#include <Servo.h>

// --- CONFIGURATION ---
// HC-05: Connect TX to Pin 10, RX to Pin 11
SoftwareSerial bluetooth(10, 11); 

Servo elbowServo;

// Pins
const int EMG_PIN = A0;
const int ECG_PIN = A1;
const int SERVO_PIN = 9;

// Constants
const int EMG_THRESHOLD = 300; // Adjust based on patient strength
const int HR_MAX_LIMIT = 120;  // Safety limit
const int ECG_THRESHOLD = 700; // Peak detection threshold (for R-peak)

// Variables for Heart Rate
unsigned long lastPeakTime = 0;
int heartRate = 75; 

// Variables for Motion
int currentAngle = 0;
int targetAngle = 0;
unsigned long lastMoveTime = 0;
bool safetyHalt = false;

void setup() {
  Serial.begin(9600);        // For PC USB Debugging
  bluetooth.begin(9600);     // For Python Bluetooth Monitor
  
  elbowServo.attach(SERVO_PIN);
  elbowServo.write(0);       // Initialize to neutral 0 degrees
  
  Serial.println("Rehab Robot Initialized...");
}

void loop() {
  // 1. READ SENSORS
  int emgValue = analogRead(EMG_PIN);
  int ecgValue = analogRead(ECG_PIN);

  // 2. CALCULATE HEART RATE (Peak Detection)
  // Check if ECG signal crosses threshold and if enough time has passed (debounce)
  if (ecgValue > ECG_THRESHOLD && (millis() - lastPeakTime > 450)) {
    unsigned long timeBetweenPeaks = millis() - lastPeakTime;
    heartRate = 60000 / timeBetweenPeaks; // Convert ms to BPM
    lastPeakTime = millis();
  }

  // 3. SAFETY CHECK (Supervisory Logic)
  if (heartRate > HR_MAX_LIMIT) {
    safetyHalt = true;
  } else {
    safetyHalt = false;
  }

  // 4. CONTROL LOGIC (Modes)
  if (safetyHalt) {
    // Mode: Safety Hold
    // Stay at current position for patient safety
  } 
  else if (emgValue > EMG_THRESHOLD) {
    // Mode: Active-Assisted
    // If patient tries to move, the robot assists to 90 degrees
    targetAngle = 90;
  } 
  else {
    // Mode: Passive
    // Gently cycle between 0 and 60 degrees if no muscle activity
    if (millis() - lastMoveTime > 3000) { 
        targetAngle = (targetAngle == 0) ? 60 : 0;
        lastMoveTime = millis();
    }
  }

  // Smooth Servo Movement (prevents jerky motions)
  if (currentAngle < targetAngle) currentAngle++;
  if (currentAngle > targetAngle) currentAngle--;
  elbowServo.write(currentAngle);

  // 5. DATA PACKAGING & TRANSMISSION
  // This sends "EMG,HR,ANGLE" followed by a Newline (\n)
  bluetooth.print(emgValue);
  bluetooth.print(",");
  bluetooth.print(heartRate);
  bluetooth.print(",");
  bluetooth.println(currentAngle); 

  // Optional: Debugging to Serial Monitor
  Serial.print("BT Data: ");
  Serial.print(emgValue); Serial.print(",");
  Serial.print(heartRate); Serial.print(",");
  Serial.println(currentAngle);

  delay(50); // Small delay for stability
}