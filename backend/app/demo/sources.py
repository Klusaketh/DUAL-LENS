"""Small invented source code for some demo projects, as if it had been read from their repositories.

Two teams built their message queue from the same tutorial and only changed the names. So the similarity check has
something to show, and the organizer learns that such a pair can be harmless.
"""

from app.files.archive import EntryStatus
from app.pipeline.listing import ListedFile, summarise

_QUEUE = '''"""Sends messages again until the receiver has confirmed them."""

import time
from collections import deque


class AlertQueue:
    def __init__(self, sender, max_attempts=5):
        self.sender = sender
        self.max_attempts = max_attempts
        self.waiting = deque()
        self.failed = []

    def add(self, room, text, priority="normal"):
        entry = {"room": room, "text": text, "attempts": 0, "next_try": time.time()}
        if priority == "high":
            self.waiting.appendleft(entry)
        else:
            self.waiting.append(entry)
        return entry

    def run_once(self):
        for _ in range(len(self.waiting)):
            entry = self.waiting.popleft()
            if entry["next_try"] > time.time():
                self.waiting.append(entry)
                continue
            try:
                self.sender.send(entry["room"], entry["text"])
            except ConnectionError as error:
                entry["attempts"] += 1
                if entry["attempts"] >= self.max_attempts:
                    self.failed.append((entry, str(error)))
                else:
                    entry["next_try"] = time.time() + 2 ** entry["attempts"]
                    self.waiting.append(entry)
'''
_RENAMED = (("AlertQueue", "MailBox"), ("max_attempts", "limit"), ("attempts", "tries"), ("next_try", "due"), ("waiting", "letters"),
            ("failed", "broken"), ("entry", "letter"), ("room", "owner"), ("sender", "mailer"), ("run_once", "deliver"),
            ("Sends messages again until the receiver has confirmed them.", "Tells owners about new matches."))


def _with_other_names(text: str) -> str:
    for old, new in _RENAMED:
        text = text.replace(old, new)
    return text


SOURCES: dict[str, dict[str, str]] = {
    "Smart Campus Energy Monitor": {
        "README.md": '''# Smart Campus Energy Monitor

Small sensor boards send the power use of every room. The server compares it with the timetable.

## Start
1. `pip install -r requirements.txt`
2. `uvicorn server.main:app`
''',
        "requirements.txt": "fastapi==0.116.1\npaho-mqtt==2.1.0\npsycopg==3.2.9\n",
        ".env.example": "MQTT_HOST=localhost\nMQTT_PASSWORD=Campus-Demo-2026\n",
        "server/main.py": '''from fastapi import FastAPI

from server.rules import is_waste
from server.store import latest_reading, readings_of

app = FastAPI(title="Energy monitor")


@app.get("/rooms/{room}/readings")
def readings(room: str, hours: int = 24):
    return [{"at": row.at, "watt": row.watt} for row in readings_of(room, hours)]


@app.get("/rooms/{room}/state")
def state(room: str):
    row = latest_reading(room)
    return {"room": room, "watt": row.watt, "waste": is_waste(room, row.watt, row.at)}
''',
        "server/rules.py": '''from datetime import timedelta

from server.timetable import next_class

STANDBY_WATT = 40


def is_waste(room, watt, at):
    """Power is used, no class is running, and none starts in the next 30 minutes."""
    if watt <= STANDBY_WATT:
        return False
    lesson = next_class(room, at)
    return lesson is None or lesson.start - at > timedelta(minutes=30)
''',
        "server/alerts.py": _QUEUE,
        "tests/test_rules.py": '''from datetime import datetime

from server.rules import is_waste


def test_standby_is_no_waste():
    assert not is_waste("B-101", 35, datetime(2026, 11, 2, 18, 0))
''',
        "db/schema.sql": "CREATE TABLE readings (\n    room text NOT NULL,\n    at timestamptz NOT NULL,\n    watt numeric(8, 1) NOT NULL,\n    PRIMARY KEY (room, at)\n);\n",
    },
    "Campus Lost and Found AI": {
        "README.md": "# Campus Lost and Found\n\nCompares photos of lost and found items. Start it with `flask run`.\n",
        "requirements.txt": "flask==3.1.1\ntorch==2.8.0\npillow==11.3.0\n",
        "app.py": '''from flask import Flask, jsonify, request

from matcher import best_matches
from messages import MailBox

app = Flask(__name__)
box = MailBox(app.config.get("MAILER"))


@app.route("/items/<int:item_id>/matches")
def matches(item_id):
    return jsonify([{"item": found, "score": round(value, 2)} for found, value in best_matches(item_id, 5)])


@app.route("/claims", methods=["POST"])
def claim():
    data = request.get_json()
    if not data.get("hidden_detail"):
        return jsonify(error="Describe a detail that is not visible in the photo"), 400
    box.add(data["owner"], "Your claim was received")
    return jsonify(status="waiting"), 201
''',
        "matcher.py": '''import torch

from photos import embedding_of, found_items


def best_matches(item_id, count):
    wanted = embedding_of(item_id)
    scores = [(other, torch.cosine_similarity(wanted, embedding_of(other), dim=0).item()) for other in found_items()]
    return sorted(scores, key=lambda pair: pair[1], reverse=True)[:count]
''',
        "messages.py": _with_other_names(_QUEUE),
    },
    "Crop Disease Scanner": {
        "README.md": "# Crop Disease Scanner\n\nTrains a small image classifier and converts it for the phone.\n",
        "model/train.py": '''import tensorflow as tf

IMAGE_SIZE = 224


def load(folder, training):
    data = tf.keras.utils.image_dataset_from_directory(folder, image_size=(IMAGE_SIZE, IMAGE_SIZE), batch_size=32)
    if training:
        turn = tf.keras.layers.RandomRotation(0.1)
        data = data.map(lambda images, labels: (turn(images, training=True), labels))
    return data.prefetch(tf.data.AUTOTUNE)


base = tf.keras.applications.MobileNetV3Small(include_top=False, pooling="avg")
base.trainable = False
model = tf.keras.Sequential([base, tf.keras.layers.Dropout(0.2), tf.keras.layers.Dense(6, activation="softmax")])
model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
model.fit(load("leaves/train", True), validation_data=load("leaves/check", False), epochs=12)
open("scanner.tflite", "wb").write(tf.lite.TFLiteConverter.from_keras_model(model).convert())
''',
        "model/labels.csv": "id,name\n0,healthy tomato\n1,early blight\n2,late blight\n3,healthy chilli\n4,leaf curl\n5,anthracnose\n",
    },
}
# Files that are in the repository, but are never read. The list of files names them with a reason.
_OTHERS = {
    "Smart Campus Energy Monitor": [("docs/wiring.png", EntryStatus.UNSUPPORTED, "an image: reading text from images (OCR) is not approved", 184_320)],
    "Campus Lost and Found AI": [(f"web/node_modules/package{number}/index.js", EntryStatus.SKIPPED, "installed packages", 4_096)
                                 for number in range(212)],
    "Crop Disease Scanner": [("scanner.tflite", EntryStatus.UNSUPPORTED, "a trained model or stored data, never loaded", 4_404_019)],
}


def listing(title: str) -> list[dict]:
    read = [ListedFile(path, EntryStatus.ACCEPTED, "", len(text.encode())) for path, text in SOURCES[title].items()]
    return summarise(read + [ListedFile(*other) for other in _OTHERS[title]])
