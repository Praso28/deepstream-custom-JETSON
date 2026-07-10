#!/bin/bash
# Quick Start Guide for YOLOv8n 25-Stream Inference

echo "=========================================="
echo "YOLOv8n Nano - 25 Stream Configuration"
echo "Ready for Production MQTT Publishing"
echo "=========================================="
echo ""

# Color codes
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}STEP 1: Verify Configuration${NC}"
echo "-----"

# Check if config files exist
if [ -f /home/jetson/Desktop/tensorRT/configs/config_infer_primary_yolo.txt ]; then
    echo -e "${GREEN}✓${NC} config_infer_primary_yolo.txt found"
    echo "  - batch-size: $(grep 'batch-size=' /home/jetson/Desktop/tensorRT/configs/config_infer_primary_yolo.txt | cut -d= -f2)"
    echo "  - network-mode: $(grep 'network-mode=' /home/jetson/Desktop/tensorRT/configs/config_infer_primary_yolo.txt | cut -d= -f2) (2=FP16)"
    echo "  - workspace-size: $(grep 'workspace-size=' /home/jetson/Desktop/tensorRT/configs/config_infer_primary_yolo.txt | cut -d= -f2) MB"
    echo "  - pre-cluster-threshold: $(grep 'pre-cluster-threshold=' /home/jetson/Desktop/tensorRT/configs/config_infer_primary_yolo.txt | cut -d= -f2)"
else
    echo -e "${YELLOW}✗${NC} config_infer_primary_yolo.txt NOT found"
fi

if [ -f /home/jetson/Desktop/tensorRT/configs/deepstream_app_config.txt ]; then
    echo -e "${GREEN}✓${NC} deepstream_app_config.txt found"
    echo "  - batch-size (mux): $(grep 'batch-size=' /home/jetson/Desktop/tensorRT/configs/deepstream_app_config.txt | grep streammux -A5 | grep batch-size | cut -d= -f2)"
    echo "  - batched-push-timeout: $(grep 'batched-push-timeout=' /home/jetson/Desktop/tensorRT/configs/deepstream_app_config.txt | head -1 | cut -d= -f2) µs"
else
    echo -e "${YELLOW}✗${NC} deepstream_app_config.txt NOT found"
fi

echo ""
echo -e "${BLUE}STEP 2: Check Hardware${NC}"
echo "-----"

if command -v nvidia-smi &> /dev/null; then
    echo -e "${GREEN}✓${NC} NVIDIA GPU detected:"
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader,nounits | while read line; do
        echo "  $line MB"
    done
else
    echo -e "${YELLOW}✗${NC} nvidia-smi not found"
fi

echo ""
echo -e "${BLUE}STEP 3: Verify MQTT Connectivity${NC}"
echo "-----"

if timeout 1 bash -c '</dev/tcp/<YOUR_SERVER_IP>/1883' 2>/dev/null; then
    echo -e "${GREEN}✓${NC} MQTT Broker (<YOUR_SERVER_IP>:1883) - REACHABLE"
else
    echo -e "${YELLOW}✗${NC} MQTT Broker (<YOUR_SERVER_IP>:1883) - UNREACHABLE (may be offline)"
    echo "  Check: ping <YOUR_SERVER_IP>"
fi

echo ""
echo -e "${BLUE}STEP 4: Start Inference${NC}"
echo "-----"
echo "From /home/jetson/Desktop/tensorRT/ directory:"
echo ""
echo -e "${YELLOW}Command:${NC}"
echo "  deepstream-app -c /home/jetson/Desktop/tensorRT/configs/deepstream_app_config.txt"
echo ""
echo -e "${YELLOW}Expected Output:${NC}"
echo "  - GPU Utilization: 85-95%"
echo "  - GPU Memory: 4.5-5.1 GB used"
echo "  - MQTT Messages: Publishing to telemetry/ai_feed"
echo "  - FPS: 3-6 fps (accuracy-first mode)"
echo ""

echo -e "${BLUE}STEP 5: Monitor in Real-Time${NC}"
echo "-----"
echo -e "${YELLOW}Command (in separate terminal):${NC}"
echo "  bash /home/jetson/Desktop/tensorRT/scripts/monitor_inference.sh"
echo ""
echo "Or manual GPU watch:"
echo "  watch -n 1 'nvidia-smi'"
echo ""

echo -e "${BLUE}STEP 6: Verify MQTT on Windows${NC}"
echo "-----"
echo -e "${YELLOW}Command (Windows/Linux MQTT client):${NC}"
echo "  mosquitto_sub -h <YOUR_SERVER_IP> -t telemetry/ai_feed -v"
echo ""
echo -e "${YELLOW}Expected Messages:${NC}"
echo "  telemetry/ai_feed {\"timestamp\": \"...\", \"streams\": [...]}"
echo ""

echo "=========================================="
echo "Configuration Summary"
echo "=========================================="
echo "Streams:         25 RTSP (1280x720@3-6fps)"
echo "Model:           YOLOv8n (batch=25)"
echo "Precision:       FP16 (Jetson Nano native)"
echo "Detection:       Humans + Office Objects"
echo "Output:          Real-time MQTT (QoS=1)"
echo "Target:          Accuracy + Full Coverage"
echo ""
echo -e "${GREEN}Ready for deployment!${NC}"
echo ""
echo "For detailed configuration guide, see:"
echo "  /home/jetson/Desktop/tensorRT/OPTIMIZATION_GUIDE.md"
echo ""
