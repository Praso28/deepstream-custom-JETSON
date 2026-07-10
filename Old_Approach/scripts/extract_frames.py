import cv2
import os

video_path = "/opt/nvidia/deepstream/deepstream/samples/streams/sample_1080p_h264.mp4"
save_dir = "calib_images"

cap = cv2.VideoCapture(video_path)
count = 0
frame_interval = 10 # Extract every 10th frame to get variety

while cap.isOpened() and count < 100:
    ret, frame = cap.read()
    if not ret: break
    
    # Save frame
    cv2.imwrite(os.path.join(save_dir, f"calib_{count:03d}.jpg"), frame)
    count += 1
    
    # Skip frames
    for _ in range(frame_interval - 1): cap.grab()

cap.release()
print(f"Extracted {count} frames for calibration.")