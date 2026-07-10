# Jetson DeepStream Pipeline

This repository contains DeepStream configurations and Python pipelines for running highly-optimized YOLO object detection models on NVIDIA Jetson devices (specifically targeted at the Orin Nano Super 8GB).

## Repository Structure

The project has transitioned from a traditional `deepstream-app` text-based config approach to a modern, headless Python pipeline. 

- **[`NEW_custom/`](./NEW_custom/)**: The active, production-ready headless Python pipeline. It uses `pyds` to manually construct the GStreamer pipeline, attach custom pad probes for metadata extraction, and asynchronously publish telemetry via MQTT. **(Start Here)**
- **[`Old_Approach/`](./Old_Approach/)**: The legacy, traditional approach utilizing `deepstream-app` and text-based configuration files. This is kept for reference and historical purposes.

## Getting Started

To run the latest production pipeline, please see the [Developer Documentation inside the `NEW_custom` directory](./NEW_custom/README.md).
