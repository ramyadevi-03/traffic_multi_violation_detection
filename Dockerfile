# Use the official Python image
FROM python:3.9-slim

# Install system dependencies (for GIS mapping)
RUN apt-get update && apt-get install -y \
    libgdal-dev \
    libproj-dev \
    binutils \
    libgeos-dev \
    && rm -rf /var/lib/apt/lists/*

# Set the working directory
WORKDIR /app

# Copy the requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application
COPY . .

# Expose the Streamlit port (7860 is the default for Spaces)
EXPOSE 7860

# Command to run the application from the root
CMD ["streamlit", "run", "system/app.py", "--server.port=7860", "--server.address=0.0.0.0"]
