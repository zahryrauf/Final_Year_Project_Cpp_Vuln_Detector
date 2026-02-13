# C++ Snippet Vulnerability Detector

This project is a multi-component system for detecting vulnerabilities in C++ code snippets using machine learning and data analysis. It includes a web frontend, model training, vulnerability detection, and dataset management.

## Project Structure

- **frontend_flask/**: Flask-based web frontend for user interaction.
- **MFRL_Trainer/**: Scripts and models for training machine learning models on vulnerability datasets.
- **Vuln_Snippet_Generator/**: Tools for generating and cleaning C++ code snippet datasets.
- **Vulnerability_Detector/**: Scripts for detecting vulnerability types in code snippets.
- **Testing Real Datasets/**: Contains real and test datasets in CSV format.
- **Uploaded_Trained_Models/**: Pre-trained model files for use in detection and training.

## Getting Started

### 1. Prerequisites
- [Docker](https://www.docker.com/) (recommended for easy setup)
- Python 3.8+
- pip (Python package manager)

### 2. Quick Start with Docker

1. **Build and start all services:**
   ```sh
docker-compose up --build
```
2. Access the web frontend at [http://localhost:5000](http://localhost:5000)

### 3. Manual Setup (Without Docker)

#### a. Frontend (Flask)
```sh
cd frontend_flask
pip install -r requirements.txt
python app.py
```

#### b. Model Trainer
```sh
cd MFRL_Trainer
pip install -r requirements.txt
python app_mfrl_dense.py
```

#### c. Vulnerability Detector
```sh
cd Vulnerability_Detector
pip install -r requirements.txt
python app_vuln_types.py
```

#### d. Snippet Generator
```sh
cd Vuln_Snippet_Generator
pip install -r requirements.txt
python app.py
```

### 4. Datasets & Models
- Place your datasets in the `Testing Real Datasets/` or `Vuln_Snippet_Generator/Datasets/` folders.
- Pre-trained models are available in `Uploaded_Trained_Models/` and `MFRL_Trainer/Trained Models/`.

### 5. Customization
- You can train new models using your own datasets with the scripts in `MFRL_Trainer/`.
- Update the Flask frontend as needed in `frontend_flask/`.

## Contributing
Pull requests and issues are welcome! Please describe your changes clearly.

## License
This project is for research and educational purposes. See individual files for license details.

## Contact
For questions or support, please open an issue or contact the maintainer.
