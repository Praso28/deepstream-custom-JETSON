# Custom Python DeepStream Pipeline (Headless)

This directory contains the production-locked architecture for the Jetson Orin Nano Super 8GB. 
By utilizing a headless (fakesink) design and manual Python metadata scraping, this pipeline achieves **4 FPS across 16 simultaneous 1080p streams**.

## 🏗️ Architecture Overview

Unlike the traditional `deepstream-app` approach, this pipeline is entirely built using the DeepStream Python Bindings (`pyds`). 
It bypasses standard GStreamer sinks and DeepStream message brokers in favor of highly customized python implementations:

1. **Leaky Queues & Robust Sourcing**: Each RTSP stream is wrapped in strict timeout rules and a leaky queue (`leaky=2`). This ensures that if a camera disconnects or lags, it will *drop frames* rather than freezing the entire pipeline.
2. **Headless Execution**: The pipeline ends in a `fakesink`. No video is rendered or encoded, saving massive amounts of GPU and CPU overhead.
3. **Pad-Probe Metadata Extraction**: A custom probe (`nvinfer_src_pad_buffer_probe`) is attached to the output of the inference engine (`nvinfer`). It manually reads the C-level memory structures to extract bounding boxes, confidence scores, and class IDs.
4. **Asynchronous MQTT**: The extracted telemetry is immediately placed into a thread-safe Python `Queue`. A background daemon thread reads from this queue and publishes the JSON payloads via `paho-mqtt`, ensuring network I/O never blocks the inference loop.

---

## 💻 Development Environment Setup

> [!NOTE]
> This specific networking and stream setup is designed for the local development environment. In production, you may connect directly to the raw camera RTSP links.

During development, testing on 16 independent cameras isn't always feasible. The development environment uses the following setup to simulate high loads:
1. **Stream Collection**: A single IP camera stream (or video file) is collected at a central IP.
2. **Multiplexing (Node Laptop)**: Using `mediamtx` and `ffmpeg` on a "node laptop", this single stream is multiplexed and rebroadcast as multiple independent RTSP streams (simulating a multi-camera environment).
3. **Inference (Jetson)**: The Jetson Orin Nano, sitting on the same LAN, fetches these multiplexed RTSP streams and performs the YOLO inference.
4. **Telemetry Broadcast**: The Jetson publishes the resulting inference metadata via MQTT (using `mosquitto`). 
5. **Telemetry Subscription**: The same node laptop that is multiplexing the streams acts as the MQTT subscriber, receiving the broadcasted metadata.

---

## 🚀 Quickstart Guide

### Prerequisites
Ensure your Python environment has the necessary bindings and libraries installed:
```bash
pip3 install paho-mqtt
# Make sure pyds (DeepStream python bindings) is installed for your DeepStream version
```

### Running the Pipeline
The primary entry point is `main_pipeline.py`. Navigate to the `scripts` directory and execute it:

```bash
cd /home/jetson/Desktop/tensorRT/NEW_custom/scripts
python3 main_pipeline.py
```

*Note: The script automatically calculates and prints the Inference FPS for each camera every 5 seconds to the console.*

---

## ⚙️ Developer Configuration

If you need to update or modify the pipeline for future deployments, here is where everything is located:

### 1. Changing the Cameras (RTSP Streams)
Open `scripts/main_pipeline.py` and locate the `rtsp_urls` list (around line 160). 
Add, remove, or modify the RTSP URLs here. The code will automatically loop through the array and dynamically construct the source bins and queues for each URL.

### 2. Changing the MQTT Broker
Open `scripts/main_pipeline.py`. The MQTT configuration is hardcoded at the very top of the file:
```python
BROKER_ADDRESS = "<YOUR_SERVER_IP>"  
MQTT_TOPIC = "telemetry/ai_feed"
MQTT_PORT = 1883
```

### 3. Modifying the AI Model / Inference Settings
The inference properties (batch size, engine file, labels) are defined in:
`configs/config_infer.txt`
*Ensure `batch-size` remains `1` in this config if you are relying on the stream-muxer to batch frames sequentially.*

### 4. Customizing the Telemetry Payload
If you need to add new metadata (like object tracking IDs or custom logic), edit the `nvinfer_src_pad_buffer_probe` function in `scripts/main_pipeline.py`. 
You can format the `payload` dictionary (around line 90) exactly how you want it before it gets pushed to the MQTT queue.
