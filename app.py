from flask import Flask, render_template, Response, request, jsonify, redirect, url_for
import cv2
import time
from datetime import datetime
import core_mediapipe as core
import atexit
import signal
import sys

app = Flask(__name__)

# Initialize Core
students = core.load_students()

# Global variables for state management
video_capture = None
last_capture_frame = None
registration_data = {"id": "", "name": "", "angles": []}
ANGLE_NAMES = ["Center", "Left View", "Right View"]

def release_camera(sig=None, frame=None):
    global video_capture
    if video_capture is not None:
        video_capture.release()
        video_capture = None
        print("\n[INFO] Camera released.")
    if sig is not None:
        sys.exit(0)

# Register cleanup for various exit scenarios
atexit.register(release_camera)
signal.signal(signal.SIGINT, release_camera)
signal.signal(signal.SIGTERM, release_camera)

def load_marked_today():
    """Load already marked students from CSV to prevent double marking on restart."""
    records = core.get_today_attendance()
    return {r['Student ID'] for r in records}

marked_today = load_marked_today()
blink_tracker = {} # sid -> bool (reset when sid is not in frame?)

def get_camera():
    global video_capture
    if video_capture is None or not video_capture.isOpened():
        if video_capture is not None:
            video_capture.release()
        video_capture = cv2.VideoCapture(0)
        time.sleep(0.5) # Warm up
    return video_capture

def gen_attendance_frames():
    global marked_today, students, blink_tracker
    frame_count = 0
    id_cache = {} # face_index -> (sid, name, conf)
    
    fm = core.get_face_mesh()
    while True:
        cap = get_camera()
        success, frame = cap.read()
        if not success:
            # If read fails, wait and try one more time
            time.sleep(0.1)
            success, frame = cap.read()
            if not success:
                break
        
        frame_count += 1
        ih, iw = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = fm.process(rgb)
        
        # Active set of SIDs in this frame (to clean up blink_tracker)
        current_sids = set()

        if res.multi_face_landmarks:
            for idx, landmarks in enumerate(res.multi_face_landmarks):
                # 1. Advanced Visuals: Draw the Mesh
                core.mp_drawing.draw_landmarks(
                    image=frame,
                    landmark_list=landmarks,
                    connections=core.mp_face_mesh.FACEMESH_TESSELATION,
                    landmark_drawing_spec=None,
                    connection_drawing_spec=core.mp_drawing_styles
                    .get_default_face_mesh_tesselation_style())

                # 2. Get Bounding Box from Landmarks
                x_coords = [lm.x * iw for lm in landmarks.landmark]
                y_coords = [lm.y * ih for lm in landmarks.landmark]
                x, y = int(min(x_coords)), int(min(y_coords))
                x2, y2 = int(max(x_coords)), int(max(y_coords))
                
                # 3. Identification (Every N frames)
                if frame_count % core.IDENTIFY_EVERY_N == 0 or idx not in id_cache:
                    # Convert landmarks to dlib format (top, right, bottom, left)
                    # We add a small padding to match what dlib expects
                    pad = 20
                    top = max(0, y - pad)
                    left = max(0, x - pad)
                    bottom = min(ih, y2 + pad)
                    right = min(iw, x2 + pad)
                    loc = (top, right, bottom, left)
                    
                    feats = core.extract_features(frame, face_location=loc)
                    id_cache[idx] = core.identify(feats, students) if feats else ("unknown", "Unknown", 0.0)
                
                sid, sname, conf = id_cache.get(idx, ("unknown", "Unknown", 0.0))
                
                # 4. Liveness & Attendance Logic
                if sid != "unknown":
                    current_sids.add(sid)
                    ear = core.calculate_ear(landmarks.landmark, iw, ih)
                    
                    # Detect blink
                    if ear < core.EAR_THRESHOLD:
                        blink_tracker[sid] = True
                    
                    if sid not in marked_today:
                        if blink_tracker.get(sid):
                            core.mark_attendance(sid, sname)
                            marked_today.add(sid)
                            blink_tracker[sid] = False # Reset after marking
                            color = (0, 255, 0) # Green
                            label = f"{sname} - MARKED"
                        else:
                            color = (0, 165, 255) # Orange (Waiting for blink)
                            label = f"{sname} - PLEASE BLINK"
                    else:
                        color = (0, 255, 255) # Yellow (Already marked)
                        label = f"{sname} (Already Marked)"
                else:
                    color = (0, 0, 255) # Red
                    label = "Unknown"
                    
                cv2.rectangle(frame, (x, y), (x2, y2), color, 2)
                cv2.putText(frame, label, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        ret, buffer = cv2.imencode('.jpg', frame)
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

def gen_register_frames():
    global last_capture_frame
    fd = core.get_face_detector()
    while True:
        cap = get_camera()
        success, frame = cap.read()
        if not success:
            time.sleep(0.1)
            success, frame = cap.read()
            if not success:
                break
        
        last_capture_frame = frame.copy()
        ih, iw = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = fd.process(rgb)
        
        if res.detections:
            for det in res.detections:
                bb = det.location_data.relative_bounding_box
                x = max(0, int(bb.xmin * iw))
                y = max(0, int(bb.ymin * ih))
                x2 = min(iw, x + int(bb.width * iw))
                y2 = min(ih, y + int(bb.height * ih))
                cv2.rectangle(frame, (x, y), (x2, y2), (0, 255, 100), 2)
                cv2.putText(frame, "Face Detected", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 100), 2)

        ret, buffer = cv2.imencode('.jpg', frame)
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

@app.route('/')
def index():
    attendance = core.get_today_attendance()
    return render_template('index.html', attendance=attendance)

@app.route('/video_feed')
def video_feed():
    return Response(gen_attendance_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/register', methods=['GET', 'POST'])
def register():
    global registration_data
    if request.method == 'POST':
        registration_data["id"] = request.form.get("student_id")
        registration_data["name"] = request.form.get("student_name")
        registration_data["angles"] = [] # Reset angles
        return render_template('register_cam.html', name=registration_data["name"], angle=ANGLE_NAMES[0])
    return render_template('register.html')

@app.route('/register_video_feed')
def register_video_feed():
    return Response(gen_register_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/capture')
def capture():
    global last_capture_frame, registration_data, students
    if last_capture_frame is not None and registration_data["id"]:
        features = core.extract_features(last_capture_frame)
        if features:
            registration_data["angles"].append(features)
            current_count = len(registration_data["angles"])
            
            if current_count < 3:
                return jsonify({
                    "status": "next", 
                    "message": f"Captured {ANGLE_NAMES[current_count-1]}!", 
                    "next_angle": ANGLE_NAMES[current_count]
                })
            else:
                # All 3 captured, reload and save
                students = core.load_students()
                students[registration_data["id"]] = {
                    "name": registration_data["name"],
                    "features": registration_data["angles"]
                }
                core.save_students(students)
                core.add_student_to_excel(registration_data["name"])
                return jsonify({
                    "status": "success", 
                    "message": f"Registered {registration_data['name']} with all 3 angles!"
                })
        return jsonify({"status": "error", "message": "Could not detect face. Try again."})
    return jsonify({"status": "error", "message": "No frame or student data."})

@app.route('/attendance_data')
def attendance_data():
    return jsonify(core.get_today_attendance())

@app.route('/clear_attendance', methods=['POST'])
def clear_attendance():
    global marked_today
    core.clear_today_attendance()
    marked_today = set()
    return jsonify({"status": "success", "message": "Attendance cleared for today."})

if __name__ == '__main__':
    # Disable the reloader to prevent duplicate camera initialization
    app.run(debug=True, use_reloader=False, host='0.0.0.0', port=5000)
