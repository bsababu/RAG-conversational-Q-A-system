FROM python:3.11-slim

WORKDIR /app

# Ensure /tmp exists and is writable
RUN mkdir -p /tmp && chmod 1777 /tmp

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN python -m pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Expose port
EXPOSE 8001

# Copy and enable entrypoint
COPY entrypoint.sh .
RUN chmod +x ./entrypoint.sh

# Run the service via entrypoint (entrypoint will exec the CMD)
ENTRYPOINT ["./entrypoint.sh"]
CMD ["python", "main.py"]

