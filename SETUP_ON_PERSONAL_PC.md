# Run this on your personal PC (real Mistral)

Your company laptop blocks the Mistral API (Cisco Umbrella). A personal machine
on a normal network will work.

## Steps

1. Unzip this folder anywhere.

2. Install Python 3.9+ if needed:  https://www.python.org/downloads/
   Check:  `python3 --version`   (on Windows use `python --version`)

3. Open a terminal in this folder and install dependencies:
   ```
   pip install -r requirements.txt
   ```

4. Create the `.env` file with your Mistral key (the zip does NOT include it):
   ```
   cp .env.example .env
   ```
   Then open `.env` and set:
   ```
   MISTRAL_API_KEY=your_real_key
   USE_MOCK=false
   ```
   (Rotate your key in the Mistral console first if it was ever shared.)

5. Run the evaluation against real Mistral:
   ```
   python3 -m eval.harness
   ```

6. Or launch the web app:
   ```
   python3 webapp.py
   ```
   then open http://127.0.0.1:5000  (stop with Ctrl+C)

## Notes
- Windows: use `python` instead of `python3`.
- To run WITHOUT a key (rule-based mock, still fully functional for a demo),
  set `USE_MOCK=true` in `.env`.
- Expect the real model to score slightly differently from the mock — that is
  the true test the eval harness exists to measure.
