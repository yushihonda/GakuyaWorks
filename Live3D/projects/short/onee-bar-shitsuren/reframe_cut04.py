
import subprocess
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
RAW = ROOT / "Live3D/projects/short/onee-bar-shitsuren/clips/cut04.mp4"
OUTPUT = ROOT / "Live3D/output/short/onee-bar-shitsuren/work/cut04-steady.mp4"


def reframe():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    video = cv2.VideoCapture(str(RAW))
    frames = []
    while True:
        available, frame = video.read()
        if not available:
            break
        frames.append(frame)
    rate = video.get(cv2.CAP_PROP_FPS)
    video.release()
    height, width = frames[0].shape[:2]
    sift = cv2.SIFT_create(nfeatures=850)
    matcher = cv2.BFMatcher()

    def features(frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return sift.detectAndCompute(gray, None)

    reference_points, reference_descriptors = features(frames[3])
    frame_numbers = sorted({0, 3, *range(8, len(frames), 6), len(frames) - 1})
    transforms = []
    for number in frame_numbers:
        points, descriptors = features(frames[number])
        matches = [left for left, right in matcher.knnMatch(descriptors, reference_descriptors, k=2)
                   if left.distance < .76 * right.distance]
        source = np.float32([points[match.queryIdx].pt for match in matches])
        target = np.float32([reference_points[match.trainIdx].pt for match in matches])
        matrix, inlier = cv2.estimateAffinePartial2D(source, target, method=cv2.RANSAC,
                                                    ransacReprojThreshold=7.0)
        if matrix is None or int(inlier.sum()) < 25:
            raise ValueError(f"Unable to track cut04 reliably at frame {number}")
        transforms.append(matrix.ravel())
    smoothed = np.array([np.interp(np.arange(len(frames)), frame_numbers, values)
                         for values in np.asarray(transforms).T]).T.reshape((-1, 2, 3))

    command = [
        "ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-video_size", f"{width}x{height}", "-framerate", str(rate), "-i", "-",
        "-an", "-c:v", "libx264", "-threads", "4", "-preset", "fast", "-crf", "13",
        "-pix_fmt", "yuv420p", str(OUTPUT),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        for image, matrix in zip(frames, smoothed):
            matrix *= 1.018
            matrix[:, 2] -= (width * .009, height * .009)
            fixed = cv2.warpAffine(image, matrix, (width, height), flags=cv2.INTER_CUBIC,
                                   borderMode=cv2.BORDER_REFLECT_101)
            process.stdin.write(fixed.tobytes())
        process.stdin.close()
        status = process.wait()
        if status:
            raise subprocess.CalledProcessError(status, command)
    print(f"Reframed {len(frames)} frames without changing timing: {OUTPUT}")


if __name__ == "__main__":
    reframe()
