import os
# Force PyTorch to manage memory more efficiently to prevent fragmentation crashes
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

from ultralytics import YOLO

print("Loading YOLOv8 Nano...")
model = YOLO("yolov8n.pt") 

print("Starting INT8 TensorRT Export with Strict Memory Limits...")
model.export(
    format="engine", 
    int8=True, 
    data="calibration.yaml", 
    device=0,
    workspace=1  # CRITICAL: Restrict TensorRT optimization workspace to 1 GB
)
print("Export complete!")