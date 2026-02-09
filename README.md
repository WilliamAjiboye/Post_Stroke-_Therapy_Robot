NeuroRehab-AI 🧠🤖

Adaptive Bio-Robotic Recovery for Post-Stroke Hemiparesis
![alt text](https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)

![alt text](https://img.shields.io/badge/flask-%23000.svg?style=for-the-badge&logo=flask&logoColor=white)

![alt text](https://img.shields.io/badge/-Arduino-00979D?style=for-the-badge&logo=Arduino&logoColor=white)

![alt text](https://img.shields.io/badge/tailwindcss-%2338B2AC.svg?style=for-the-badge&logo=tailwind-css&logoColor=white)

![alt text](https://img.shields.io/badge/License-MIT-yellow.svg)

NeuroRehab-AI is a state-of-the-art rehabilitation framework that bridges the gap between Bio-Medical Engineering and Human-Computer Interaction. By integrating real-time Electromyography (EMG) and Electrocardiography (ECG) data, the system transforms a standard robotic orthosis into an intelligent recovery partner that adapts to a patient's physiological limits in real-time.

🌟 Vision & Impact
Stroke recovery often lacks personalization. This project solves that by:

Closing the Loop: Using bio-feedback to switch between Passive and Active-Assisted therapy.

Clinical Transparency: Providing therapists with a high-fidelity dashboard to monitor cardiovascular stress.

Personalized Progression: Implementing an "Adaptive Training" algorithm that builds a patient's profile session-by-session.

🚀 Technical Highlights

⚡ Multi-threaded Data Pipeline
To maintain a medical-grade 99.9% uptime for data monitoring, the system utilizes a Concurrent Execution Model:

Background Thread: Manages the high-frequency Bluetooth Serial stack, preventing UI "blocking" during data spikes.

Main Thread: Powers the Flask WSGI server, delivering sub-500ms latency updates to the frontend via the Fetch API.

📊 Heuristic Adaptation Algorithm
The system moves beyond static exercises. It utilizes a Physiological Stress Index (PSI) to calculate the next session's difficulty:

Bio-Assisted Mode: Triggered at 
E
M
G
>
300
m
V
EMG>300mV
.

Heuristic Scaling: If 
A
v
g
H
R
<
90
B
P
M
AvgHR<90BPM
 for the session, the system automatically scales the Max Angle to 120° for the next session to push recovery.

🛡️ Safety-First Architecture
Tachycardia Prevention: Instant system-wide "Safety Hold" triggered at 120+ BPM.

Fail-Safe Monitoring: If Bluetooth connection drops, the robot defaults to a low-intensity "Safe State."

🏗️ System Architecture
Layer	Technology	Function
Edge Hardware	Arduino Uno + HC-05	Sampling 10-bit Bio-signals & Servo control.
Communication	Serial over Bluetooth	Structured CSV packet transmission.
Business Logic	Python (OOP)	Adaptive intensity calculation and profile management.
Data Persistence	CSV / File System	Automated logging for clinical review.
UI/UX	Flask + Tailwind CSS	Real-time monitoring dashboard for therapists.
📁 Project Structure
code
Bash
rehab_robot/
├── modules/            # Core Algorithms (Adaptation & Profiling)
├── utils/              # System Utilities (Automated CSV Logging)
├── web/                # Presentation Layer
│   ├── static/         # Optimized CSS & Client-side logic
│   ├── templates/      # Medical-grade Dashboard UI
│   ├── state.py        # Shared thread-safe state
│   └── reader.py       # Asynchronous Bluetooth service
├── run.py              # System entry point
└── firmware/           # C++ Embedded logic for the MCU


🛠️ Installation & Rapid Deployment

1. Environment Setup
    # Clone the repository
    git clone https://github.com/yourusername/rehab-robot.git
    cd rehab-robot
    
    # Create and activate virtual environment
    python -m venv .venv
    source .venv/bin/activate  # Mac/Linux
    .venv\Scripts\activate     # Windows
    
    # Install dependencies
    pip install flask pyserial

2. Hardware Configuration
Flash the firmware/rehab_robot.ino to your Arduino.

Identify your serial port (ls /dev/cu.* on Mac or check Device Manager on Windows).

Update the PORT in run.py.

3. Execution
    python run.py

View the dashboard at: http://127.0.0.1:5000

👨‍💻 Author
Ajiboye William
Mechatronics Engineering Student 
[Ajiboye William](www.linkedin.com/in/ajiboye-william-526533282)| Portfolio | ajiboyewilliam36@gmail.com

Disclaimer: This project is a prototype for research purposes.

NOTE: Comment out test logic in bluetooth reader and run.py when connecting hardware and uncomment blocks above.