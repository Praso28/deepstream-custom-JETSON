# Real-Time Multi-Stream Object Detection on a Jetson Orin Nano

![DeepStream](https://img.shields.io/badge/NVIDIA-DeepStream-76B900?logo=nvidia&logoColor=white) ![TensorRT](https://img.shields.io/badge/TensorRT-FP16-76B900?logo=nvidia&logoColor=white) ![Python](https://img.shields.io/badge/Python-pyds-3776AB?logo=python&logoColor=white) ![MQTT](https://img.shields.io/badge/Telemetry-MQTT-660066?logo=mqtt&logoColor=white) ![License](https://img.shields.io/badge/License-MIT-blue)

**How many live camera feeds can an 8 GB edge device run YOLO detection on, and what pipeline design keeps it stable when cameras lag or drop?**

This repository studies that question on an NVIDIA Jetson Orin Nano Super (8 GB). It compares two pipeline designs:

1. A **baseline** built with the stock `deepstream-app` and text configuration files ([`Old_Approach/`](Old_Approach/)).
2. A **custom headless pipeline** built directly with the DeepStream Python bindings (`pyds`), with fault-tolerant RTSP sources, pad-probe metadata extraction and asynchronous MQTT telemetry ([`NEW_custom/`](NEW_custom/)).

The custom pipeline sustains about **4 FPS per stream across 16 simultaneous RTSP streams** (about 64 frames per second in total) with a YOLO26m FP16 TensorRT engine. In the logged baseline run, only 16 of 25 configured streams delivered frames, at about 1.4 to 2.4 FPS each (see [Results](#results)).

---

## 1. Problem

Multi-camera analytics such as site safety, traffic or retail usually streams video to a GPU server. Running detection at the edge cuts bandwidth and latency, but small devices fail in specific ways under many streams:

- one stalled RTSP camera can block the whole batched pipeline;
- rendering and on-screen display waste GPU and CPU time that inference needs;
- network I/O for publishing results can stall the inference loop;
- memory and thermal limits on an 8 GB board cause crashes long before raw TOPS run out.

## 2. Method

```mermaid
flowchart LR
    subgraph Sources["N x RTSP sources"]
        S1[uridecodebin cam0<br/>TCP, retry, timeout] --> Q1[leaky queue]
        S2[uridecodebin cam1] --> Q2[leaky queue]
        SN[uridecodebin camN] --> QN[leaky queue]
    end
    Q1 --> M[nvstreammux<br/>640x640]
    Q2 --> M
    QN --> M
    M --> I[nvinfer<br/>YOLO26m TensorRT FP16<br/>custom bbox parser]
    I -->|src pad probe| P[metadata scrape<br/>pyds]
    I --> F[fakesink<br/>no render]
    P --> T[(thread-safe queue)]
    T --> W[MQTT worker thread] --> B[(MQTT broker)]
```

Design choices, each aimed at one failure mode above:

| Choice | Why |
| --- | --- |
| Per-source **leaky queues** (`leaky=2`) and RTSP over TCP with retry and timeout | A lagging or dead camera drops its own frames instead of freezing every stream. |
| `nvv4l2decoder` with `num-extra-surfaces=0` | Stops decoders from hoarding NVMM surfaces, which matters at 16 streams on 8 GB. |
| **Headless** (`fakesink`), no OSD or encoder | All GPU time goes to inference. |
| **Pad probe** on the `nvinfer` source pad | Reads bounding boxes, classes and confidences straight from `NvDsBatchMeta` with no message broker plugin. |
| **Async MQTT** via a queue and a daemon thread | Network publishing never blocks the GStreamer streaming thread. |
| Custom C++ bbox parser (`nvdsparsebbox_yolo26.cpp`) | Decodes YOLO26 output tensors inside `nvinfer`. |

The full developer guide for the custom pipeline is in [`NEW_custom/README.md`](NEW_custom/README.md).

## 3. Experimental setup

| Item | Value |
| --- | --- |
| Device | NVIDIA Jetson Orin Nano Super, 8 GB |
| Power and cooling | 25 W mode (MAXN Super was unstable on the available power supply), fans at 100 %, clocks locked high |
| Detector (custom pipeline) | YOLO26m, TensorRT FP16, batch 1, 80 COCO classes, 640x640 input |
| Detector (baseline log) | YOLOv8n, TensorRT FP16, batch 25 |
| Streams | One camera feed re-broadcast as N independent RTSP streams with `mediamtx` and `ffmpeg` on a LAN laptop |
| Telemetry | Mosquitto MQTT broker on the same laptop |
| FPS measurement | Frames per camera counted in the pad probe, reported every 5 s (`[METRICS]` lines from `main_pipeline.py`) |

Operating notes from the experiments are kept in [`NEW_custom/OPERATING_NOTES.md`](NEW_custom/OPERATING_NOTES.md).

## 4. Results

| Pipeline | Model | Streams configured | Streams delivering frames | Per-stream FPS |
| --- | --- | --- | --- | --- |
| Baseline `deepstream-app` ([log](Old_Approach/configs/log.txt)) | YOLOv8n FP16, batch 25 | 25 | 16 | about 1.4 to 2.4 |
| Custom `pyds` pipeline | YOLO26m FP16, batch 1 | 16 | 16 | about 4 |

The custom pipeline runs a larger model and still roughly doubles per-stream throughput, while keeping every configured stream alive.

> **Measurement note.** The custom-pipeline figure comes from the console `[METRICS]` output during development runs. No raw log of it is committed yet. GPU, memory and power use were watched in `jtop` but not recorded.

## 5. Limitations and future work

- **Batching.** The custom pipeline currently runs `nvstreammux` and `nvinfer` at batch size 1 with 16 sources. A batch size equal to the number of sources, with a matching TensorRT engine, is the usual DeepStream setup and is likely to raise throughput. This is the next experiment.
- **Reproducibility.** Commit raw `[METRICS]` logs and `tegrastats` output per run, and sweep the stream count (1, 4, 8, 16, 25) for a throughput curve.
- **Synthetic load.** All streams are copies of one feed, so the per-frame content is not independent. Real cameras will vary detection counts and decode cost.
- **Stability.** Segmentation faults still appear under memory pressure (see the operating notes).
- **Tracking.** No multi-object tracker (`nvtracker`) in the custom pipeline yet.

## 6. Repository layout

```
NEW_custom/            Custom headless pyds pipeline (start here)
  scripts/main_pipeline.py   Entry point: sources, mux, nvinfer, probe, MQTT
  configs/config_infer.txt   nvinfer settings (engine, batch, parser)
  nvdsparsebbox_yolo26.cpp   Custom YOLO26 bbox parser
  batch/export.py            Engine export helper
  scripts/pipeline.py, pipeline2.py   Earlier 4-stream variants (cam0-3 and cam4-7, different RTSP timeouts)
  OPERATING_NOTES.md         Power, cooling and stability notes from the runs
Old_Approach/          Baseline deepstream-app configs, scripts and run log
  DeepStream-Yolo/           Submodule: marcoslucianops/DeepStream-Yolo (clone with --recurse-submodules)
requirements.txt       Python dependencies (pyds comes from NVIDIA's deepstream_python_apps)
```

## 7. Reproduce

These steps need a Jetson with DeepStream and the `pyds` bindings installed.

1. Export the TensorRT engine and build the custom parser library (`NEW_custom/batch/export.py`, `nvdsparsebbox_yolo26.cpp`).
2. Start `mediamtx` and re-broadcast a source as `rtsp://<host>:8554/cam0` through `cam15` with `ffmpeg`.
3. Start a Mosquitto broker and set `BROKER_ADDRESS` in `main_pipeline.py`.
4. Run `python3 NEW_custom/scripts/main_pipeline.py` and read the `[METRICS]` lines.

## Earlier work

The first DeepStream and YOLOv8 experiments on Jetson live in [jetson-nano](https://github.com/Praso28/jetson-nano), which this repository supersedes.

## Author

Pranay Solanki, IIIT Vadodara.
