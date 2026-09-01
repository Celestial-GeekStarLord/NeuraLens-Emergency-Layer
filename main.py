import cv2
import time
import base64
import firebase_admin
from firebase_admin import credentials, firestore, db, messaging

# 1. Initialize Firebase Admin SDK (with databaseURL for Realtime Database)
cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(cred, {
    'databaseURL': 'https://neuralens-7548c-default-rtdb.asia-southeast1.firebasedatabase.app'
})

firestore_db = firestore.client()

def get_realtime_gps():
    """Fetch live GPS coordinates from Realtime Database."""
    try:
        ref = db.reference('gps/position')
        gps_data = ref.get()
        if gps_data and isinstance(gps_data, dict):
            lat = gps_data.get('latitude', 0.0)
            lng = gps_data.get('longitude', 0.0)
            print(f"Fetched live RTDB GPS: Lat {lat}, Lng {lng}")
            return lat, lng
        else:
            print("Warning: GPS node empty, falling back to 0.0")
            return 0.0, 0.0
    except Exception as e:
        print(f"Error fetching RTDB GPS: {e}")
        return 0.0, 0.0

def capture_and_send_alert():
    # 2. Open PC Camera
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("Error: Could not access the webcam.")
        return

    time.sleep(0.5) 

    # Warm-up loop
    for _ in range(25):
        ret, frame = cap.read()
        time.sleep(0.05)

    ret, frame = cap.read()
    cap.release()

    if not ret or frame is None:
        print("Error: Failed to encode camera frame.")
        return

    # 3. Compress and encode image to Base64
    resized_frame = cv2.resize(frame, (640, 480))
    _, buffer = cv2.imencode('.jpg', resized_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    jpg_as_text = base64.b64encode(buffer).decode('utf-8')

    # 4. Fetch real-time GPS location from Realtime Database
    real_lat, real_lng = get_realtime_gps()

    # 5. Build Firestore payload with actual coordinates
    alert_payload = {
        "message": "Anomaly Detected",
        "imageUrl": jpg_as_text, 
        "latitude": real_lat,
        "longitude": real_lng,
        "status": "New Problem Detected",
        "timestamp": firestore.SERVER_TIMESTAMP,
    }

    # 6. Push to Firestore
    doc_ref = firestore_db.collection("alerts").add(alert_payload)
    doc_id = doc_ref[1].id
    print(f"Alert successfully pushed to Firestore! ID: {doc_id}")

    # 7. Send FCM Push Notification with real GPS data
    try:
        fcm_message = messaging.Message(
            notification=messaging.Notification(
                title="🚨 Security Alert Triggered!",
                body=f"Anomaly Detected at GPS: {real_lat}, {real_lng}",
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
    print("Capturing frame, fetching RTDB location, writing to Firestore...")
    capture_and_send_alert()