"""Optional YOLO11m car-damage inference for VYBE Car Lab."""
from io import BytesIO

import streamlit as st
from huggingface_hub import hf_hub_download
from PIL import Image
from ultralytics import YOLO


MODEL_REPO = "shanexf/car-damage-yolo11m-ft"
MODEL_FILE = "damage_best.pt"


@st.cache_resource(show_spinner="Downloading and loading the car-damage model...")
def load_damage_model():
    weights_path = hf_hub_download(
        repo_id=MODEL_REPO,
        filename=MODEL_FILE,
    )
    return YOLO(weights_path)


def scan_damage(image_bytes, confidence=0.25):
    """Return an RGB annotated image and a list of visible damage detections."""
    image = Image.open(BytesIO(image_bytes)).convert("RGB")
    model = load_damage_model()
    result = model.predict(
        source=image,
        conf=confidence,
        imgsz=640,
        verbose=False,
        device="cpu",
    )[0]

    detections = []
    if result.boxes is not None:
        for box in result.boxes:
            class_id = int(box.cls[0].item())
            score = float(box.conf[0].item())
            label = model.names.get(class_id, str(class_id))
            detections.append({
                "label": str(label).replace("_", " ").title(),
                "confidence": score,
            })

    # Ultralytics returns BGR; Streamlit expects RGB.
    annotated_rgb = result.plot()[:, :, ::-1].copy()
    return annotated_rgb, detections
