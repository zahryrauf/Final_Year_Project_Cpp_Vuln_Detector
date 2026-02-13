from flask import Flask, render_template, redirect

app = Flask(__name__)

SERVICES = [
    {"name": "Generator", "port": 5000, "desc": "Generate vulnerable code snippets."},
    {"name": "Trainer", "port": 7860, "desc": "Train models on code datasets."},
    {"name": "Detector", "port": 7861, "desc": "Detect vulnerabilities in code."},
]

@app.route('/')
def index():
    return render_template('index.html', services=SERVICES)

@app.route('/open/<service>')
def open_service(service):
    port = next((s['port'] for s in SERVICES if s['name'] == service), None)
    if port:
        return redirect(f'http://localhost:{port}/')
    return redirect('/')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=3000, debug=False)
