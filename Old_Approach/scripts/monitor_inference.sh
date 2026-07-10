#!/bin/bash
# Real-time monitoring script for YOLOv8n batch inference with MQTT publishing

echo "========================================="
echo "YOLOv8n Batch Inference Monitor"
echo "========================================="
echo ""
echo "Configuration:"
echo "  - Batch Size: 25 streams"
echo "  - Resolution: 1280x720"
echo "  - Target FPS: 3-6 fps (accuracy-first)"
echo "  - MQTT: Real-time publishing to telemetry/ai_feed"
echo ""

# Monitor in separate tmux windows
echo "Starting monitoring dashboards..."

# Window 1: nvidia-smi (GPU memory & utilization)
echo "GPU Memory Monitor:"
nvidia-smi --query-gpu=index,name,driver_version,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu \
  --format=csv,noheader,nounits | column -t -s','

echo ""
echo "Press Ctrl+C to exit"
echo ""

# Real-time loop - update every 1 second
while true; do
  clear
  echo "========================================="
  echo "YOLOv8n Batch Inference - Real-time Monitor"
  echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')"
  echo "========================================="
  echo ""
  
  # GPU Stats
  echo "GPU UTILIZATION:"
  nvidia-smi --query-gpu=index,utilization.gpu,utilization.memory,memory.used,memory.total,temperature.gpu \
    --format=csv,noheader,nounits | while read line; do
    echo "  $line"
  done
  
  echo ""
  echo "PROCESS STATS (DeepStream):"
  ps aux | grep -E 'deepstream|nvds' | grep -v grep | awk '{printf "  PID:%s CPU:%.1f%% MEM:%.1f%% VIRT:%sMB\n", $2, $3, $4, $6}'
  
  echo ""
  echo "MQTT BROKER CONNECTION:"
  if timeout 1 bash -c '</dev/tcp/<YOUR_SERVER_IP>/1883' 2>/dev/null; then
    echo "  ✓ MQTT Broker (<YOUR_SERVER_IP>:1883) - CONNECTED"
  else
    echo "  ✗ MQTT Broker (<YOUR_SERVER_IP>:1883) - DISCONNECTED (WARNING!)"
  fi
  
  echo ""
  echo "KEY METRICS TO WATCH:"
  echo "  ✓ GPU Utilization: Should be 80-95%"
  echo "  ✓ GPU Memory Used: Target 3-6GB (not just 2GB)"
  echo "  ✓ Temperature: Should stay <75°C"
  echo "  ✓ MQTT Connected: Should show CONNECTED"
  echo ""
  echo "NEXT STEPS:"
  echo "  1. Monitor for ~60 seconds to see stable patterns"
  echo "  2. Check Windows MQTT subscriber for detection payload"
  echo "  3. If GPU memory <3GB, increase workspace-size to 3000"
  echo "  4. If MQTT shows lag, reduce pre-cluster-threshold further"
  echo ""
  echo "Press Ctrl+C to exit (updates every 2 seconds)"
  
  sleep 2
done
