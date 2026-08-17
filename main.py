import cv2
import time
import random
import base64
import firebase_admin
from firebase_admin import credentials, firestore, messaging

# 1. Initialize Firebase Admin SDK using Service Account Key
cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(cred)

db = firestore.client()

def capture_and_send_alert():
    # 2. Open PC Camera
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("Error: Could not access the webcam.")
        return

    # Allow sensor to initialize
    time.sleep(0.5) 

    # --- WARM-UP & AUTO-EXPOSURE LOOP ---
    # Read and discard the first 20-30 frames to let auto-exposure & white balance adjust
    for _ in range(25):
        ret, frame = cap.read()
        time.sleep(0.05) # Brief pause between frame grabs (~1.25 seconds total)

    # Grab the actual bright frame after exposure settles
    ret, frame = cap.read()
    cap.release()

    if not ret or frame is None:
        print("Error: Failed to encode camera frame.")
        return

    # 3. Compress and encode image to Base64
    resized_frame = cv2.resize(frame, (640, 480))
    _, buffer = cv2.imencode('.jpg', resized_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    jpg_as_text = base64.b64encode(buffer).decode('utf-8')

    # 4. Generate mock GPS location
    mock_lat = round(random.uniform(27.6500, 27.7500), 6)
    mock_lng = round(random.uniform(85.2800, 85.3800), 6)

    # 5. Build Firestore payload
    alert_payload = {
        "message": "Anomaly Detected",
        "imageUrl": jpg_as_text, 
        "latitude": mock_lat,
        "longitude": mock_lng,
        "status": "New Problem Detected",
        "timestamp": firestore.SERVER_TIMESTAMP,
    }

    # 6. Push to Firestore
    doc_ref = db.collection("alerts").add(alert_payload)
    doc_id = doc_ref[1].id
    print(f"Alert successfully pushed to Firestore! ID: {doc_id}")

    # 7. Send FCM Push Notification
    try:
        fcm_message = messaging.Message(
            notification=messaging.Notification(
                title="🚨 Security Alert Triggered!",
                body=f"Anomaly Detected at GPS: {mock_lat}, {mock_lng}",
            ),
            data={
                "alertId": doc_id,
                "click_action": "FLUTTER_NOTIFICATION_CLICK",
            },
            topic="security_alerts",
        )
        response = messaging.send(fcm_message)
        print(f"Push Notification sent successfully! Message ID: {response}")
    except Exception as e:
        print(f"Failed to send Push Notification: {e}")

if __name__ == "__main__":
    print("Capturing frame, writing to Firestore, and sending push alert...")
    capture_and_send_alert()