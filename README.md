# EDUPREDICT — Student Academic Performance Prediction Using Machine Learning

**Project Group:** PG23CSB09  
**Institution:** LBS College of Engineering, Kasaragod  

EDUPREDICT is a full-stack academic analytics and prediction web application built with **Python Flask**, **Scikit-learn**, **XGBoost**, **SQLite**, **Bootstrap 5**, and **Chart.js**.

---

## Implemented Modules

1. **Student Portal (`templates/student_dashboard.html`, `routes/student_routes.py`)**
   - Validated input form for Student ID, Student Name, Previous Semester CGPA (0–10), Attendance Percentage (0–100), Internal Assessment Marks (0–100), Daily Study Hours (0–16), and Previous Academic Performance (`Excellent`, `Good`, `Average`, `Below Average`, `Poor`).
2. **Academic Performance Prediction (`ml/train_models.py`, `ml/predictor.py`, `ml/preprocessing.py`)**
   - Preprocessing pipeline with missing-value imputation (`SimpleImputer`) and categorical encoding (`OneHotEncoder`).
   - Trains both **Random Forest Regressor** and **XGBoost Regressor** on an identical 80/20 train/test split (`random_state=42`).
   - Evaluates both models using **MAE**, **RMSE**, and **R²**, automatically selects the better-performing model (lowest RMSE, tie-breaker highest R²), and persists the winning pipeline (`models/best_model.joblib`).
   - Displays predicted future CGPA and performance category (`Excellent` >= 8.5, `Good` 7.0–8.49, `Average` 5.5–6.99, `At Risk` < 5.5).
   - Includes **CSV Upload & Column Mapping** in the Teacher Dashboard with explicit validation rejecting `Final_Marks` or >10-scale columns as CGPA targets.
3. **Learning Gap Identification (`ml/learning_gap.py`)**
   - Compares Attendance %, Internal Assessment Marks, and Daily Study Hours against high-performing student benchmarks computed from the training split.
   - Ranks improvement areas using relative shortfall and model permutation feature importance.
   - Explicitly notes that subject-level gaps are not identified because subject-wise data is not included in the current features.
4. **Personalized Recommendation System (`ml/recommender.py`)**
   - Evaluates single-feature improvements through the trained ML model and ranks recommendations by estimated change in predicted CGPA (`Δ CGPA`), with a clear disclaimer that outputs are model-based estimates rather than guaranteed outcomes.
5. **What-If Academic Performance Simulator (`ml/simulator.py`)**
   - Interactive sliders for Attendance %, Internal Marks, and Daily Study Hours.
   - Sends original and adjusted values to the backend ML model and displays original vs simulated CGPA, difference, updated category, and comparison charts.
6. **Teacher / Admin Dashboard (`templates/teacher_dashboard.html`, `routes/teacher_routes.py`)**
   - Class KPIs, performance category distribution, student-wise predicted CGPA charts, attendance & internal marks overview, At-Risk student monitoring, student detail inspection, full SQLite CRUD (Add, View, Edit, Delete), model comparison metrics, and CSV dataset upload/retraining.
7. **SQLite Database (`database/db.py`, `database/init_db.py`)**
   - Stores user accounts, student profiles, academic records, prediction history, simulation runs, and model evaluation runs (`data/edupredict.db`).

---

## Project Structure

```text
EDUPREDICT/
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── database/
│   ├── __init__.py
│   ├── db.py
│   └── init_db.py
├── ml/
│   ├── __init__.py
│   ├── dataset_generator.py
│   ├── preprocessing.py
│   ├── train_models.py
│   ├── predictor.py
│   ├── learning_gap.py
│   ├── recommender.py
│   └── simulator.py
├── routes/
│   ├── __init__.py
│   ├── auth_routes.py
│   ├── student_routes.py
│   └── teacher_routes.py
├── static/
│   ├── css/styles.css
│   ├── js/{app.js,student.js,teacher.js}
│   └── vendor/{bootstrap.min.css,bootstrap.bundle.min.js,chart.umd.min.js}
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── student_dashboard.html
│   └── teacher_dashboard.html
└── tests/
    └── test_edupredict.py
```

---

## Quick Start (Windows / VS Code)

1. **Open the project folder** in VS Code (`c:\Users\kripa\Documents\EDUPREDICT`).
2. *(Optional)* Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
4. **Generate the synthetic demonstration dataset & train ML models:**
   ```powershell
   python -m ml.dataset_generator
   python -m ml.train_models
   ```
5. **Initialize the SQLite database & demonstration records:**
   ```powershell
   python -m database.init_db
   ```
6. **Run the Flask web server:**
   ```powershell
   python app.py
   ```
7. Open **http://127.0.0.1:5000** in your browser.

### Default Demonstration Accounts

| Role | Username | Password |
| :--- | :--- | :--- |
| Student | `student` | `student123` |
| Teacher / Admin | `teacher` | `teacher123` |

---

## Running Automated Tests

```powershell
python -m unittest tests/test_edupredict.py -v
```

---

## Known Limitations & Demonstration Mode

- **Synthetic Demonstration Dataset:** Because no verified real-world student CGPA dataset was available in the workspace, the default trained models use `data/synthetic_student_performance_demo.csv` (600 synthetic records). The UI displays a clear banner indicating Demonstration Mode. Synthetic metrics must not be presented as real-world student accuracy.
- **No Subject-Wise Analysis:** Learning gap identification operates across attendance, internal assessment marks, and daily study hours only, as subject-wise scores are not part of the input schema.
- **Custom Dataset Requirement:** To train on real institutional data via the Teacher Dashboard (**ML Models & Dataset** tab), the uploaded CSV must include a valid target CGPA column on a 0–10 scale (mapping `Final_Marks` or >10-scale marks as CGPA is intentionally blocked).
