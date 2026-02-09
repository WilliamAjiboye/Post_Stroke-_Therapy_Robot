<h1 align="center">NeuroRehab-AI 🧠🤖</h1>
<h3 align="center">Adaptive Bio-Robotic Recovery for Post-Stroke Hemiparesis</h3>

<p align="center">
  <img src="https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54" />
  <img src="https://img.shields.io/badge/flask-%23000.svg?style=for-the-badge&logo=flask&logoColor=white" />
  <img src="https://img.shields.io/badge/-Arduino-00979D?style=for-the-badge&logo=Arduino&logoColor=white" />
</p>

<hr/>

<h2>📌 Overview</h2>
<p>
<strong>NeuroRehab-AI</strong> is an intelligent post-stroke rehabilitation framework that bridges
Biomedical Engineering, Robotics, and Human-Computer Interaction.
By integrating real-time <strong>Electromyography (EMG)</strong> and
<strong>Electrocardiography (ECG)</strong> data, the system transforms a robotic orthosis
into an adaptive recovery assistant that responds dynamically to a patient’s
physiological state.
</p>

<hr/>

<h2>🌟 Vision &amp; Impact</h2>
<ul>
  <li><strong>Closing the Control Loop:</strong> Bio-feedback driven switching between Passive and Active-Assisted therapy.</li>
  <li><strong>Clinical Transparency:</strong> Real-time dashboard for cardiovascular stress monitoring.</li>
  <li><strong>Personalized Progression:</strong> Adaptive training algorithm that evolves session-by-session.</li>
</ul>

<hr/>

<h2>🚀 Technical Highlights</h2>

<h3>⚡ Multi-Threaded Data Pipeline</h3>
<ul>
  <li><strong>Background Thread:</strong> Handles Bluetooth serial communication without UI blocking.</li>
  <li><strong>Main Thread:</strong> Runs the Flask WSGI server with sub-500 ms frontend updates.</li>
</ul>

<h3>📊 Heuristic Adaptation Algorithm</h3>
<p><strong>Bio-Assisted Mode:</strong></p>
<pre><code>EMG &gt; 300 mV</code></pre>

<p><strong>Heuristic Scaling Rule:</strong></p>
<pre><code>AvgHR &lt; 90 BPM → Max Angle = 120°</code></pre>

<hr/>

<h3>🛡️ Safety-First Architecture</h3>
<ul>
  <li><strong>Tachycardia Prevention:</strong> System-wide Safety Hold at &gt;120 BPM.</li>
  <li><strong>Fail-Safe Monitoring:</strong> Automatic low-intensity Safe State on Bluetooth loss.</li>
</ul>

<hr/>

<h2>🏗️ System Architecture</h2>

<table border="1" cellpadding="6" cellspacing="0">
  <tr>
    <th>Layer</th>
    <th>Technology</th>
    <th>Function</th>
  </tr>
  <tr>
    <td>Edge Hardware</td>
    <td>Arduino + HC-05</td>
    <td>Bio-signal sampling &amp; servo control</td>
  </tr>
  <tr>
    <td>Communication</td>
    <td>Serial over Bluetooth</td>
    <td>Structured CSV transmission</td>
  </tr>
  <tr>
    <td>Business Logic</td>
    <td>Python (OOP)</td>
    <td>Adaptive training &amp; profiling</td>
  </tr>
  <tr>
    <td>Data Persistence</td>
    <td>CSV / File System</td>
    <td>Session logging</td>
  </tr>
  <tr>
    <td>UI / UX</td>
    <td>Flask + Tailwind CSS</td>
    <td>Real-time therapist dashboard</td>
  </tr>
</table>

<hr/>

<h2>📁 Project Structure</h2>
<pre><code>
rehab_robot/
├── modules/            # Core algorithms
├── utils/              # CSV logging utilities
├── web/                # Web interface
│   ├── static/         # CSS & client logic
│   ├── templates/      # Dashboard UI
│   ├── state.py        # Shared state
│   └── reader.py       # Bluetooth reader
├── run.py              # Entry point
└── firmware/           # Arduino C++ code
</code></pre>

<hr/>

<h2>🛠️ Installation &amp; Deployment</h2>

<h3>1️⃣ Environment Setup</h3>
<pre><code>
git clone https://github.com/yourusername/rehab-robot.git
cd rehab-robot
python -m venv .venv
source .venv/bin/activate      # macOS/Linux
.venv\Scripts\activate         # Windows
pip install flask pyserial
</code></pre>

<h3>2️⃣ Hardware Configuration</h3>
<ul>
  <li>Flash <code>firmware/rehab_robot.ino</code> to Arduino</li>
  <li>Identify serial port</li>
  <li>Update PORT in <code>run.py</code></li>
</ul>

<h3>3️⃣ Run the System</h3>
<pre><code>python run.py</code></pre>
<p>Dashboard: <strong>http://127.0.0.1:5000</strong></p>

<hr/>

<h2>👨‍💻 Author</h2>
<p>
<strong>Ajiboye William</strong><br/>
Mechatronics Engineering Student<br/>
<a href="https://www.linkedin.com/in/ajiboye-william-526533282">LinkedIn</a><br/>
Email: ajiboyewilliam36@gmail.com
</p>

<hr/>

<h2>⚠️ Disclaimer</h2>
<p>
This project is a research prototype for academic purposes only and is not a
certified medical device.
</p>

<h2>📝 Notes</h2>
<p>
Comment out test logic in <code>reader.py</code> and <code>run.py</code> when connecting real hardware.
</p>
