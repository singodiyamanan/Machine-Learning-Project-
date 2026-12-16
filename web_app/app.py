import os
import tempfile
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

import joblib
import pandas as pd
import streamlit as st
from PIL import Image as PILImage
from damage_detector import scan_damage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, KeepTogether
)


# =========================================================
# APP CONFIG + BRANDING
# =========================================================
st.set_page_config(
    page_title="VYBE Car Lab | Used Car Studio",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)
APP_NAME = "VYBE CAR LAB"
MODEL_PATH = os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "notebooks", "used_car_price_model.pkl"
))


# =========================================================
# INDIA CAR MAKES + MODEL STARTER CATALOG
# Brand coverage follows a current India-market directory (38 makes).
# Model names are a practical starter list, not a live OEM feed.
# Exact variant is kept editable because trims change frequently.
# =========================================================
INDIA_BRANDS = [
    "Aston Martin", "Audi", "Bentley", "BMW", "BYD", "Citroën", "Denza",
    "Ferrari", "Force Motors", "Honda", "Hyundai", "Isuzu", "Jeep", "Kia",
    "Lamborghini", "Land Rover", "Lexus", "Lotus", "Mahindra", "Maruti Suzuki",
    "Maserati", "McLaren", "Mercedes-Benz", "MG", "MINI", "Nissan",
    "PMV Electric", "Porsche", "Renault", "Rolls-Royce", "Škoda", "Tata Motors",
    "Tesla", "Toyota", "Vayve Mobility", "VinFast", "Volkswagen", "Volvo"
]

MODELS_BY_BRAND = {
    "Maruti Suzuki": ["Alto K10", "S-Presso", "Celerio", "Wagon R", "Swift", "Dzire", "Baleno", "Fronx", "Brezza", "Grand Vitara", "Ertiga", "XL6", "Jimny", "Invicto", "Eeco", "e Vitara", "Victoris"],
    "Hyundai": ["Grand i10 Nios", "i20", "i20 N Line", "Aura", "Exter", "Venue", "Venue N Line", "Verna", "Creta", "Creta N Line", "Creta Electric", "Alcazar", "Ioniq 5"],
    "Tata Motors": ["Tiago", "Tiago.ev", "Tigor", "Tigor.ev", "Altroz", "Punch", "Punch.ev", "Nexon", "Nexon.ev", "Curvv", "Curvv.ev", "Harrier", "Harrier.ev", "Safari", "Sierra", "Sierra.ev"],
    "Mahindra": ["Bolero", "Bolero Neo", "Bolero Neo Plus", "Thar", "Thar Roxx", "Scorpio Classic", "Scorpio-N", "XUV 3XO", "XUV 7XO", "BE 6", "XEV 9e", "XEV 9S"],
    "Honda": ["Amaze", "City", "City e:HEV", "Elevate", "ZR-V e:HEV"],
    "Toyota": ["Glanza", "Taisor", "Rumion", "Urban Cruiser Hyryder", "Innova Crysta", "Innova Hycross", "Fortuner", "Fortuner Legender", "Hilux", "Camry", "Vellfire", "Land Cruiser 300", "Urban Cruiser EV (Ebella)"],
    "Kia": ["Sonet", "Syros", "Seltos", "Carens", "Carens Clavis", "Carens Clavis EV", "Carnival", "EV6", "EV9"],
    "MG": ["Comet EV", "Windsor EV", "ZS EV", "Astor", "Hector", "Hector Plus", "Majestor", "M9", "Cyberster"],
    "Škoda": ["Kylaq", "Kushaq", "Slavia", "Kodiaq", "Octavia RS"],
    "Volkswagen": ["Taigun", "Virtus", "Golf GTI", "Tiguan R-Line", "Tayron"],
    "Renault": ["Kwid", "Triber", "Kiger", "Duster"],
    "Nissan": ["Magnite", "X-Trail", "Qashqai"],
    "Citroën": ["C3", "C3 Aircross", "Aircross X", "Basalt", "Basalt X", "C5 Aircross"],
    "Jeep": ["Compass", "Meridian", "Wrangler", "Grand Cherokee"],
    "BYD": ["Atto 3", "eMAX 7", "Seal", "Sealion 7", "Sealion 6"],
    "Audi": ["Q3", "Q3 Sportback", "A4", "A6", "Q5", "Q7", "Q8", "SQ8", "RS Q8", "e-tron GT"],
    "BMW": ["2 Series Gran Coupe", "3 Series", "5 Series", "7 Series", "X1", "X3", "X5", "X7", "iX1", "iX", "i7", "M340i"],
    "Mercedes-Benz": ["A-Class Limousine", "C-Class", "E-Class", "S-Class", "GLA", "GLB", "GLC", "GLE", "GLS", "EQS", "EQE SUV", "Maybach GLS"],
    "Volvo": ["EX30", "EC40", "EX40", "EX90", "XC60", "XC90"],
    "MINI": ["Cooper", "Countryman", "Cooper S", "John Cooper Works"],
    "Lexus": ["ES", "NX", "RX", "LX", "LM", "LS", "LC"],
    "Land Rover": ["Defender", "Discovery", "Discovery Sport", "Range Rover Evoque", "Range Rover Velar", "Range Rover Sport", "Range Rover"],
    "Porsche": ["911", "Macan", "Cayenne", "Panamera", "Taycan"],
    "Jaguar": ["F-Pace", "I-Pace", "F-Type"],
    "Isuzu": ["D-Max", "V-Cross", "MU-X"],
    "Force Motors": ["Gurkha", "Trax Cruiser", "Urbania"],
    "VinFast": ["VF 6", "VF 7", "VF 8", "VF 9"],
    "Tesla": ["Model 3", "Model Y", "Model S", "Model X"],
    "Denza": ["D9", "B5"],
    "Aston Martin": ["Vantage", "DB12", "DBX", "Vanquish"],
    "Bentley": ["Continental GT", "Flying Spur", "Bentayga"],
    "Ferrari": ["296 GTB", "296 GTS", "12Cilindri", "Amalfi", "Purosangue", "849 Testarossa"],
    "Lamborghini": ["Revuelto", "Temerario", "Urus SE"],
    "Lotus": ["Eletre", "Emeya", "Emira"],
    "Maserati": ["Grecale", "Levante", "Ghibli", "Quattroporte", "GranTurismo"],
    "McLaren": ["750S", "Artura", "GTS"],
    "Rolls-Royce": ["Ghost", "Phantom", "Cullinan", "Spectre"],
    "PMV Electric": ["EaS-E"],
    "Vayve Mobility": ["Eva"]
}

# Labels used by the already-trained dataset's brand feature.
# Makes absent from its training labels are bucketed to "Other".
MODEL_BRAND_MAP = {
    "Maruti Suzuki": "Maruti", "Tata Motors": "Tata", "Škoda": "Skoda",
    "MG": "MG", "Citroën": "Other", "Denza": "Other", "BYD": "Other",
    "PMV Electric": "Other", "Vayve Mobility": "Other", "VinFast": "Other",
    "MINI": "Other", "Lexus": "Other", "Land Rover": "Other",
    "Porsche": "Other", "Isuzu": "Other", "Force Motors": "Other",
    "Tesla": "Other", "Aston Martin": "Other", "Bentley": "Other",
    "Ferrari": "Other", "Lamborghini": "Other", "Lotus": "Other",
    "Maserati": "Other", "McLaren": "Other", "Rolls-Royce": "Other"
}


# =========================================================
# THEME SELECTOR
# =========================================================
if "vybe_theme" not in st.session_state:
    st.session_state["vybe_theme"] = "Dark"

theme = st.sidebar.selectbox(
    "✦ Appearance",
    ["Dark", "Light"],
    index=0 if st.session_state["vybe_theme"] == "Dark" else 1,
    key="vybe_theme_selector"
)
st.session_state["vybe_theme"] = theme

if theme == "Dark":
    bg, panel, card, text, muted, accent, border, input_bg = (
        "#090B10", "#11151E", "#171D29", "#F4F6FA", "#AAB3C2",
        "#B8F36B", "#2C3748", "#111722"
    )
else:
    bg, panel, card, text, muted, accent, border, input_bg = (
        "#F5F7F2", "#FFFFFF", "#EAF0E5", "#182019", "#5C695E",
        "#547C2D", "#D8E1D2", "#FFFFFF"
    )

st.markdown(f"""
<style>
:root {{ color-scheme: {'dark' if theme == 'Dark' else 'light'}; }}
.stApp {{ background: {bg}; color: {text}; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stSidebar"] {{ background: {panel}; border-right: 1px solid {border}; }}
.block-container {{ max-width: 1320px; padding-top: 1.5rem; padding-bottom: 3rem; }}
h1,h2,h3,h4 {{ color: {text} !important; }}
p, label, li, .stMarkdown, [data-testid="stCaptionContainer"] {{ color: {text}; }}
small, .muted {{ color: {muted} !important; }}
.vybe-hero {{ background: linear-gradient(125deg, {panel}, {card}); border: 1px solid {border};
  border-radius: 24px; padding: 30px 34px; margin-bottom: 22px; }}
.vybe-kicker {{ color: {accent}; font-size: 12px; letter-spacing: 4px; font-weight: 800; }}
.vybe-title {{ color: {text}; font-size: clamp(34px, 5vw, 56px); font-weight: 900; letter-spacing: -2px; line-height: 1.05; }}
.vybe-sub {{ color: {muted}; font-size: 15px; margin-top: 10px; }}
.vybe-chip {{ display:inline-block; color:{bg}; background:{accent}; border-radius:999px; padding:5px 11px; font-size:11px; font-weight:800; }}
div[data-testid="stForm"] {{ background: {panel}; border: 1px solid {border}; border-radius: 18px; padding: 22px; }}
div[data-testid="stExpander"] {{ border: 1px solid {border}; border-radius: 14px; background: {panel}; }}
[data-testid="stMetric"] {{ background: {card}; border: 1px solid {border}; border-radius: 14px; padding: 14px; }}
[data-testid="stMetricValue"] {{ color: {accent}; }}
.stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"] > div,
.stTextArea textarea {{ background: {input_bg}; color: {text}; border-color: {border}; }}
div.stButton > button, div[data-testid="stFormSubmitButton"] > button {{
 background: {accent}; color: {bg}; border: 0; border-radius: 12px; min-height: 44px; font-weight: 850;
}}
div.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover {{ filter: brightness(1.08); color:{bg}; border:0; }}
.vybe-result {{ background: {panel}; border: 1px solid {accent}; border-radius: 22px; padding: 26px; text-align:center; }}
.vybe-price {{ color:{accent}; font-size: clamp(34px, 5vw, 48px); font-weight:900; }}
hr {{ border-color: {border}; }}
footer {{ visibility:hidden; }}
</style>
""", unsafe_allow_html=True)


# =========================================================
# MODEL LOADING
# =========================================================
@st.cache_resource(show_spinner="Warming up the valuation engine...")
def load_model(model_path):
    return joblib.load(model_path)

model = None
model_load_error = None
if os.path.exists(MODEL_PATH):
    try:
        model = load_model(MODEL_PATH)
    except Exception as exc:
        model_load_error = str(exc)
else:
    model_load_error = f"Model file not found: {MODEL_PATH}"


# =========================================================
# HERO
# =========================================================
st.markdown(f"""
<div class="vybe-hero">
  <div class="vybe-kicker">YOUR CAR. YOUR VIBE. YOUR VALUE.</div>
  <div class="vybe-title">VYBE <span style="color:{accent}">CAR LAB</span> ✦</div>
  <div class="vybe-sub">A clean space to inspect your ride, estimate its resale value, and build a shareable report.</div>
  <div style="margin-top:18px"><span class="vybe-chip">USED CAR STUDIO</span></div>
</div>
""", unsafe_allow_html=True)

if model is None:
    st.error("The valuation model could not be loaded. Media uploads and PDF reports can still be used, but price prediction is unavailable until the model file is restored.")
    if model_load_error:
        st.code(model_load_error)


# =========================================================
# CUSTOMER + VEHICLE PROFILE
# =========================================================
st.markdown("## 01 · Vehicle profile")
st.caption("Choose the make and model. If a new launch or rare trim is missing, type it manually. Exact variants change often, so enter the trim exactly as shown on the vehicle documents.")
st.markdown("[Open the live India new-car catalogue for current model and variant details](https://carunbox.com/cars)")

c1, c2, c3 = st.columns(3)
with c1:
    customer_name = st.text_input("Customer name", key="customer_name")
    registration_number = st.text_input("Registration number", key="registration_number")
with c2:
    make = st.selectbox("Car brand / make", INDIA_BRANDS, index=INDIA_BRANDS.index("Maruti Suzuki"), key="vehicle_make")
    available_models = MODELS_BY_BRAND.get(make, [])
    model_options = available_models + ["Not listed — enter manually"]
    chosen_model = st.selectbox("Car model", model_options, key="vehicle_model_choice")
with c3:
    manufacturing_year = st.number_input("Manufacturing year", min_value=1980, max_value=date.today().year, value=2020, step=1, key="manufacturing_year")
    if chosen_model == "Not listed — enter manually":
        vehicle_model = st.text_input("Enter model name", key="vehicle_model_custom")
    else:
        vehicle_model = chosen_model
    vehicle_variant = st.text_input("Variant / trim", placeholder="e.g. ZXi+ AT, SX(O), HTX, AX7 L", key="vehicle_variant")

inspection_date = date.today()
model_brand = MODEL_BRAND_MAP.get(make, make)
if model_brand == make and make not in {"Maruti", "Hyundai", "Honda", "Toyota", "Tata", "Mahindra", "Ford", "Renault", "Volkswagen", "BMW", "Audi", "Mercedes-Benz", "Skoda", "Nissan", "Kia", "MG", "Chevrolet", "Datsun", "Fiat", "Jeep", "Volvo", "Jaguar", "Other"}:
    model_brand = "Other"
if model_brand == "Other":
    st.info("This make is included in the India brand catalogue, but it was not a separate category in your original training data. The existing model will use its 'Other' brand bucket; the selected make/model/variant will still appear in the report.")


# =========================================================
# MULTI-FILE PHOTO + VIDEO UPLOADS
# =========================================================
st.markdown("---")
st.markdown("## 02 · Multi-angle inspection")
st.caption("Add multiple photos and clips in each section. Uploads stay in this Streamlit session; keep the tab open until you download the report.")

inspection_categories = [
    ("Front exterior", "Bonnet, bumper, grille, headlights and front glass"),
    ("Rear exterior", "Boot, rear bumper, tail lamps and rear glass"),
    ("Left side", "Doors, panels, windows and paint"),
    ("Right side", "Doors, panels, windows and paint"),
    ("Interior", "Seats, upholstery, steering and cabin"),
    ("Engine bay", "Engine compartment and visible components"),
    ("Tyres & wheels", "Tyre tread, sidewalls, rims and alloys"),
    ("Damage & scratches", "Close-up photos of dents, scratches, rust or cracks"),
    ("Dashboard & controls", "Odometer, warning lights and instrument cluster")
]
all_uploads = {}

for idx, (category, description) in enumerate(inspection_categories):
    with st.expander(f"📷 {category}", expanded=False):
        st.caption(description)
        left, right = st.columns(2)
        with left:
            photos = st.file_uploader(
                f"Add {category.lower()} photos", type=["jpg", "jpeg", "png", "webp"],
                accept_multiple_files=True, key=f"vybe_photos_{idx}", max_upload_size=500
            )
        with right:
            videos = st.file_uploader(
                f"Add {category.lower()} videos", type=["mp4", "mov", "avi", "mkv", "webm"],
                accept_multiple_files=True, key=f"vybe_videos_{idx}", max_upload_size=500
            )
        all_uploads[category] = {"photos": photos or [], "videos": videos or []}

        if photos:
            st.success(f"{len(photos)} photo(s) ready")
            image_cols = st.columns(3)
            for p_idx, photo in enumerate(photos):
                with image_cols[p_idx % 3]:
                    try:
                        st.image(photo.getvalue(), caption=photo.name, use_container_width=True)
                    except Exception:
                        st.warning(f"Preview unavailable for {photo.name}; it may be corrupted.")
        if videos:
            st.success(f"{len(videos)} video(s) ready")
            for v_idx, video in enumerate(videos):
                with st.expander(f"▶ {video.name} · {video.size / (1024 * 1024):.1f} MB", expanded=False):
                    st.video(video.getvalue())


total_photos = sum(len(x["photos"]) for x in all_uploads.values())
total_videos = sum(len(x["videos"]) for x in all_uploads.values())
covered_categories = sum(1 for x in all_uploads.values() if x["photos"] or x["videos"])
coverage = (covered_categories / len(inspection_categories) * 100) if inspection_categories else 0

st.markdown("### Upload overview")
m1, m2, m3 = st.columns(3)
m1.metric("Photos", total_photos)
m2.metric("Videos", total_videos)
m3.metric("Areas covered", f"{covered_categories}/{len(inspection_categories)}")
st.progress(coverage / 100)
st.caption(f"Media coverage: {coverage:.0f}% · This measures how many inspection areas contain media, not the car's condition or safety.")


# =========================================================
# AI-ASSISTED VISIBLE DAMAGE DETECTION
# Runs only when the user explicitly clicks the scan button.
# =========================================================
st.markdown("### AI damage detection")
st.caption(
    "Scans uploaded photos for visible dents, scratches, cracks, shattered glass, "
    "broken lamps and flat tyres. Results are assistive only and must be checked by a person."
)
damage_photo_entries = [
    (category, photo)
    for category, media in all_uploads.items()
    for photo in media["photos"]
]
if not damage_photo_entries:
    st.info("Upload at least one car photo to run the AI damage scan.")
else:
    st.caption(f"{len(damage_photo_entries)} photo(s) available · Up to 8 photos are scanned per run.")
    if st.button("✦ RUN AI DAMAGE SCAN", key="vybe_run_damage_scan"):
        scan_results = []
        try:
            with st.spinner("Loading the damage model and analysing photos..."):
                for category, photo in damage_photo_entries[:8]:
                    annotated_image, detections = scan_damage(photo.getvalue())
                    scan_results.append({
                        "category": category,
                        "filename": photo.name,
                        "annotated": annotated_image,
                        "detections": detections,
                    })
            st.session_state["vybe_damage_scan_results"] = scan_results
            st.success(f"Scan complete · {len(scan_results)} photo(s) analysed.")
        except Exception as exc:
            st.error(f"AI damage scan could not run: {exc}")
            st.caption("Your existing price prediction, uploads and PDF report remain separate from this optional scan.")

damage_scan_results = st.session_state.get("vybe_damage_scan_results", [])
if damage_scan_results:
    total_detections = sum(len(item["detections"]) for item in damage_scan_results)
    st.metric("Visible damage detections", total_detections)
    for item_index, item in enumerate(damage_scan_results):
        with st.expander(f"{item['category']} · {item['filename']}", expanded=(item_index == 0)):
            st.image(item["annotated"], caption="AI-marked image · review detections manually", use_container_width=True)
            if item["detections"]:
                for finding in item["detections"]:
                    st.write(f"**{finding['label']}** · {finding['confidence']:.0%} confidence")
            else:
                st.write("No damage detected above the selected confidence threshold. This does not prove the vehicle is damage-free.")
    if len(damage_photo_entries) > 8:
        st.caption("Only the first 8 uploaded photos were scanned in this run. Upload fewer photos or run a later scan for the remaining images.")


# =========================================================
# OPTIONAL VIDEO FRAME SAMPLING (FAST SEEK, CAPPED FRAMES)
# =========================================================
def sample_video_frames(video_file, interval_seconds=3, max_frames=8):
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("OpenCV is missing in this Python environment. Install it with: python -m pip install opencv-python") from exc

    extension = os.path.splitext(video_file.name)[1] or ".mp4"
    temp_path = None
    cap = None
    frame_images = []
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp:
            temp.write(video_file.getvalue())
            temp_path = temp.name
        cap = cv2.VideoCapture(temp_path)
        if not cap.isOpened():
            raise RuntimeError("The video could not be opened. Try an MP4 (H.264) file.")
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if not fps or fps <= 0 or not frame_count or frame_count <= 0:
            raise RuntimeError("Video duration/FPS could not be read. Try converting the clip to MP4.")
        duration = frame_count / fps
        timestamps = []
        t = 0.0
        while t < duration and len(timestamps) < max_frames:
            timestamps.append(t)
            t += interval_seconds
        for timestamp in timestamps:
            cap.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000)
            ok, frame = cap.read()
            if not ok:
                continue
            h, w = frame.shape[:2]
            if w > 1000:
                frame = cv2.resize(frame, (1000, max(1, int(h * 1000 / w))))
            ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
            if ok:
                frame_images.append(encoded.tobytes())
    finally:
        if cap is not None:
            cap.release()
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
    return frame_images


st.markdown("### Video frame sampler")
st.caption("Samples up to 8 still frames per selected clip. This helps you review footage; it is not automated damage detection.")
for cat_idx, (category, media) in enumerate(all_uploads.items()):
    if media["videos"]:
        video_labels = [f"{i + 1}. {v.name}" for i, v in enumerate(media["videos"])]
        selected_label = st.selectbox(f"Select a {category} clip", video_labels, key=f"vybe_frame_select_{cat_idx}")
        selected_idx = video_labels.index(selected_label)
        state_key = f"vybe_frames_{cat_idx}_{selected_idx}"
        if st.button(f"Extract preview frames · {category}", key=f"vybe_extract_{cat_idx}"):
            try:
                with st.spinner("Sampling video frames..."):
                    st.session_state[state_key] = sample_video_frames(media["videos"][selected_idx])
                if st.session_state[state_key]:
                    st.success(f"Ready: {len(st.session_state[state_key])} sample frame(s).")
                else:
                    st.warning("No readable frames were found in this clip.")
            except Exception as exc:
                st.error(f"Frame sampling failed: {exc}")
        if st.session_state.get(state_key):
            st.image(st.session_state[state_key], caption=[f"Sample {i + 1}" for i in range(len(st.session_state[state_key]))], width=210)


# =========================================================
# USED CAR PRICE PREDICTION
# Keep exact training feature names and feature schema.
# =========================================================
st.markdown("---")
st.markdown("## 03 · Resale value estimate")
st.caption("Your current trained model uses make bucket, age, kilometres, fuel, seller, transmission, ownership, seats, mileage, engine and power. Model/variant are recorded in the report but are not separate model inputs.")

with st.form("vybe_prediction_form"):
    st.markdown("#### Vehicle specifications")
    a, b, c = st.columns(3)
    with a:
        car_age = st.number_input("Car age (years)", min_value=0, max_value=50, value=max(0, date.today().year - int(manufacturing_year)), step=1)
        km_driven = st.number_input("Kilometres driven", min_value=0, value=50000, step=1000)
        fuel = st.selectbox("Fuel type", ["Petrol", "Diesel", "CNG", "LPG", "Electric"])
    with b:
        seller_type = st.selectbox("Seller type", ["Individual", "Dealer", "Trustmark Dealer"])
        transmission = st.selectbox("Transmission", ["Manual", "Automatic"])
        owner = st.selectbox("Previous owners", ["First Owner", "Second Owner", "Third Owner", "Fourth & Above Owner", "Test Drive Car"])
    with c:
        seats = st.selectbox("Seats", [2, 4, 5, 6, 7, 8, 9, 10], index=2)
        mileage_num = st.number_input("Mileage", min_value=0.1, max_value=100.0, value=18.0, step=0.5)
        mileage_unit = st.selectbox("Mileage unit", ["kmpl", "km/kg"])
        engine_cc = st.number_input("Engine capacity (cc)", min_value=50, max_value=10000, value=1200, step=50)
        max_power_bhp = st.number_input("Maximum power (bhp)", min_value=1.0, max_value=2000.0, value=80.0, step=1.0)
    predict_clicked = st.form_submit_button("✦ ANALYSE & ESTIMATE VALUE", disabled=(model is None))

if predict_clicked and model is not None:
    features = pd.DataFrame([{
        "brand": model_brand,
        "car_age": int(car_age),
        "km_driven": int(km_driven),
        "fuel": fuel,
        "seller_type": seller_type,
        "transmission": transmission,
        "owner": owner,
        "seats": int(seats),
        "mileage_num": float(mileage_num),
        "mileage_unit": mileage_unit,
        "engine_cc": int(engine_cc),
        "max_power_bhp": float(max_power_bhp)
    }])
    try:
        estimated_price = float(model.predict(features)[0])
        if not pd.notna(estimated_price):
            raise ValueError("The model returned an invalid number.")
        if estimated_price < 0:
            estimated_price = 0.0
        segment = "Budget" if estimated_price <= 300000 else ("Mid-Range" if estimated_price <= 550000 else "Premium")
        st.session_state["vybe_prediction"] = {
            "price": estimated_price, "segment": segment, "make": make,
            "model": vehicle_model or "Not provided", "variant": vehicle_variant or "Not provided",
            "model_brand_bucket": model_brand, "age": int(car_age), "km": int(km_driven),
            "fuel": fuel, "transmission": transmission, "owner": owner,
            "seats": int(seats), "mileage": float(mileage_num), "mileage_unit": mileage_unit,
            "engine_cc": int(engine_cc), "power": float(max_power_bhp)
        }
    except Exception as exc:
        st.error(f"Valuation failed: {exc}")

prediction = st.session_state.get("vybe_prediction")
if prediction:
    st.markdown("### Your estimate")
    st.markdown(f"""
    <div class="vybe-result">
      <div class="vybe-kicker">ESTIMATED RESALE VALUE</div>
      <div class="vybe-price">₹{prediction['price']:,.0f}</div>
      <div style="color:{muted};font-weight:700">{prediction['segment']} segment · Model-generated estimate</div>
      <div style="margin-top:12px;color:{text}">{prediction['make']} {prediction['model']} · {prediction['variant']}</div>
    </div>
    """, unsafe_allow_html=True)
    st.caption("This is an estimate from the existing trained dataset/model, not a dealer quote or a live market valuation.")



# =========================================================
# CONDITION REVIEW + ASKING-PRICE COMPARISON
# Local/offline assessment: user-confirmed observations + image
# quality screening. This does NOT claim automated damage detection.
# =========================================================
st.markdown("---")
st.markdown("## 04 · Condition & deal analysis")
st.caption(
    "Review the uploaded media and record what is visibly present. "
    "This offline version checks photo readability and combines your inspection ratings; "
    "it does not independently diagnose dents, paintwork, engine health or accident history."
)

condition_options = {
    "Not inspected": None,
    "Excellent": 5,
    "Good": 4,
    "Average": 3,
    "Poor": 2,
    "Very poor": 1,
}
condition_areas = [
    "Front exterior", "Rear exterior", "Left side", "Right side",
    "Interior", "Engine bay (visual only)", "Tyres & wheels",
    "Dashboard & controls",
]
grade_cols = st.columns(4)
condition_grades = {}
for i, area in enumerate(condition_areas):
    with grade_cols[i % 4]:
        condition_grades[area] = st.selectbox(
            area, list(condition_options.keys()), index=0,
            key=f"vybe_grade_{i}"
        )

findings = st.multiselect(
    "Visible issues noticed during your review",
    [
        "Scratches", "Dents", "Paint mismatch / repaint suspected",
        "Rust / corrosion", "Cracked glass or lights", "Tyre wear",
        "Torn / worn upholstery", "Dashboard warning light",
        "Fluid leak visible", "Missing / broken trim", "None noticed",
        "Unable to assess from photos",
    ],
    key="vybe_visible_findings",
)
inspection_notes = st.text_area(
    "Inspection notes",
    placeholder="Add details such as location of damage, service records checked, test-drive observations...",
    key="vybe_inspection_notes",
)

grade_values = [
    condition_options[v] for v in condition_grades.values()
    if condition_options[v] is not None
]
condition_score = (
    round(sum(grade_values) / (5 * len(grade_values)) * 100)
    if grade_values else None
)
if condition_score is not None:
    if condition_score >= 85:
        condition_label = "Excellent (user-rated)"
    elif condition_score >= 70:
        condition_label = "Good (user-rated)"
    elif condition_score >= 50:
        condition_label = "Average (user-rated)"
    else:
        condition_label = "Needs attention (user-rated)"
    st.metric("Visible condition score", f"{condition_score}/100", condition_label)
    st.caption("Score is calculated from the condition ratings you selected, not an AI diagnosis.")
else:
    condition_label = "Not enough inspection ratings"
    st.info("Rate at least one inspection area to calculate a condition score.")

asking_price = st.number_input(
    "Seller's asking price (₹)",
    min_value=0, max_value=100000000, value=0, step=10000,
    help="Enter 0 if the seller has not quoted a price.",
    key="vybe_asking_price",
)
deal_verdict = "Not available — generate a model estimate and enter an asking price"
deal_gap = None
if prediction and asking_price > 0:
    deal_gap = asking_price - prediction["price"]
    ratio = asking_price / max(prediction["price"], 1)
    if ratio <= 0.95:
        deal_verdict = "Potentially below model estimate"
    elif ratio <= 1.05:
        deal_verdict = "Close to model estimate"
    else:
        deal_verdict = "Above model estimate — negotiate"
    d1, d2, d3 = st.columns(3)
    d1.metric("Seller asking price", f"₹{asking_price:,.0f}")
    d2.metric("Model estimate", f"₹{prediction['price']:,.0f}")
    d3.metric("Price comparison", deal_verdict)
    st.caption(
        "This compares the seller's quote with your existing ML model estimate only. "
        "It is not a live market check, independent appraisal or guarantee of a good deal."
    )

# Basic photo-readability screening, not damage recognition.
def photo_readability(photo_bytes):
    try:
        image = PILImage.open(BytesIO(photo_bytes)).convert("L")
        image.thumbnail((500, 500))
        import numpy as np
        pixels = np.asarray(image, dtype="float32")
        brightness = float(pixels.mean())
        sharpness = float(pixels.var())
        if brightness < 35:
            label = "Too dark — retake in better light"
        elif brightness > 225:
            label = "Overexposed — reduce glare"
        elif sharpness < 120:
            label = "Possibly blurry — retake steadily"
        else:
            label = "Usable image clarity"
        return label
    except Exception:
        return "Could not assess image readability"

photo_checks = []
for category, media in all_uploads.items():
    for photo in media["photos"]:
        photo_checks.append((category, photo.name, photo_readability(photo.getvalue())))
if photo_checks:
    with st.expander("Photo readability checks", expanded=False):
        st.caption("These checks assess lighting and sharpness only; they do not identify vehicle damage.")
        for category, filename, result in photo_checks:
            st.write(f"**{category} · {filename}** — {result}")

st.markdown("### What still needs a physical check?")
st.warning(
    "Remaining vehicle life, engine/gearbox health, structural accident damage, "
    "odometer authenticity and roadworthiness cannot be confirmed from ordinary photos/videos. "
    "Check service records, run an OBD scan and get an independent mechanic inspection."
)

# =========================================================
# PDF REPORT GENERATION (CUSTOMER + MEDIA + PREDICTION + PHOTOS)
# =========================================================
def build_pdf_report():
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm, topMargin=15*mm, bottomMargin=15*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="VybeTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=22, leading=26, alignment=TA_CENTER, textColor=colors.HexColor("#30451F"), spaceAfter=5))
    styles.add(ParagraphStyle(name="VybeSub", parent=styles["Normal"], fontSize=9, leading=13, alignment=TA_CENTER, textColor=colors.HexColor("#65715D"), spaceAfter=14))
    styles.add(ParagraphStyle(name="VybeHead", parent=styles["Heading2"], fontSize=12, leading=15, textColor=colors.HexColor("#30451F"), spaceBefore=12, spaceAfter=6))
    styles.add(ParagraphStyle(name="VybeSmall", parent=styles["BodyText"], fontSize=8, leading=11, textColor=colors.HexColor("#333333")))
    story = [Paragraph("VYBE CAR LAB", styles["VybeTitle"]), Paragraph("USED CAR VALUATION & MEDIA INSPECTION REPORT", styles["VybeSub"])]
    story.append(Paragraph("Customer & vehicle details", styles["VybeHead"]))
    pred = st.session_state.get("vybe_prediction")
    details = [
        ["Customer", customer_name or "Not provided", "Inspection date", inspection_date.isoformat()],
        ["Registration", registration_number or "Not provided", "Year", str(manufacturing_year)],
        ["Make", make, "Model", vehicle_model or "Not provided"],
        ["Variant", vehicle_variant or "Not provided", "Theme", theme]
    ]
    t = Table(details, colWidths=[25*mm, 58*mm, 25*mm, 58*mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#F0F4EC")),
        ("TEXTCOLOR", (0,0), (0,-1), colors.HexColor("#30451F")),
        ("TEXTCOLOR", (2,0), (2,-1), colors.HexColor("#30451F")),
        ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#D4DDCC")),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTNAME", (2,0), (2,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8), ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("LEFTPADDING", (0,0), (-1,-1), 7), ("RIGHTPADDING", (0,0), (-1,-1), 7),
        ("TOPPADDING", (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 7)
    ]))
    story.append(t)

    story.append(Paragraph("Inspection media summary", styles["VybeHead"]))
    story.append(Paragraph(f"Photos: {total_photos} &nbsp;&nbsp; | &nbsp;&nbsp; Videos: {total_videos} &nbsp;&nbsp; | &nbsp;&nbsp; Areas covered: {covered_categories}/{len(inspection_categories)} ({coverage:.0f}%)", styles["VybeSmall"]))
    rows = [["Inspection area", "Photos", "Videos", "Uploaded filenames"]]
    for cat, media in all_uploads.items():
        names = [f.name for f in media["photos"]] + [f.name for f in media["videos"]]
        names_text = ", ".join(names) if names else "No files"
        rows.append([cat, str(len(media["photos"])), str(len(media["videos"])), Paragraph(xml_escape(names_text), styles["VybeSmall"])])
    media_table = Table(rows, colWidths=[38*mm, 17*mm, 17*mm, 94*mm], repeatRows=1)
    media_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#30451F")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 7), ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#D4DDCC")),
        ("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING", (0,0), (-1,-1), 5),
        ("RIGHTPADDING", (0,0), (-1,-1), 5), ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5)
    ]))
    story.append(media_table)

    if pred:
        story.append(Paragraph("Machine-learning valuation", styles["VybeHead"]))
        valuation = [
            ["Estimated resale value", f"INR {pred['price']:,.0f}"],
            ["Price segment", pred["segment"]], ["Fuel / transmission", f"{pred['fuel']} / {pred['transmission']}"],
            ["Age / kilometres", f"{pred['age']} years / {pred['km']:,} km"],
            ["Engine / power", f"{pred['engine_cc']} cc / {pred['power']} bhp"],
            ["Model brand bucket", pred["model_brand_bucket"]]
        ]
        vt = Table(valuation, colWidths=[55*mm, 111*mm])
        vt.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#F0F4EC")),
            ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
            ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#D4DDCC")),
            ("FONTSIZE", (0,0), (-1,-1), 8), ("PADDING", (0,0), (-1,-1), 6)
        ]))
        story.append(vt)


    story.append(Paragraph("Condition review & price comparison", styles["VybeHead"]))
    cond_rows = [["Inspection area", "User rating"]]
    for area, grade in condition_grades.items():
        cond_rows.append([area, grade])
    cond_table = Table(cond_rows, colWidths=[75*mm, 91*mm], repeatRows=1)
    cond_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#30451F")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#D4DDCC")),
        ("FONTSIZE", (0,0), (-1,-1), 8), ("PADDING", (0,0), (-1,-1), 5),
    ]))
    story.append(cond_table)

    damage_results_for_pdf = st.session_state.get("vybe_damage_scan_results", [])
    if damage_results_for_pdf:
        story.append(Paragraph("AI-assisted visible damage scan", styles["VybeHead"]))
        story.append(Paragraph(
            "Automated visual suggestions only; all findings require human verification. "
            "No detection is not proof that the vehicle is damage-free.",
            styles["VybeSmall"]
        ))
        for item in damage_results_for_pdf:
            if item["detections"]:
                summary = ", ".join(
                    f"{finding['label']} ({finding['confidence']:.0%})"
                    for finding in item["detections"]
                )
            else:
                summary = "No damage detected above the confidence threshold"
            story.append(Paragraph(
                f"<b>{xml_escape(item['category'])} · {xml_escape(item['filename'])}:</b> {xml_escape(summary)}",
                styles["VybeSmall"]
            ))
    score_text = f"{condition_score}/100 ({condition_label})" if condition_score is not None else condition_label
    story.append(Spacer(1, 5))
    story.append(Paragraph(f"<b>Visible condition score:</b> {xml_escape(score_text)}", styles["VybeSmall"]))
    story.append(Paragraph(f"<b>Visible issues recorded:</b> {xml_escape(', '.join(findings) if findings else 'None recorded')}", styles["VybeSmall"]))
    story.append(Paragraph(f"<b>Seller asking price:</b> {'INR ' + format(asking_price, ',.0f') if asking_price > 0 else 'Not provided'}", styles["VybeSmall"]))
    story.append(Paragraph(f"<b>Price comparison:</b> {xml_escape(deal_verdict)}", styles["VybeSmall"]))
    if inspection_notes:
        story.append(Paragraph(f"<b>Inspection notes:</b> {xml_escape(inspection_notes)}", styles["VybeSmall"]))
    if photo_checks:
        story.append(Paragraph("Photo readability (lighting/sharpness only)", styles["VybeHead"]))
        for cat, filename, result in photo_checks:
            story.append(Paragraph(
                f"{xml_escape(cat)} · {xml_escape(filename)}: {xml_escape(result)}",
                styles["VybeSmall"]
            ))
    story.append(Paragraph(
        "Condition ratings and visible issues are user-entered observations. Photo readability is a basic offline "
        "lighting/sharpness check, not AI damage detection. Price comparison uses the existing ML estimate, not live "
        "market listings. A mechanic inspection is required for engine health, structural damage, safety and remaining life.",
        styles["VybeSmall"]
    ))

    # Include up to two uploaded images per inspection area to keep PDF size practical.
    image_items = []
    for cat, media in all_uploads.items():
        for photo in media["photos"][:2]:
            try:
                source = PILImage.open(BytesIO(photo.getvalue())).convert("RGB")
                source.thumbnail((900, 650))
                image_buffer = BytesIO()
                source.save(image_buffer, format="JPEG", quality=78, optimize=True)
                image_buffer.seek(0)
                image_items.append((cat, photo.name, image_buffer))
            except Exception:
                continue
    if image_items:
        story.append(Paragraph("Selected inspection photos", styles["VybeHead"]))
        for cat, filename, img_buffer in image_items:
            photo_flowable = RLImage(img_buffer, width=72*mm, height=52*mm, kind="proportional")
            story.append(KeepTogether([Paragraph(f"{cat} · {filename}", styles["VybeSmall"]), photo_flowable, Spacer(1, 4*mm)]))

    story.append(Spacer(1, 8))
    story.append(Paragraph("Important: Condition ratings are user-entered observations. Photo checks assess lighting/sharpness only and do not detect damage. This app cannot diagnose mechanical faults, accident history, remaining vehicle life or roadworthiness. The price is an estimate from supplied vehicle features and the existing trained model; it is not a live market offer.", styles["VybeSmall"]))
    doc.build(story)
    output.seek(0)
    return output.getvalue()


# =========================================================
# REPORT DOWNLOAD
# =========================================================
st.markdown("---")
st.markdown("## 05 · Export your report")
st.caption("The PDF includes valuation, your condition review, asking-price comparison, photo readability checks, notes and selected photos.")
try:
    pdf_data = build_pdf_report()
    st.download_button(
        "↓ Download VYBE inspection report (PDF)",
        data=pdf_data,
        file_name=f"VYBE_CarLab_Report_{date.today().isoformat()}.pdf",
        mime="application/pdf",
        key="vybe_pdf_download",
        use_container_width=True
    )
    st.success(f"Report is ready · {len(pdf_data) / 1024:.0f} KB")
except Exception as exc:
    st.error(f"PDF generation failed: {exc}")

st.markdown("---")
st.markdown(f"<div style='text-align:center;color:{muted};font-size:12px;letter-spacing:1px'>VYBE CAR LAB · MADE FOR THE NEXT-GEN CAR SCENE ✦</div>", unsafe_allow_html=True)
