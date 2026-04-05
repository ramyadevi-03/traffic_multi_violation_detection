from huggingface_hub import HfApi
import os

api = HfApi()

TOKEN = os.environ.get("HF_TOKEN")
REPO_ID = "ramyadeviramesh-03/traffic_multi_violation_detection"

print(f"🚀 Starting high-speed upload to {REPO_ID}...")

# Upload the entire folder, ignoring local junk
try:
    api.upload_folder(
        folder_path=".",
        repo_id=REPO_ID,
        repo_type="space",
        token=TOKEN,
        ignore_patterns=[
            "venv/*", 
            ".git/*", 
            "__pycache__/*", 
            ".ipynb_checkpoints/*",
            "*.pyc"
        ]
    )
    print("✅ Upload successful! Your Space is now building.")
except Exception as e:
    print(f"❌ Upload failed: {str(e)}")
