import cv2
import face_recognition
import pickle
import numpy as np
import os
import mediapipe as mp
from datetime import datetime
from attendance import mark_attendance

# Initialize MediaPipe Face Detection
mp_face_detection = mp.solutions.face_detection
face_detector = mp_face_detection.FaceDetection(model_selection=0, min_detection_confidence=0.5)

def start_attendance_system():
    if not os.path.exists('encodings.pkl'):
        print("No encodings found. Please train the model first.")
        return
    
    with open('encodings.pkl', 'rb') as f:
        data = pickle.load(f)
    
    known_encodings = [np.array(e) for e in data['encodings']]
    known_names = data['names']
    known_ids = data['ids']
    marked_today = set()
    
    cap = cv2.VideoCapture(0)
    print("Starting attendance system. Press 'q' to quit.")
    
    frame_count = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Webcam error.")
            break
        
        frame_count += 1
        ih, iw = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Use MediaPipe for faster detection
        results = face_detector.process(rgb)
        
        face_locations = []
        if results.detections:
            for det in results.detections:
                bb = det.location_data.relative_bounding_box
                top = max(0, int(bb.ymin * ih))
                left = max(0, int(bb.xmin * iw))
                bottom = min(ih, top + int(bb.height * ih))
                right = min(iw, left + int(bb.width * iw))
                face_locations.append((top, right, bottom, left))

        # Only encode and identify if faces are found
        if face_locations:
            encodings = face_recognition.face_encodings(rgb, known_face_locations=face_locations)
            
            for (box, encoding) in zip(face_locations, encodings):
                # Euclidean distance
                distances = np.linalg.norm(known_encodings - encoding, axis=1)
                best_match = np.argmin(distances)
                
                name = "Unknown"
                emp_id = ""
                color = (0, 0, 255)
                conf = 0.0
                
                if distances[best_match] < 0.6: # Standard threshold
                    name = known_names[best_match]
                    emp_id = known_ids[best_match]
                    color = (0, 255, 0)
                    conf = 1.0 - distances[best_match]
                    
                    key = (name, emp_id)
                    if key not in marked_today:
                        if mark_attendance(name, emp_id):
                            marked_today.add(key)
                            label = f"{name} ({emp_id})"
                        else:
                            label = f"{name} ({emp_id}) - Already Marked"
                    else:
                        label = f"{name} ({emp_id}) - Already Marked"
                else:
                    label = "Unknown"
                
                top, right, bottom, left = box
                cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
                cv2.putText(frame, label, (left, top-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                cv2.putText(frame, f"Conf: {conf:.2f}", (left, bottom+20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        # Date format: 19-05-2025
        timestamp = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
        cv2.putText(frame, timestamp, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
        cv2.imshow("Attendance System", frame)
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
            
    cap.release()
    cv2.destroyAllWindows()
