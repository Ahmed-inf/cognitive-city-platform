"""Command line for the edge node.

uv run edge-node run --camera edge/cameras/cam-err-14-01.yaml --source data/videos/hwy_fixed_cam.mp4
uv run edge-node run --camera edge/cameras/cam-lab-01.yaml --source 0 --show        # webcam
uv run edge-node devices                                                             # what OpenVINO sees

The edge service (uploads from the dashboard, drone flights, live feeds):
uv run edge-node serve --mqtt mqtt://localhost:1883 --drone replay                  # no drone
uv run edge-node serve --mqtt mqtt://localhost:1883 --drone tello --tello-ip 192.168.10.1   # lab unit
uv run edge-node serve --drone dji --dji-dock-sn <dock> --dji-aircraft-sn <aircraft> \
    --dji-rtmp rtmp://<edge>:1935/live/drone-dock-01 --dji-simulate   # docked DJI drone, not flown yet

Tello EDU on your Wi-Fi router (station mode), once:
uv run edge-node tello-station       # PC joined to the TELLO-xxxx Wi-Fi; asks for your router's SSID/password
uv run edge-node tello-find          # PC back on the router: finds the drone's address
"""

import argparse
import getpass
import ipaddress
import json
import logging
import os
import socket
import time
from pathlib import Path

import openvino as ov

from edge_node.config import CameraConfig

# YOLO11s: on this NPU it runs at the same ~20 ms as YOLO11n and finds more small vehicles.
DEFAULT_MODEL = Path("models/yolo11s_fp16_openvino_model/yolo11s.xml")


def main() -> None:
    ap = argparse.ArgumentParser(prog="edge-node")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("devices", help="list OpenVINO devices on this machine")

    r = sub.add_parser("run", help="run the edge pipeline on a camera, file or stream")
    r.add_argument("--camera", required=True, help="camera config YAML")
    r.add_argument("--source", required=True, help="video file, webcam index, or rtsp/udp URL")
    r.add_argument("--model", default=os.getenv("EDGE_MODEL"), help="overrides the camera's model")
    r.add_argument("--device", default=os.getenv("EDGE_DEVICE", "NPU"), help="NPU, GPU, CPU or AUTO")
    r.add_argument(
        "--mqtt", default=os.getenv("MQTT_URL"), help="e.g. mqtt://localhost:1883 (omit = log only)"
    )
    r.add_argument("--media-root", default=os.getenv("MEDIA_ROOT", "data/media"))
    r.add_argument(
        "--state-dir", default=os.getenv("EDGE_STATE_DIR", "data/edge_state"), help="outbox location"
    )
    r.add_argument(
        "--fast", action="store_true", help="process a file as fast as possible (default: real time)"
    )
    r.add_argument("--show", action="store_true", help="open a preview window")
    r.add_argument("--max-seconds", type=float, default=None)
    r.add_argument("--conf", type=float, default=0.3)

    v = sub.add_parser("serve", help="edge service: dashboard uploads, drone flights, live feeds")
    v.add_argument("--site", default=os.getenv("EDGE_SITE", "edge-win-01"))
    v.add_argument("--mqtt", default=os.getenv("MQTT_URL", "mqtt://localhost:1883"))
    v.add_argument(
        "--drone", choices=["tello", "dji", "replay", "none"], default=os.getenv("EDGE_DRONE", "replay")
    )
    v.add_argument(
        "--drone-id", default=None, help="default: drone-tello-01, or drone-dock-01 for --drone dji"
    )
    v.add_argument("--tello-ip", default=os.getenv("TELLO_IP", "192.168.10.1"))
    d = v.add_argument_group("DJI dock (DJI Cloud API; written to DJI's docs, not flown yet)")
    d.add_argument("--dji-dock-sn", default=os.getenv("DJI_DOCK_SN"))
    d.add_argument("--dji-aircraft-sn", default=os.getenv("DJI_AIRCRAFT_SN"))
    d.add_argument(
        "--dji-mqtt", default=os.getenv("DJI_MQTT_URL"), help="broker the dock is bound to (default: --mqtt)"
    )
    d.add_argument("--dji-rtmp", default=os.getenv("DJI_RTMP_URL"), help="where the dock pushes live video")
    d.add_argument(
        "--dji-read-url",
        default=os.getenv("DJI_READ_URL"),
        help="where the edge reads it (default: --dji-rtmp)",
    )
    d.add_argument(
        "--dji-video-id", default=os.getenv("DJI_VIDEO_ID"), help="default: the dock's live_capacity"
    )
    d.add_argument("--dji-range-m", type=float, default=float(os.getenv("DJI_RANGE_M", "3000")))
    d.add_argument(
        "--dji-simulate", action="store_true", help="DJI simulated mission: the aircraft stays in the dock"
    )
    v.add_argument("--replay-clip", default="data/videos/intersection_responders_drone.mp4")
    v.add_argument(
        "--city", default="data/geo/riyadh.json", help="city model; replay mode uses its drone.replay_clips"
    )
    v.add_argument("--cameras", default="edge/cameras")
    v.add_argument("--device", default=os.getenv("EDGE_DEVICE", "NPU"))
    v.add_argument("--media-root", default=os.getenv("MEDIA_ROOT", "data/media"))
    v.add_argument("--state-dir", default=os.getenv("EDGE_STATE_DIR", "data/edge_state"))
    v.add_argument("--feed-host", default="127.0.0.1", help="0.0.0.0 to let other machines watch")
    v.add_argument("--feed-port", type=int, default=8091)
    v.add_argument("--feed-public", default="localhost", help="host name browsers use for the feeds")

    sub.add_parser("tello-find", help="find a Tello EDU on this PC's network (station mode)")
    sub.add_parser(
        "tello-station", help="put a Tello EDU on your Wi-Fi router (run while on the TELLO Wi-Fi)"
    )

    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.cmd == "devices":
        core = ov.Core()
        for d in core.available_devices:
            print(f"{d:8s} {core.get_property(d, 'FULL_DEVICE_NAME')}")
        return

    if args.cmd == "serve":
        serve_cmd(args)
        return
    if args.cmd == "tello-find":
        tello_find()
        return
    if args.cmd == "tello-station":
        tello_station()
        return

    from edge_node.pipeline import EdgePipeline
    from edge_node.sources import SourceError

    cam = CameraConfig.load(args.camera)
    pipe = EdgePipeline(
        cam=cam,
        source=args.source,
        model_xml=Path(args.model or cam.model or DEFAULT_MODEL),
        device=args.device,
        mqtt_url=args.mqtt,
        media_root=Path(args.media_root),
        realtime=not args.fast,
        show=args.show,
        max_seconds=args.max_seconds,
        conf=args.conf,
        state_dir=Path(args.state_dir),
    )
    try:
        print(json.dumps(pipe.run(), indent=2))
    except SourceError as e:
        raise SystemExit(str(e)) from None


def replay_clips(city: Path, default: Path) -> dict[str, Path]:
    """Location id -> the recorded aerial clip that stands in for the drone's view there."""
    if not city.exists():
        return {}
    clips = json.loads(city.read_text(encoding="utf-8")).get("drone", {}).get("replay_clips", {})
    return {loc: default.parent / name for loc, name in clips.items() if not loc.startswith("_")}


def serve_cmd(args) -> None:
    from edge_node.drone import Limits, ReplayDriver, TelloDriver
    from edge_node.service import EdgeService, ServiceConfig, describe

    driver, limits = None, None
    drone_id = args.drone_id or ("drone-dock-01" if args.drone == "dji" else "drone-tello-01")
    if args.drone == "tello":
        driver = TelloDriver(args.tello_ip)
    elif args.drone == "dji":
        from edge_node.dji_dock import DjiDockConfig, DjiDockDriver

        if not (args.dji_dock_sn and args.dji_aircraft_sn and args.dji_rtmp):
            raise SystemExit("--drone dji needs --dji-dock-sn, --dji-aircraft-sn and --dji-rtmp")
        driver = DjiDockDriver(
            DjiDockConfig(
                dock_sn=args.dji_dock_sn,
                aircraft_sn=args.dji_aircraft_sn,
                rtmp_push_url=args.dji_rtmp,
                stream_read_url=args.dji_read_url,
                video_id=args.dji_video_id,
                mqtt_url=args.dji_mqtt or args.mqtt,
                max_range_m=args.dji_range_m,
                simulate=args.dji_simulate,
            )
        )
        # outdoors: the flight out and back takes minutes; the 60 s limit is the indoor unit's
        limits = Limits(max_flight_s=20 * 60, rise_cm=0)
    elif args.drone == "replay":
        driver = ReplayDriver(
            Path(args.replay_clip), by_location=replay_clips(Path(args.city), Path(args.replay_clip))
        )
    cfg = ServiceConfig(
        site=args.site,
        mqtt_url=args.mqtt,
        cameras_dir=Path(args.cameras),
        media_root=Path(args.media_root),
        state_dir=Path(args.state_dir),
        default_model=DEFAULT_MODEL,
        device=args.device,
        feed_host=args.feed_host,
        feed_port=args.feed_port,
        feed_public=args.feed_public,
        drone_id=drone_id,
        drone_limits=limits,
        # the live Tello looks at a room from ~1.2 m: the COCO model; the replay clips are top-down
        drone_model=DEFAULT_MODEL if args.drone == "tello" else None,
    )
    logging.getLogger("edge.service").info("config:\n%s", describe(cfg))
    EdgeService(cfg, driver).run()


def _my_ipv4() -> str:
    """This PC's address on the default route (a UDP connect sends nothing)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]


def tello_find() -> None:
    """Send the SDK's "command" to every address of this PC's /24 subnet; a Tello answers "ok"."""
    me = _my_ipv4()
    net = ipaddress.ip_network(f"{me}/24", strict=False)
    found: list[str] = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("", 8889))
        s.settimeout(0.2)
        print(f"looking for a Tello on {net} ...")
        for host in net.hosts():
            if str(host) != me:
                s.sendto(b"command", (str(host), 8889))
        deadline = time.time() + 3
        while time.time() < deadline:
            try:
                data, (ip, _port) = s.recvfrom(64)
            except TimeoutError:
                continue
            if data.strip().lower() == b"ok" and ip not in found:
                found.append(ip)
                print(f"  Tello at {ip}")
    if not found:
        print("  none found: is the drone on, and did tello-station succeed?")
    else:
        print(f"start the edge service with:  uv run edge-node serve --drone tello --tello-ip {found[0]}")


def tello_station() -> None:
    """Tello EDU SDK `ap <ssid> <password>`: the drone reboots and joins your router. You type the
    Wi-Fi details here; they go only to the drone and are not stored."""
    ssid = input("Router Wi-Fi name (SSID): ").strip()
    password = getpass.getpass("Router Wi-Fi password: ")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("", 8889))
        s.settimeout(5)
        s.sendto(b"command", ("192.168.10.1", 8889))
        print("drone:", s.recv(64).decode(errors="ignore"))
        s.sendto(f"ap {ssid} {password}".encode(), ("192.168.10.1", 8889))
        print("drone:", s.recv(128).decode(errors="ignore"))
    print(
        "The drone restarts and joins your router. Reconnect this PC to the router, then: uv run edge-node tello-find"
    )


if __name__ == "__main__":
    main()
