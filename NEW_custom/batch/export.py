from ultralytics import YOLO

model = YOLO("yolo26n.pt")
# This makes the batch dimension dynamic so it can scale to 1, 8, or anything else
model.export(format="onnx", dynamic=True)
