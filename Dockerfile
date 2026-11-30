# This file tells Docker how to build the "box" that runs our project
FROM python:3.11-slim

WORKDIR /app

# first install the libraries
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# then copy our code
COPY . .

# when the box starts, run the generator and then the checker
CMD ["sh", "-c", "python generate.py --n 50 --seed 42 --out output && python check.py --out output"]