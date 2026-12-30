"""A single capture worker owns the webcam and both MediaPipe video tasks."""
from contextlib import ExitStack
from dataclasses import dataclass
import math
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Event, Thread
import time

from neuroease.model_assets import VISION_MODELS, model_directory, verify_file


@dataclass(frozen=True)
class VisionConfig:
    camera: int = 0
    width: int = 640
    height: int = 480
    fps: int = 24
    detection_threshold: float = 0.55

    @property
    def models(self):
        return model_directory()


@dataclass(frozen=True)
class Frame:
    at: float
    preview: object
    gaze: tuple[float, float] | None
    hand: tuple[tuple[float, float], ...]
    aspect: float
    handedness_score: float | None
    luminance: float
    fps: float
    processing_ms: float


def eye_features(points, aspect):
    """Iris offsets projected onto each eye's local axes, with a blink gate."""
    if len(points) < 478:
        return None
    offsets = []
    for iris, left, right, upper, lower in ((468, 33, 133, 159, 145),
                                            (473, 362, 263, 386, 374)):
        eye, a, b, top, bottom = (points[i] for i in (iris, left, right, upper, lower))
        dx, dy = (b.x - a.x) * aspect, b.y - a.y
        width = math.hypot(dx, dy)
        if width < .015 or math.hypot((top.x - bottom.x) * aspect,
                                      top.y - bottom.y) < width * .12:
            return None
        x = (eye.x - (a.x + b.x) / 2) * aspect
        y = eye.y - (top.y + bottom.y) / 2
        # The horizontal and vertical axes share a scale, independent of eye openness.
        offsets.append(((x * dx + (eye.y - (a.y + b.y) / 2) * dy) / width**2,
                        (y * dx - (eye.x - (top.x + bottom.x) / 2) * aspect * dy) / width**2))
    return tuple(sum(axis) / 2 for axis in zip(*offsets))


class VisionWorker:
    def __init__(self, config):
        self.config = config
        self.latest = Queue(maxsize=1)
        self.stop_requested = Event()
        self.thread = Thread(target=self.run, name="NeuroEase camera", daemon=True)

    def start(self):
        self.thread.start()

    def stop(self, timeout=0):
        self.stop_requested.set()
        self.thread.join(timeout)

    def publish(self, message):
        try:
            self.latest.put_nowait(message)
        except Full:
            try:
                self.latest.get_nowait()
            except Empty:
                pass
            self.latest.put_nowait(message)

    def run(self):
        try:
            self.capture()
        except Exception as error:
            # A device or native library failure ends this worker and reaches the UI.
            import logging
            logging.getLogger(__name__).exception("Camera worker stopped")
            self.publish(f"Camera stopped: {error}")

    def capture(self):
        import cv2
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        from PIL import Image
        config = self.config
        paths = {name: config.models / f"{name}_landmarker.task" for name in ("face", "hand")}
        for path in paths.values():
            if not path.is_file():
                raise FileNotFoundError(f"{path.name} is missing. Run scripts/download_models.py.")
        for path in paths.values():
            verify_file(path, VISION_MODELS[path.stem])
        video = vision.RunningMode.VIDEO
        with ExitStack() as resources:
            face = resources.enter_context(vision.FaceLandmarker.create_from_options(
                vision.FaceLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=str(paths["face"])),
                    running_mode=video, min_face_detection_confidence=config.detection_threshold,
                    min_face_presence_confidence=config.detection_threshold,
                    min_tracking_confidence=config.detection_threshold)))
            hand = resources.enter_context(vision.HandLandmarker.create_from_options(
                vision.HandLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=str(paths["hand"])),
                    running_mode=video, min_hand_detection_confidence=config.detection_threshold,
                    min_hand_presence_confidence=config.detection_threshold,
                    min_tracking_confidence=config.detection_threshold)))
            camera = cv2.VideoCapture(config.camera)
            resources.callback(camera.release)
            if not camera.isOpened():
                raise OSError("Could not open the selected camera.")
            camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.width)
            camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.height)
            camera.set(cv2.CAP_PROP_FPS, config.fps)
            last_timestamp = -1
            previous = None
            while not self.stop_requested.is_set():
                started = time.monotonic()
                ok, bgr = camera.read()
                if not ok:
                    raise OSError("The camera stopped returning frames.")
                at = time.monotonic()
                timestamp = max(last_timestamp + 1, int(at * 1000))
                last_timestamp = timestamp
                rgb = cv2.cvtColor(cv2.flip(bgr, 1), cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                face_result = face.detect_for_video(image, timestamp)
                hand_result = hand.detect_for_video(image, timestamp)
                height, width = rgb.shape[:2]
                gaze = eye_features(face_result.face_landmarks[0], width / height) if face_result.face_landmarks else None
                hand_points = tuple((p.x * width / height, p.y)
                                    for p in hand_result.hand_landmarks[0]) if hand_result.hand_landmarks else ()
                score = (hand_result.handedness[0][0].score if hand_result.handedness
                         and hand_result.handedness[0] else None)
                overlay = rgb.copy()
                if hand_result.hand_landmarks:
                    hpoints = hand_result.hand_landmarks[0]
                    for chain in ((0,1,2,3,4),(0,5,6,7,8),(5,9,10,11,12),(9,13,14,15,16),(13,17,18,19,20),(17,0)):
                        for a,b in zip(chain,chain[1:]):
                            cv2.line(overlay,(int(hpoints[a].x*width),int(hpoints[a].y*height)),
                                     (int(hpoints[b].x*width),int(hpoints[b].y*height)),(70,230,150),2)
                    for i,p in enumerate(hpoints):
                        cv2.circle(overlay,(int(p.x*width),int(p.y*height)),5 if i in (4,8,12) else 3,(255,205,75),-1)
                if face_result.face_landmarks:
                    for i in (33,133,159,145,362,263,386,374,468,473):
                        pt=face_result.face_landmarks[0][i]
                        cv2.circle(overlay,(int(pt.x*width),int(pt.y*height)),3,(80,190,255),-1)
                preview = Image.fromarray(cv2.resize(overlay, (320, 240)))
                brightness = float(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).mean())
                ended = time.monotonic()
                self.publish(Frame(at, preview, gaze, hand_points, width / height, score, brightness,
                                   1 / (ended - previous) if previous is not None else 0,
                                   1000 * (ended - started)))
                previous = ended
                self.stop_requested.wait(max(0, 1 / config.fps - (ended - started)))
