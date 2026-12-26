"""Automated integration tests for EDUPREDICT modules, ML pipeline, DB CRUD, and Flask API."""

import io
import os
import tempfile
import unittest
import pandas as pd

from app import create_app
from ml.learning_gap import analyze_learning_gaps
from ml.predictor import predict_student_outcome
from ml.preprocessing import validate_and_prepare_dataset
from ml.recommender import generate_recommendations
from ml.simulator import run_what_if_simulation


class EduPredictIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.testing = True

    def setUp(self):
        self.client = self.app.test_client()

    def _login(self, username: str, password: str, role: str):
        return self.client.post(
            "/login",
            json={"username": username, "password": password, "role": role},
        )

    def test_ml_prediction_gaps_recommendations_and_simulator(self):
        inputs = {
            "previous_cgpa": 6.4,
            "attendance_percentage": 68.0,
            "internal_marks": 56.0,
            "study_hours": 1.5,
            "previous_performance": "Average",
        }
        pred = predict_student_outcome(inputs)
        self.assertIn("predicted_cgpa", pred)
        self.assertGreaterEqual(pred["predicted_cgpa"], 0.0)
        self.assertLessEqual(pred["predicted_cgpa"], 10.0)
        self.assertIn(pred["performance_category"], {"Excellent", "Good", "Average", "At Risk"})

        gaps = analyze_learning_gaps(inputs)
        self.assertEqual(len(gaps["ranked_gaps"]), 3)
        self.assertGreater(gaps["identified_count"], 0)
        self.assertIn("Subject-level gaps are not identified", gaps["scope_note"])

        recs = generate_recommendations(inputs, baseline_cgpa=pred["predicted_cgpa"])
        self.assertEqual(len(recs["recommendations"]), 3)
        self.assertIn("not guaranteed", recs["disclaimer"].lower())

        sim = run_what_if_simulation(
            original_inputs=inputs,
            simulated_attendance=92.0,
            simulated_internal_marks=85.0,
            simulated_study_hours=4.5,
        )
        self.assertGreater(sim["simulated_cgpa"], sim["original_cgpa"])
        self.assertEqual(sim["delta_cgpa"], round(sim["simulated_cgpa"] - sim["original_cgpa"], 2))

    def test_reject_final_marks_as_cgpa_target(self):
        df = pd.DataFrame(
            {
                "previous_cgpa": [7.5] * 40,
                "attendance_percentage": [85.0] * 40,
                "internal_marks": [78.0] * 40,
                "study_hours": [3.0] * 40,
                "previous_performance": ["Good"] * 40,
                "Final_Marks": [82.0] * 40,
            }
        )
        with self.assertRaises(ValueError) as ctx:
            validate_and_prepare_dataset(df, target_column="Final_Marks")
        self.assertIn("Final_Marks", str(ctx.exception))

        # Also reject a non-Final_Marks column whose values exceed 10.0
        df2 = df.rename(columns={"Final_Marks": "semester_score"})
        with self.assertRaises(ValueError) as ctx2:
            validate_and_prepare_dataset(df2, target_column="semester_score")
        self.assertIn("outside 0.0–10.0", str(ctx2.exception))

    def test_student_portal_api_and_validation(self):
        login_res = self._login("student", "student123", "student")
        self.assertEqual(login_res.status_code, 200)

        # Invalid input should return 400
        bad_res = self.client.post(
            "/api/student/predict",
            json={
                "student_id": "TEST99",
                "student_name": "Test User",
                "previous_cgpa": 12.5,
                "attendance_percentage": 80,
                "internal_marks": 75,
                "study_hours": 3,
                "previous_performance": "Good",
            },
        )
        self.assertEqual(bad_res.status_code, 400)

        # Valid prediction
        ok_res = self.client.post(
            "/api/student/predict",
            json={
                "student_id": "TEST_STU_01",
                "student_name": "Test Student",
                "previous_cgpa": 7.6,
                "attendance_percentage": 85,
                "internal_marks": 78,
                "study_hours": 3.5,
                "previous_performance": "Good",
            },
        )
        self.assertEqual(ok_res.status_code, 200)
        data = ok_res.get_json()
        self.assertTrue(data["success"])
        self.assertIn("learning_gaps", data)
        self.assertIn("recommendations", data)

        # Simulator endpoint
        sim_res = self.client.post(
            "/api/student/simulate",
            json={
                "student_id": "TEST_STU_01",
                "original": {
                    "previous_cgpa": 7.6,
                    "attendance_percentage": 85,
                    "internal_marks": 78,
                    "study_hours": 3.5,
                    "previous_performance": "Good",
                },
                "simulated": {
                    "attendance_percentage": 95,
                    "internal_marks": 90,
                    "study_hours": 5.0,
                },
            },
        )
        self.assertEqual(sim_res.status_code, 200)
        self.assertIn("simulation", sim_res.get_json())

        # Clean up test student using teacher login
        self._login("teacher", "teacher123", "teacher")
        del_res = self.client.delete("/api/teacher/student/TEST_STU_01")
        self.assertEqual(del_res.status_code, 200)

    def test_teacher_dashboard_crud_and_csv_inspect(self):
        login_res = self._login("teacher", "teacher123", "teacher")
        self.assertEqual(login_res.status_code, 200)

        overview = self.client.get("/api/teacher/overview")
        self.assertEqual(overview.status_code, 200)
        ov_data = overview.get_json()
        self.assertGreaterEqual(ov_data["analytics"]["total_students"], 8)

        # Create student via teacher endpoint
        create_res = self.client.post(
            "/api/teacher/student",
            json={
                "student_id": "CRUD901",
                "student_name": "CRUD Student",
                "department": "CSE",
                "semester": "S7",
                "previous_cgpa": 6.8,
                "attendance_percentage": 74,
                "internal_marks": 66,
                "study_hours": 2.5,
                "previous_performance": "Average",
            },
        )
        self.assertEqual(create_res.status_code, 200)

        # Read detail
        detail_res = self.client.get("/api/teacher/student/CRUD901")
        self.assertEqual(detail_res.status_code, 200)

        # Update student
        upd_res = self.client.put(
            "/api/teacher/student/CRUD901",
            json={
                "student_name": "CRUD Student Updated",
                "department": "CSE",
                "semester": "S8",
                "previous_cgpa": 7.1,
                "attendance_percentage": 82,
                "internal_marks": 72,
                "study_hours": 3.0,
                "previous_performance": "Good",
            },
        )
        self.assertEqual(upd_res.status_code, 200)

        # Inspect CSV upload
        csv_bytes = (
            b"prev_cgpa,att,internals,hrs,past_perf,Final_Marks\n"
            b"7.5,85,78,3.5,Good,82\n"
        )
        inspect_res = self.client.post(
            "/api/teacher/dataset/inspect",
            data={"file": (io.BytesIO(csv_bytes), "sample_check.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(inspect_res.status_code, 200)
        self.assertIn("Final_Marks", inspect_res.get_json()["columns"])

        # Delete CRUD student
        del_res = self.client.delete("/api/teacher/student/CRUD901")
        self.assertEqual(del_res.status_code, 200)

        sample_upload = os.path.join("data", "uploads", "sample_check.csv")
        if os.path.exists(sample_upload):
            os.remove(sample_upload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
