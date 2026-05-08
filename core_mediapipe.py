"""
Core MediaPipe logic for Face Recognition Attendance System.
Exclusively uses Excel for persistence.
"""

import cv2
import mediapipe as mp
import numpy as np
import os, csv, json, time
import face_recognition
import openpyxl
from datetime import datetime, date

# ─── MediaPipe setup ──────────────────────────────────────────────────────────
mp_face_detection = mp.solutions.face_detection
mp_face_mesh      = mp.solutions.face_mesh
mp_drawing        = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

# ─── Config ───────────────────────────────────────────────────────────────────
STUDENTS_FILE        = "students.json"
EXCEL_FILE           = "ATTENDANCE(PREVIOUS SEM).xlsx"
CONFIDENCE_THRESHOLD = 0.6  # Euclidean distance threshold (lower is better, 0.6 is default for face_recognition)
COOLDOWN_SECONDS     = 5
IDENTIFY_EVERY_N     = 5
EAR_THRESHOLD        = 0.22 # Increased for better sensitivity with MediaPipe

# ─── Persistent FaceMesh ──────────────────────────────────────────────────────
_face_mesh = None

def get_face_mesh():
    global _face_mesh
    if _face_mesh is not None:
        try:
            if _face_mesh._graph is None: _face_mesh = None
        except AttributeError: _face_mesh = None
            
    if _face_mesh is None:
        _face_mesh = mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=5,
            refine_landmarks=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
    return _face_mesh

# ─── Student DB ───────────────────────────────────────────────────────────────
def load_students():
    if os.path.exists(STUDENTS_FILE):
        with open(STUDENTS_FILE, "r") as f:
            try: return json.load(f)
            except: return {}
    return {}

def save_students(students):
    with open(STUDENTS_FILE, "w") as f:
        json.dump(students, f, indent=2)

# ─── Attendance Excel Logic ───────────────────────────────────────────────────
def mark_attendance(student_id, name):
    return mark_attendance_excel(name)

def mark_attendance_excel(name):
    if not os.path.exists(EXCEL_FILE):
        print(f"[ERROR] Excel file {EXCEL_FILE} not found.")
        return False
    
    try:
        wb = openpyxl.load_workbook(EXCEL_FILE)
        sheet = wb.active
        today = date.today()
        today_str = today.strftime("%d-%m-%Y")
        
        # ─── 1. Identify Columns ─────────────────────────────────────────────
        date_col = -1
        total_col = -1
        last_date_col = 2
        
        # We scan up to 500 columns to find everything
        for c in range(3, 500):
            val4 = sheet.cell(row=4, column=c).value
            val5 = sheet.cell(row=5, column=c).value
            
            # Check for TOTAL
            is_total = False
            if (val4 and isinstance(val4, str) and "TOTAL" in val4.upper()) or \
               (val5 and isinstance(val5, str) and "TOTAL" in val5.upper()):
                total_col = c
                is_total = True
            
            # Check for Date (if not Total)
            if not is_total and val4:
                val_date = None
                if isinstance(val4, datetime): val_date = val4.date()
                elif isinstance(val4, date): val_date = val4
                elif isinstance(val4, str):
                    for fmt in ["%d-%m-%Y", "%Y-%m-%d", "%d-%b-%Y"]:
                        try:
                            val_date = datetime.strptime(val4.strip(), fmt).date()
                            break
                        except: continue
                
                if val_date == today:
                    date_col = c
                
                last_date_col = c
            
            # If we hit a completely empty column (no val4, val5) and we haven't found Total,
            # we might have reached the end of the used area.
            if not val4 and not val5 and total_col == -1 and c > last_date_col + 5:
                break

        # ─── 2. Ensure Date Column Exists ────────────────────────────────────
        if date_col == -1:
            if total_col != -1:
                # Insert today before TOTAL
                date_col = total_col
                sheet.insert_cols(total_col)
                total_col += 1 # Shifted right
            else:
                # No TOTAL found, append after last date
                date_col = last_date_col + 1
            
            sheet.cell(row=4, column=date_col).value = today_str

        # ─── 3. Find Student and Mark Attendance ──────────────────────────────
        student_row = -1
        for r in range(6, sheet.max_row + 1):
            s_name = sheet.cell(row=r, column=2).value
            if s_name and str(s_name).strip().upper() == name.strip().upper():
                student_row = r
                break
        
        if student_row != -1:
            # Mark Present
            sheet.cell(row=student_row, column=date_col).value = "P"
            
            # ─── 4. Recalculate TOTAL (Always after all dates) ────────────────
            # If TOTAL column doesn't exist, we might want to create one at the end
            if total_col == -1:
                total_col = date_col + 1
                sheet.cell(row=5, column=total_col).value = "TOTAL"
            
            # Sum all "P" in the range [3, total_col - 1]
            count = 0
            for c in range(3, total_col):
                if sheet.cell(row=student_row, column=c).value == "P":
                    count += 1
            sheet.cell(row=student_row, column=total_col).value = count
                
            wb.save(EXCEL_FILE)
            print(f"[INFO] Excel updated: {name} marked P, Total recalculated in Col {total_col}.")
            return True
        return False
    except Exception as e:
        print(f"Error updating Excel: {e}")
        return False

def add_student_to_excel(name):
    if not os.path.exists(EXCEL_FILE): return False
    try:
        wb = openpyxl.load_workbook(EXCEL_FILE)
        sheet = wb.active
        for r in range(6, sheet.max_row + 1):
            s_name = sheet.cell(row=r, column=2).value
            if s_name and str(s_name).strip().upper() == name.strip().upper(): return True
        
        new_row = -1
        last_sno = 0
        for r in range(6, 1000):
            sno_val = sheet.cell(row=r, column=1).value
            name_val = sheet.cell(row=r, column=2).value
            if sno_val and isinstance(sno_val, (int, float)): last_sno = int(sno_val)
            if (name_val is None or str(name_val).strip() == "") and \
               (sno_val is None or str(sno_val).strip() == ""):
                new_row = r
                break
        
        if new_row != -1:
            sheet.cell(row=new_row, column=1).value = last_sno + 1
            sheet.cell(row=new_row, column=2).value = name.strip().upper()
            wb.save(EXCEL_FILE)
            return True
        return False
    except Exception as e:
        print(f"Error adding student: {e}")
        return False

def get_today_attendance():
    if not os.path.exists(EXCEL_FILE): return []
    try:
        wb = openpyxl.load_workbook(EXCEL_FILE, data_only=True)
        sheet = wb.active
        today = date.today()
        date_col = -1
        for c in range(3, 500):
            val = sheet.cell(row=4, column=c).value
            if val is None: break
            val_date = None
            if isinstance(val, datetime): val_date = val.date()
            elif isinstance(val, date): val_date = val
            elif isinstance(val, str):
                for fmt in ["%d-%m-%Y", "%Y-%m-%d", "%d-%b-%Y"]:
                    try:
                        val_date = datetime.strptime(val.strip(), fmt).date()
                        break
                    except: continue
            if val_date == today:
                date_col = c
                break
        if date_col == -1: return []
        records = []
        for r in range(6, sheet.max_row + 1):
            if sheet.cell(row=r, column=date_col).value == "P":
                name = sheet.cell(row=r, column=2).value
                records.append({"Name": name, "Time": "Present", "Student ID": ""})
        return records
    except: return []

def clear_today_attendance():
    if not os.path.exists(EXCEL_FILE): return False
    try:
        wb = openpyxl.load_workbook(EXCEL_FILE)
        sheet = wb.active
        today = date.today()
        date_col = -1
        for c in range(3, 500):
            val = sheet.cell(row=4, column=c).value
            if val is None: break
            val_date = None
            if isinstance(val, datetime): val_date = val.date()
            elif isinstance(val, date): val_date = val
            elif isinstance(val, str):
                for fmt in ["%d-%m-%Y", "%Y-%m-%d", "%d-%b-%Y"]:
                    try:
                        val_date = datetime.strptime(val.strip(), fmt).date()
                        break
                    except: continue
            if val_date == today:
                date_col = c
                break
        if date_col != -1:
            for r in range(6, sheet.max_row + 1):
                sheet.cell(row=r, column=date_col).value = None
            wb.save(EXCEL_FILE)
            return True
        return False
    except: return False

# ─── MediaPipe Components ─────────────────────────────────────────────────────
_face_detector = None
def get_face_detector():
    global _face_detector
    if _face_detector is not None:
        try:
            if _face_detector._graph is None: _face_detector = None
        except AttributeError: _face_detector = None
    if _face_detector is None:
        _face_detector = mp_face_detection.FaceDetection(model_selection=0, min_detection_confidence=0.5)
    return _face_detector

def extract_features(image_bgr, face_location=None):
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    if face_location is None:
        ih, iw = image_bgr.shape[:2]
        results = get_face_detector().process(rgb)
        face_locations = []
        if results.detections:
            for det in results.detections:
                bb = det.location_data.relative_bounding_box
                top = max(0, int(bb.ymin * ih))
                left = max(0, int(bb.xmin * iw))
                bottom = min(ih, top + int(bb.height * ih))
                right = min(iw, left + int(bb.width * iw))
                face_locations.append((top, right, bottom, left))
        if not face_locations: return None
        location = face_locations[0]
    else: location = face_location
    
    encodings = face_recognition.face_encodings(rgb, known_face_locations=[location])
    return encodings[0].tolist() if encodings else None

def identify(features, students):
    best_id, best_name, best_dist = "unknown", "Unknown", 10.0
    feat_arr = np.array(features)
    for sid, info in students.items():
        student_features = info["features"]
        if not isinstance(student_features[0], list): student_features = [student_features]
        for feat in student_features:
            dist = np.linalg.norm(feat_arr - np.array(feat))
            if dist < best_dist:
                best_dist, best_id, best_name = dist, sid, info["name"]
    if best_dist <= CONFIDENCE_THRESHOLD:
        return best_id, best_name, 1.0 - best_dist
    return "unknown", "Unknown", 1.0 - best_dist

def calculate_ear(landmarks, width, height):
    def dist(p1, p2):
        return np.linalg.norm(np.array([p1.x * width, p1.y * height]) - np.array([p2.x * width, p2.y * height]))
    l_ear = (dist(landmarks[160], landmarks[144]) + dist(landmarks[158], landmarks[153])) / (2.0 * dist(landmarks[33], landmarks[133]))
    r_ear = (dist(landmarks[385], landmarks[380]) + dist(landmarks[387], landmarks[373])) / (2.0 * dist(landmarks[362], landmarks[263]))
    return (l_ear + r_ear) / 2.0
