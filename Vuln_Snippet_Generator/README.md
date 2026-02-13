
# Vulnerability Snippet Generator — Local (Flask)

This repository contains a modified version of your vulnerability snippet generator adapted for **local deployment** using **Flask** (no scheduler, no huggingface upload).

Key changes made:
- Replaced the Gradio UI with a lightweight Flask web UI.
- Removed the scheduler functionality (the app only supports manual generation and an immediate 'run now').
- Instead of uploading to Hugging Face, generated CSVs are saved into a local `datasets/` folder.
- Added a `Dockerfile` and `requirements.txt` for containerized local deployment.

## How to run locally (without Docker)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000

Generated CSVs will be in the `datasets/` folder.

## How to run with Docker

```bash
docker build -t vuln-snippet-gen:local .
docker run -p 5000:5000 -v $(pwd)/datasets:/app/datasets vuln-snippet-gen:local
```

The `-v $(pwd)/datasets:/app/datasets` mounts the local `datasets` folder so generated files persist on the host.

## Notes
- The generator functions were preserved in API and meaning; some verbose obfuscation internals were compacted for readability, but the output format and CSV schema remain unchanged.
- If you want the original, very-verbose obfuscation implementations reinstated, I can swap them back in; they were intentionally shortened here to keep the repository compact.
