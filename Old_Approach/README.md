# DeepStream TensorRT YOLO Project - Beginner's Guide

Welcome to the TensorRT & DeepStream project! This guide is designed to help a beginner understand what this project does, how it is structured, and how to run it.

## 🌟 What Does This Project Do?

This project uses **NVIDIA DeepStream** and **TensorRT** to run extremely fast, real-time Object Detection using **YOLO** (You Only Look Once) models. It is designed to run on NVIDIA hardware (like a Jetson Nano or Orin).

**The Pipeline:**
1. **Inputs**: It connects to multiple RTSP camera streams (IP cameras) simultaneously.
2. **Inference (AI)**: It feeds these videos into a highly optimized YOLO AI model (`yolov8n` or `yolo26n`) to detect objects (like people, cars, etc.).
3. **Outputs**: 
   - It sends the detection results (telemetry) over the network via **MQTT** so other systems can read the data.
   - It can save or display a video stream showing the drawn bounding boxes around detected objects.

> **Model weights.** `1080/models/best.onnx` (12.6 MB) is no longer stored in the repository tree. Download it from the [Releases page](https://github.com/Praso28/deepstream-custom-JETSON/releases) into `Old_Approach/1080/models/` before running the 1080p config.

---

## 📂 Project Structure

We've organized the workspace into logical folders so it's easy to navigate:

- **`models/`**: The AI brains. Contains the YOLO model weights. You'll see `.pt` (PyTorch), `.onnx` (Intermediate), and `.engine` (TensorRT optimized) files. The `.engine` file is what DeepStream actually uses because it's compiled specifically for maximum speed on your GPU.
- **`configs/`**: The instruction manuals. Contains the text files that tell DeepStream how to behave.
  - `deepstream_app_config.txt`: The main configuration. Defines inputs (cameras) and outputs (MQTT, video files).
  - `config_infer_primary_yolo.txt`: The AI configuration. Tells DeepStream which model to use and how to process the images.
- **`media/`**: Your video files. Contains sample videos (`.mp4`, `.mkv`) used for testing when real cameras aren't available.
- **`scripts/`**: The helper tools. Contains python scripts to export models and bash scripts to easily run the application.
- **`plugins/`**: The custom code. Contains compiled C++ libraries (`.so` files) that help DeepStream understand YOLO's specific output format.
- **`logs/`**: The performance history. Contains log files for debugging and performance monitoring.

---

## 🚀 How to Run the Project

Running the project is incredibly simple thanks to the included quickstart script.

### Step 1: Open a Terminal
Open a terminal and navigate to the project directory:
```bash
cd /home/jetson/Desktop/tensorRT
```

### Step 2: Run the Quickstart Script
We have a script that checks your configuration and automatically starts the DeepStream pipeline.
```bash
bash scripts/quickstart.sh
```

**What happens next?**
- The script will check if your configurations are correct.
- It will verify that it can reach the MQTT broker.
- It will launch `deepstream-app`, which loads the AI model onto the GPU and starts processing the camera feeds.

---

## 📊 How to Monitor Performance

DeepStream is designed to be highly optimized. You can monitor how hard your GPU is working while the script is running.

Open a **second, separate terminal**, and run:
```bash
bash scripts/monitor_inference.sh
```
*(Alternatively, you can just type `watch -n 1 nvidia-smi` to see raw GPU stats).*

---

## 🛠️ Modifying the Pipeline (For when you're ready!)

Once you're comfortable, you might want to change how the app works. Here is where you do it:

- **Want to add a new camera?**
  Open `configs/deepstream_app_config.txt`, copy one of the `[sourceX]` blocks, increment the number, and paste in your new RTSP URL.
- **Want to change the AI Model?**
  Open `configs/config_infer_primary_yolo.txt` and change the `onnx-file` and `model-engine-file` paths to point to a different model in your `models/` directory.
- **Want to change where data is sent?**
  Open `configs/deepstream_app_config.txt`, look for `[sink0]`, and change the `msg-broker-conn-str` to point to your new MQTT server.

## ❓ FAQ

**Q: Why does it take a long time to start the first time?**
A: If DeepStream cannot find a `.engine` file, it will try to build one from the `.onnx` file. This process (TensorRT optimization) takes a few minutes but only happens once!

**Q: What is INT8 vs FP16?**
A: These are precision modes. FP16 uses 16-bit math, which is fast and accurate. INT8 uses 8-bit math, which is ridiculously fast but requires a "calibration" step to ensure it doesn't lose accuracy. The configuration is currently set to use FP16.
