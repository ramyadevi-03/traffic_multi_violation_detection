---
title: TrafficGuard AI
emoji: 🚦
colorFrom: red
colorTo: blue
sdk: streamlit
app_file: system/app.py
pinned: false
---

# 🚦 AI Traffic Safety System

An AI-powered multi-violation traffic risk analyzer and safe routing engine designed for urban safety monitoring.

## 🚀 How to Host for FREE (Hugging Face)

As a student, you can host this project for free on Hugging Face Spaces:

1. **Create a Space**: Go to [huggingface.co/new-space](https://huggingface.co/new-space).
2. **Name it**: Give your project a name (e.g., `traffic-safety-ai`).
3. **Select SDK**: Choose **Streamlit**.
4. **Upload Files**: You can either:
   - Push this entire directory to the repository Hugging Face provides.
   - Or upload the files directly via the browser (not recommended for large models, use `git lfs` if needed).
5. **Wait for Build**: Hugging Face will automatically detect `requirements.txt` and `app.py`, install everything, and launch your app.

## 🛠 Local Performance Optimizations

We have implemented several optimizations to make the app run faster:
- **Pre-calculated Graph Weights**: The city's risk map is now calculated once at startup instead of every time you search for a route.
- **KDTree Spatial Lookup**: Calculating route safety risks now uses an $O(N \log M)$ algorithm, making it near-instant.
- **Root Entry Bridge**: An `app.py` in the root folder makes it compatible with all modern hosting providers.

## 📦 Requirements
Ensure you have the updated `requirements.txt` which now includes `scipy` and `osmnx`.

---
*Created for Traffic Safety Research and Educational Purposes.*
