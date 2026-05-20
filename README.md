# Advanced Typing Speed Tester

This workspace now includes two typing tester apps:

- `app.py` — a Flask web typing tester with difficulty levels, leaderboard, and browser UI.
- `advanced_typing.py` — a desktop typing speed tester with a modern UI, live WPM, analytics, sound effects, and local multiplayer support.

## Advanced Desktop App Features

- Modern `customtkinter` UI with dark, neon, and responsive themes
- Live WPM counter and accuracy updates every second
- Real-time mistake highlighting using `Text` widget tags
- Performance analytics with `matplotlib` graphs and keyboard heatmap
- AI-style paragraph generation placeholder
- Typing modes including Practice, Timed 30s, Timed 60s, Zen, Sudden Death, Quote, and Code
- Programming typing mode for Python, Java, and SQL
- Local multiplayer race support using `socket` and `threading`
- Gamification with XP, levels, achievements, and daily streaks
- Improvement prediction and practice word suggestions using `pandas` and `scikit-learn`
- SQLite leaderboard and daily practice stats
- Sound effects with `pygame.mixer`
- Optional `PyQt5` paragraph preview window

## Run the desktop app

1. Create a virtual environment:
   ```bash
   python -m venv env
   env\Scripts\activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Start the desktop app:
   ```bash
   python advanced_typing.py
   ```

4. If `PyQt5` is installed, use the "PyQt Preview" button to view the current paragraph in a separate window.

## MySQL / SQLite

- The app uses SQLite by default and stores data in `typing_tester.db`.
- If you want to connect to MySQL, add credentials in `config.py` and install `mysql-connector-python`.

## Notes

- `advanced_typing.py` is the new advanced app entrypoint.
- The existing Flask app remains available in `app.py` for browser-based testing.
