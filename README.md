# VYBE Car Lab

A Streamlit application for used-car resale value estimation and inspection-media reporting.

## Project structure

```
Machine-Learning-Project-/
├── notebooks/
│   └── used_car_price_model.pkl
├── web_app/
│   ├── app.py
│   └── requirements.txt
└── README.md
```

## Run locally

Install the packages listed in `web_app/requirements.txt`, then run:

```bash
cd web_app
python -m streamlit run app.py
```

The trained model is loaded from `../notebooks/used_car_price_model.pkl`.

## Scope and limitations

The trained model estimates resale price from structured vehicle specifications. Uploaded photos and videos are included for visual review and in the PDF report; the current app does not automatically detect damage, mechanical faults, accident history, or roadworthiness.

The model is trained on a historical used-car dataset. Its estimate is not a dealer quote or guaranteed live market value.
