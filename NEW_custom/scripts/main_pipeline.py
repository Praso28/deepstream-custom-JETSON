
import pyds
from gi.repository import Gst, GLib
import gi
import json
import paho.mqtt.client as mqtt
import time
import threading
from queue import Queue

gi.require_version('Gst', '1.0')

fps_tracker = {}

# --- 1. MQTT Configuration ---
BROKER_ADDRESS = "<YOUR_SERVER_IP>"  # Change to your broker's IP
MQTT_TOPIC = "telemetry/ai_feed"
MQTT_PORT = 1883

mqtt_client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    "Jetson_Orin_Pipeline")
try:
    mqtt_client.connect(BROKER_ADDRESS)
    print(f"Connected to MQTT Broker at {BROKER_ADDRESS}")
except Exception as e:
    print(f"Warning: Could not connect to MQTT broker: {e}")

# Create a thread-safe memory queue
telemetry_queue = Queue()

# Define the background worker


def mqtt_worker():
    while True:
        payload = telemetry_queue.get()
        if payload is None:  # Kill signal
            break
        mqtt_client.publish(MQTT_TOPIC, json.dumps(payload))
        telemetry_queue.task_done()


# Start the worker thread in the background
worker_thread = threading.Thread(target=mqtt_worker, daemon=True)
worker_thread.start()

# --- 2. The Metadata Extraction Probe ---


def nvinfer_src_pad_buffer_probe(pad, info, u_data):
    """
    This function triggers every time nvinfer pushes a batch of frames forward.
    It scrapes the C-struct metadata and publishes JSON to MQTT.
    """
    gst_buffer = info.get_buffer()
    if not gst_buffer:
        print("Unable to get GstBuffer ")
        return Gst.PadProbeReturn.OK

    # Retrieve batch metadata from the C/C++ memory space
    batch_meta = pyds.gst_buffer_get_nvds_batch_meta(hash(gst_buffer))
    l_frame = batch_meta.frame_meta_list

    # Iterate through each frame in the batch (Batch size is 1, so this runs
    # once per push)
    while l_frame is not None:
        try:
            frame_meta = pyds.NvDsFrameMeta.cast(l_frame.data)
        except StopIteration:
            break

        camera_id = frame_meta.pad_index  # Identifies which RTSP stream this came from
        # --- NEW FPS TRACKER START ---
        if camera_id not in fps_tracker:
            fps_tracker[camera_id] = {"start_time": time.time(), "frames": 0}

        fps_tracker[camera_id]["frames"] += 1
        elapsed = time.time() - fps_tracker[camera_id]["start_time"]

        if elapsed >= 5.0:  # Print and reset every 5 seconds
            fps = fps_tracker[camera_id]["frames"] / elapsed
            print(f"[METRICS] Camera {camera_id} Inference FPS: {fps:.2f}")
            fps_tracker[camera_id]["start_time"] = time.time()
            fps_tracker[camera_id]["frames"] = 0
        # --- NEW FPS TRACKER END ---

        # Iterate through every object detected in this frame...
        # Iterate through every object detected in this frame
        l_obj = frame_meta.obj_meta_list
        while l_obj is not None:
            try:
                obj_meta = pyds.NvDsObjectMeta.cast(l_obj.data)
            except StopIteration:
                break

            # Format the telemetry payload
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

            # Publish asynchronously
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


def cb_decodebin_child_added(child_proxy, Object, name, user_data):
    """
    Forces the hardware-emulated decoder to use shared memory buffers.
    """
    if name.find("decodebin") != -1:
        Object.connect("child-added", cb_decodebin_child_added, user_data)
    elif name.find("nvv4l2decoder") != -1:
        # Prevent the decoder from hoarding and stalling
        Object.set_property("num-extra-surfaces", 0)

# --- 3. Main Execution ---


def main():
    Gst.init(None)
    print("Initializing Pipeline...")

    pipeline = Gst.Pipeline()

    streammux = Gst.ElementFactory.make("nvstreammux", "Stream-muxer")
    streammux.set_property('width', 640)
    streammux.set_property('height', 640)
    streammux.set_property('batch-size', 1)
    streammux.set_property('batched-push-timeout', 40000)
    streammux.set_property('live-source', 1)
    # Find your existing streammux properties and add these two below them:
    streammux.set_property('max-latency', 200000000)  # 200ms max sync window
    streammux.set_property('frame-num-reset-on-eos', 1)
    streammux.set_property('attach-sys-ts', 0)  # Faster frame timestamping
    pipeline.add(streammux)

    def cb_source_setup(uridecodebin, source, u_data):
        # Intercept the underlying RTSP source element
        if source.get_factory().get_name() == "rtspsrc":
            # 4 = GST_RTSP_LOWER_TRANS_TCP
            source.set_property("protocols", 4)
            # Drop latency buffer to 0 to prevent internal memory pileups
            source.set_property("latency", 500)
            # 3. Drop frames if network lags instead of freezing the entire
            # pipeline
            source.set_property("drop-on-latency", True)
            # 4. Set buffer mode to 'slave' so GStreamer matches the RTSP
            # server's timestamps
            source.set_property("buffer-mode", 0)
            # 5. Prevent socket timeouts from hanging indefinitely during
            # handshake
            source.set_property("retry", 5)
            source.set_property("timeout", 10000000)  # 5 seconds max wait

    # RTSP Sources & Leaky Queues (Assume your 11 URLs are here)
    rtsp_urls = [
        "rtsp://<YOUR_SERVER_IP>:8554/cam0",
        "rtsp://<YOUR_SERVER_IP>:8554/cam1",
        "rtsp://<YOUR_SERVER_IP>:8554/cam2",
        "rtsp://<YOUR_SERVER_IP>:8554/cam3",
        "rtsp://<YOUR_SERVER_IP>:8554/cam4",
        "rtsp://<YOUR_SERVER_IP>:8554/cam5",
        "rtsp://<YOUR_SERVER_IP>:8554/cam6",
        "rtsp://<YOUR_SERVER_IP>:8554/cam7",
        "rtsp://<YOUR_SERVER_IP>:8554/cam8",
        "rtsp://<YOUR_SERVER_IP>:8554/cam9",
        "rtsp://<YOUR_SERVER_IP>:8554/cam10",
        "rtsp://<YOUR_SERVER_IP>:8554/cam11",
        "rtsp://<YOUR_SERVER_IP>:8554/cam12",
        "rtsp://<YOUR_SERVER_IP>:8554/cam13",
        "rtsp://<YOUR_SERVER_IP>:8554/cam14",
        "rtsp://<YOUR_SERVER_IP>:8554/cam15",
        # ... fill in all 11 ...
    ]

    for i, url in enumerate(rtsp_urls):
        source_bin = Gst.ElementFactory.make("uridecodebin", f"source-bin-{i}")
        source_bin.set_property("uri", url)
        source_bin.connect("child-added", cb_decodebin_child_added, None)
        source_bin.connect("source-setup", cb_source_setup, None)

        queue = Gst.ElementFactory.make("queue", f"queue-{i}")
        queue.set_property("max-size-buffers", 2)
        queue.set_property("max-size-bytes", 0)
        queue.set_property("max-size-time", 0)
        queue.set_property("leaky", 2)

        pipeline.add(source_bin)
        pipeline.add(queue)
        time.sleep(0.5)
        print(f"Initialized stream {i}")

        def cb_newpad(decodebin, decoder_src_pad, queue_element):
            queue_sink_pad = queue_element.get_static_pad("sink")
            if not queue_sink_pad.is_linked():
                decoder_src_pad.link(queue_sink_pad)

        source_bin.connect("pad-added", cb_newpad, queue)

        pad_name = f"sink_{i}"
        muxer_sink_pad = streammux.request_pad_simple(pad_name)
        queue_src_pad = queue.get_static_pad("src")
        queue_src_pad.link(muxer_sink_pad)

    # Inference Engine (nvinfer)
    pgie = Gst.ElementFactory.make("nvinfer", "primary-inference")
    pgie.set_property('config-file-path', "configs/config_infer.txt")
    pipeline.add(pgie)

    # The Headless Cap (fakesink) - Discards frames after metadata is extracted
    fakesink = Gst.ElementFactory.make("fakesink", "fakesink")
    pipeline.add(fakesink)

    # Link Everything Together
    streammux_src_pad = streammux.get_static_pad("src")
    pgie_sink_pad = pgie.get_static_pad("sink")
    streammux_src_pad.link(pgie_sink_pad)

    pgie_src_pad = pgie.get_static_pad("src")
    fakesink_sink_pad = fakesink.get_static_pad("sink")
    pgie_src_pad.link(fakesink_sink_pad)

    # ATTACH THE PROBE to the output of the inference engine
    pgie_src_pad.add_probe(
        Gst.PadProbeType.BUFFER,
        nvinfer_src_pad_buffer_probe,
        0)

    print("Pipeline built. Starting execution loop...")

    # 4. Start the Pipeline
    loop = GLib.MainLoop()
    pipeline.set_state(Gst.State.PLAYING)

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
