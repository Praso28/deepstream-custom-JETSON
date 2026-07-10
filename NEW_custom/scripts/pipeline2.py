import sys
import gi
import json
import paho.mqtt.client as mqtt
import time
import threading
from queue import Queue

gi.require_version('Gst', '1.0')
from gi.repository import Gst, GLib
import pyds

fps_tracker={}

# ==========================================================
# --- 1. MQTT Configuration ---
# ==========================================================
BROKER_ADDRESS = "<YOUR_SERVER_IP>"  
MQTT_TOPIC = "telemetry/ai_feed"
MQTT_PORT = 1883

mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "Jetson_Orin_Pipeline")
try:
    mqtt_client.connect(BROKER_ADDRESS)
    print(f"Connected to MQTT Broker at {BROKER_ADDRESS}")
except Exception as e:
    print(f"Warning: Could not connect to MQTT broker: {e}")

telemetry_queue = Queue()

def bus_call(bus, message, loop):
    t = message.type
    if t == Gst.MessageType.EOS:
        print("--> [BUS] End-of-stream reached.")
        loop.quit()
    elif t == Gst.MessageType.WARNING:
        err, debug = message.parse_warning()
        print(f"--> [GST WARNING]: {err}: {debug}")
    elif t == Gst.MessageType.ERROR:
        err, debug = message.parse_error()
        print(f"--> [GST FATAL ERROR]: {err}: {debug}")
    return True
    
def mqtt_worker():
    while True:
        payload = telemetry_queue.get()
        if payload is None:  
            break
        mqtt_client.publish(MQTT_TOPIC, json.dumps(payload))
        telemetry_queue.task_done()

worker_thread = threading.Thread(target=mqtt_worker, daemon=True)
worker_thread.start()

# ==========================================================
# --- 2. The Metadata Extraction Probe ---
# ==========================================================
def nvinfer_src_pad_buffer_probe(pad, info, u_data):
    gst_buffer = info.get_buffer()
    if not gst_buffer:
        print("Unable to get GstBuffer ")
        return Gst.PadProbeReturn.OK

    batch_meta = pyds.gst_buffer_get_nvds_batch_meta(hash(gst_buffer))
    l_frame = batch_meta.frame_meta_list
    
    while l_frame is not None:
        try:
            frame_meta = pyds.NvDsFrameMeta.cast(l_frame.data)
        except StopIteration:
            break

        camera_id = frame_meta.pad_index 
        
        # FPS TRACKER
        if camera_id not in fps_tracker:
            fps_tracker[camera_id] = {"start_time": time.time(), "frames": 0}
            
        fps_tracker[camera_id]["frames"] += 1
        elapsed = time.time() - fps_tracker[camera_id]["start_time"]
        
        if elapsed >= 5.0: 
            fps = fps_tracker[camera_id]["frames"] / elapsed
            print(f"[METRICS] Camera {camera_id} Inference FPS: {fps:.2f}")
            fps_tracker[camera_id]["start_time"] = time.time()
            fps_tracker[camera_id]["frames"] = 0
        
        l_obj = frame_meta.obj_meta_list
        while l_obj is not None:
            try:
                obj_meta = pyds.NvDsObjectMeta.cast(l_obj.data)
            except StopIteration:
                break
            
            payload = {
                "camera_id": camera_id,
                "class_id": obj_meta.class_id,
                "confidence": round(obj_meta.confidence, 2),
                "bbox": {
                    "left": round(obj_meta.rect_params.left, 2),
                    "top": round(obj_meta.rect_params.top, 2),
                    "width": round(obj_meta.rect_params.width, 2),
                    "height": round(obj_meta.rect_params.height, 2)
                }
            }
            
            telemetry_queue.put(payload)
            
            try:
                l_obj = l_obj.next
            except StopIteration:
                break

        try:
            l_frame = l_frame.next
        except StopIteration:
            break

    return Gst.PadProbeReturn.OK

# ==========================================================
# --- GLOBAL CALLBACKS & LISTS (Prevents Garbage Collection) ---
# ==========================================================
g_active_elements = [] 

def cb_source_setup(uridecodebin, source, u_data):
    if source.get_factory().get_name() == "rtspsrc":
        source.set_property("protocols", 4) 
        source.set_property("latency", 500)
        source.set_property("drop-on-latency", True)
        source.set_property("buffer-mode", 0)
        source.set_property("retry", 5)
        source.set_property("timeout", 10000000)

def cb_decodebin_child_added(child_proxy, Object, name, user_data):
    if name.find("decodebin") != -1:
        Object.connect("child-added", cb_decodebin_child_added, user_data)
    elif name.find("nvv4l2decoder") != -1:
        Object.set_property("num-extra-surfaces", 0) 

# MODIFIED JIT LINKER
def cb_newpad(decodebin, decoder_src_pad, user_data):
    try:
        queue_element, streammux, stream_index = user_data
        
        caps = decoder_src_pad.get_current_caps()
        if not caps:
            caps = decoder_src_pad.query_caps(None)
            
        if not caps:
            return
        
        gst_struct = caps.get_structure(0)
        struct_name = gst_struct.get_name()
        
        if struct_name.find("video") != -1:
            print(f"--> Video stream confirmed for Camera {stream_index}! Linking to pipeline...")
            
            # Link Decoder -> Queue
            queue_sink_pad = queue_element.get_static_pad("sink")
            if not queue_sink_pad.is_linked():
                decoder_src_pad.link(queue_sink_pad)
                
            # Link Queue -> Muxer
            pad_name = f"sink_{stream_index}"
            muxer_sink_pad = streammux.request_pad_simple(pad_name)
            
            if not muxer_sink_pad:
                print(f"--> [ERROR] Failed to get {pad_name} from streammux!")
                return
                
            queue_src_pad = queue_element.get_static_pad("src")
            queue_src_pad.link(muxer_sink_pad)
            
            # Force target components to sync up state directly
            queue_element.set_state(Gst.State.PLAYING)
            print(f"[SUCCESS] Camera {stream_index} is now feeding YOLO!")
    except Exception as e:
        print(f"--> [FATAL ERROR] Exception in cb_newpad for camera {stream_index}: {e}")

# ==========================================================
# --- 3. MAIN EXECUTION ---
# ==========================================================
def main():
    Gst.init(None)
    print("Initializing Pipeline...")
    
    rtsp_urls = [
        "rtsp://<YOUR_SERVER_IP>:8554/cam4",
        "rtsp://<YOUR_SERVER_IP>:8554/cam5",
        "rtsp://<YOUR_SERVER_IP>:8554/cam6",
        "rtsp://<YOUR_SERVER_IP>:8554/cam7"
    ]

    pipeline = Gst.Pipeline()

    streammux = Gst.ElementFactory.make("nvstreammux", "Stream-muxer")
    streammux.set_property('width', 640)
    streammux.set_property('height', 640)
    streammux.set_property('batch-size', 1) 
    
    # MODIFICATION 1: Increased push timeout to 100ms to allow partial batches while loading
    streammux.set_property('batched-push-timeout', 100000) 
    streammux.set_property('live-source', 1)
    streammux.set_property('max-latency', 200000000)
    streammux.set_property('frame-num-reset-on-eos', 1)
    streammux.set_property('attach-sys-ts', 0)
    pipeline.add(streammux)

    pgie = Gst.ElementFactory.make("nvinfer", "primary-inference")
    pgie.set_property('config-file-path', "configs/config_infer.txt")
    pipeline.add(pgie)

    fakesink = Gst.ElementFactory.make("fakesink", "fakesink")
    pipeline.add(fakesink)

    streammux_src_pad = streammux.get_static_pad("src")
    pgie_sink_pad = pgie.get_static_pad("sink")
    streammux_src_pad.link(pgie_sink_pad)

    pgie_src_pad = pgie.get_static_pad("src")
    fakesink_sink_pad = fakesink.get_static_pad("sink")
    pgie_src_pad.link(fakesink_sink_pad)

    pgie_src_pad.add_probe(Gst.PadProbeType.BUFFER, nvinfer_src_pad_buffer_probe, 0)

    # 1. Start Base Pipeline
    pipeline.set_state(Gst.State.PLAYING)
    print("Base pipeline started. Booting cameras...")

    # ==========================================================
    # --- SAFE MAIN-THREAD CAMERA INJECTION ---
    # ==========================================================
    camera_iterator = iter(enumerate(rtsp_urls))

    def inject_next_camera():
        try:
            i, url = next(camera_iterator)
        except StopIteration:
            print("\n*** All cameras initialized! Waiting for final streams to connect... ***\n")
            return False 
            
        print(f"[{i+1}/{len(rtsp_urls)}] Spawning elements for stream {i}...")
        
        source_bin = Gst.ElementFactory.make("uridecodebin", f"source-bin-{i}")
        source_bin.set_property("uri", url)
        
        queue = Gst.ElementFactory.make("queue", f"queue-{i}")
        queue.set_property("max-size-buffers", 2)
        queue.set_property("max-size-bytes", 0)
        queue.set_property("max-size-time", 0)
        queue.set_property("leaky", 2)

        pipeline.add(source_bin)
        pipeline.add(queue)

        user_data = (queue, streammux, i)
        
        g_active_elements.append((source_bin, queue, user_data))

        source_bin.connect("child-added", cb_decodebin_child_added, None)
        source_bin.connect("source-setup", cb_source_setup, None)
        source_bin.connect("pad-added", cb_newpad, user_data)

        # MODIFICATION 2: Explicitly transition to PAUSED state to kick off pre-roll/handshake cleanly
        queue.set_state(Gst.State.PAUSED)
        source_bin.set_state(Gst.State.PAUSED)
        
        return True 

    GLib.timeout_add(2500, inject_next_camera)

    # ==========================================================
    
    loop = GLib.MainLoop()
    
    bus = pipeline.get_bus()
    bus.add_signal_watch()
    bus.connect("message", bus_call, loop)
    
    try:
        loop.run()
    except KeyboardInterrupt:
        print("\nCtrl+C detected. Shutting down pipeline safely...")
    finally:
        pipeline.set_state(Gst.State.NULL)
        mqtt_client.disconnect()
        print("Shutdown complete.")

if __name__ == '__main__':
    main()
