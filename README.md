# Face Detection Attendance System (Production-Ready)

A high-performance, real-time face recognition attendance system optimized with **MediaPipe** and **Deep Learning**. This system is designed to be fast, accurate, and integrates directly with a master Excel sheet for professional record-keeping.

## 🚀 Key Features

- **Blazing Fast Detection:** Powered by **MediaPipe Face Mesh**, providing sub-millisecond detection and tracking even on low-end CPUs.
- **Deep Learning Accuracy:** Uses **dlib-based 128-d face encodings** with Euclidean distance matching for industry-standard recognition accuracy.
- **Liveness Detection:** Integrated **Blink Detection** (Eye Aspect Ratio) to prevent spoofing using photos.
- **Excel-Only Storage:** No redundant CSV files. All data is managed directly within `ATTENDANCE(PREVIOUS SEM).xlsx`.
- **Smart Sheet Formatting:** 
    - Automatic date column insertion before the "TOTAL" column.
    - Automatic S.No increment during registration.
    - Real-time recalculation of total attendance count for every student.
- **Dual Interface:** Choose between a modern **Flask Web Dashboard** or a lightweight **CLI Main Menu**.

---

## 🛠️ Installation & Setup Guide

Follow these steps to set up the system on your local machine starting from scratch.

### 1. Install Python
If you don't have Python installed:
- Download the latest version of **Python 3.10+** from [python.org](https://www.python.org/downloads/).
- **Important:** During installation, check the box that says **"Add Python to PATH"**.
- Download the latest version of **git** from [git](https://git-scm.com/install/). 

### 2. Clone the Repository
Open your terminal (PowerShell, CMD, or Bash) and run:
```bash
git clone git@github.com:Ro706/Attendance-project.git
cd Face-Detection-Attendance-System
```

### 3. Create a Virtual Environment (Recommended)
This keeps the project dependencies isolated from your system:
```powershell
# Windows
python -m venv venv
.\venv\Scripts\activate

# Linux/macOS
python3 -m venv venv
source venv/bin/activate
```

### 4. Install Dependencies
Install all required libraries using the provided requirements file:
```bash
pip install -r requirements.txt
```
*Note: This includes OpenCV, MediaPipe, dlib (via face_recognition), Flask, and OpenPyXL.*

---

## 🖥️ How to Run

### Option A: Web Interface (Dashboard)
The web interface is best for daily attendance and visual tracking.
```bash
python app.py
```
- Open your browser and go to: `http://localhost:5000`
- **To Register:** Navigate to the "Register" page and follow the 3-angle capture instructions.
- **To Mark Attendance:** Stay on the home page. Look at the camera and **blink** to confirm your presence.

### Option B: CLI Interface (Management)
Best for quick configuration and manual training.
```bash
python main.py
```
- Use the menu options to add employees, train the model, or start the recognition system.

---

## 📊 Excel Sheet Structure
The system expects and maintains the following format in `ATTENDANCE(PREVIOUS SEM).xlsx`:
- **Row 4:** Date headers in `DD-MM-YYYY` format.
- **Row 5:** Primary headers like `S.NO`, `NAME`, and `TOTAL`.
- **Row 6+:** Student data and attendance marks ("P").

The system automatically ensures that any new date column is inserted **before** the "TOTAL" column, so the summary always stays at the end.

---

## 📝 License
This project is licensed under the MIT License - see the LICENSE file for details.
