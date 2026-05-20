from flask import Flask, render_template, jsonify, request
from datetime import datetime
from random import choice

app = Flask(__name__)
leaderboard = []

paragraphs = {
    "easy": [
        "The quick fox jumps over the lazy dog. Typing fast helps you learn more words quickly.",
        "Bright stars shine in the night sky. Every day brings a new chance to improve your speed.",
        "Simple sentences help new typists build confidence. Practice often and enjoy the rhythm."
    ],
    "medium": [
        "Every time you type, your fingers learn the flow of the keyboard. Accuracy and speed are a balanced pair.",
        "A good typing test measures both speed and precision. Focus on the words and let the rhythm grow.",
        "Typing practice helps your brain, your hands, and your rhythm. Keep going and the numbers will rise."
    ],
    "hard": [
        "Technology changes quickly, but a steady typing habit gives you confidence across devices and platforms.",
        "Advanced typists track progress through speed, accuracy, and consistency. Challenging passages build stronger skills.",
        "Complex sentences with punctuation, long words, and fast transitions make the hardest typing tests more rewarding."
    ]
}

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/paragraph")
def get_paragraph():
    level = request.args.get("level", "medium")
    if level not in paragraphs:
        level = "medium"
    text = choice(paragraphs[level])
    return jsonify({"paragraph": text, "level": level})

@app.route("/api/leaderboard", methods=["GET", "POST"])
def get_leaderboard():
    if request.method == "POST":
        data = request.get_json(silent=True)
        if not data:
            return jsonify({"error": "Missing JSON payload"}), 400
        entry = {
            "name": data.get("name", "Anonymous")[:20],
            "wpm": round(float(data.get("wpm", 0)), 1),
            "accuracy": round(float(data.get("accuracy", 0)), 1),
            "time": round(float(data.get("time", 0)), 1),
            "mode": data.get("mode", "practice"),
            "when": datetime.utcnow().isoformat() + "Z"
        }
        leaderboard.append(entry)
        leaderboard.sort(key=lambda item: (-item["wpm"], -item["accuracy"], item["time"]))
        del leaderboard[20:]
        return jsonify({"status": "saved", "entry": entry})

    return jsonify({"scores": leaderboard})

if __name__ == "__main__":
    app.run(debug=True, port=5000)
