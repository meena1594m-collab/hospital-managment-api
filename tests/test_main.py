import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Base, get_db
from main import app
import models, auth, schemas

# Setup Test Database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_healthcare.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    
    # Create Admin User
    db = TestingSessionLocal()
    admin_user = models.User(
        email="admin@example.com",
        hashed_password=auth.get_password_hash("adminpass"),
        role=models.Role.admin
    )
    db.add(admin_user)
    db.commit()
    db.close()
    yield

def get_admin_token():
    response = client.post("/api/v1/login", data={"username": "admin@example.com", "password": "adminpass"})
    return response.json()["access_token"]

def test_signup_doctor():
    response = client.post(
        "/api/v1/signup",
        json={
            "name": "Dr. Test",
            "phone": "1234567890",
            "specialization": "General",
            "email": "doctor@example.com",
            "password": "doctorpass"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert "id" in data

def test_login_doctor():
    test_signup_doctor()
    response = client.post("/api/v1/login", data={"username": "doctor@example.com", "password": "doctorpass"})
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_admin_create_patient():
    admin_token = get_admin_token()
    doc_res = client.post(
        "/api/v1/doctors",
        json={
            "name": "Dr. Test 2",
            "phone": "0987654321",
            "specialization": "Cardiology",
            "email": "doc2@example.com",
            "password": "doc2password"
        },
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    doc_id = doc_res.json()["id"]

    response = client.post(
        "/api/v1/patients",
        json={
            "name": "Patient 1",
            "age": 30,
            "doctor_id": doc_id
        },
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert response.status_code == 201

def test_doctor_cannot_delete_patient():
    test_signup_doctor()
    doc_token = client.post("/api/v1/login", data={"username": "doctor@example.com", "password": "doctorpass"}).json()["access_token"]
    
    response = client.delete("/api/v1/patients/1", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 403

def test_appointments():
    admin_token = get_admin_token()
    doc_res = client.post(
        "/api/v1/doctors",
        json={"name": "Dr. Appt", "phone": "1122334455", "specialization": "Neuro", "email": "appt@example.com", "password": "apptpassword"},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    doc_id = doc_res.json()["id"]

    pat_res = client.post(
        "/api/v1/patients",
        json={"name": "Appt Patient", "age": 40, "doctor_id": doc_id},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    pat_id = pat_res.json()["id"]

    appt_res = client.post(
        "/api/v1/appointments",
        json={"doctor_id": doc_id, "patient_id": pat_id, "appointment_date": "2026-06-01T10:00:00Z"},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert appt_res.status_code == 201

    overlap_res = client.post(
        "/api/v1/appointments",
        json={"doctor_id": doc_id, "patient_id": pat_id, "appointment_date": "2026-06-01T10:30:00Z"},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert overlap_res.status_code == 400

    # Also test read appointments
    read_res = client.get("/api/v1/appointments", headers={"Authorization": f"Bearer {admin_token}"})
    assert read_res.status_code == 200
    assert read_res.json()["total_records"] == 1

def test_doctor_access_control():
    admin_token = get_admin_token()
    doc1_id = client.post("/api/v1/doctors", json={"name": "D1", "phone": "1111111111", "specialization": "S1", "email": "d1@x.com", "password": "password1"}, headers={"Authorization": f"Bearer {admin_token}"}).json()["id"]
    doc2_id = client.post("/api/v1/doctors", json={"name": "D2", "phone": "2222222222", "specialization": "S2", "email": "d2@x.com", "password": "password2"}, headers={"Authorization": f"Bearer {admin_token}"}).json()["id"]
    
    pat1_id = client.post("/api/v1/patients", json={"name": "P1", "age": 10, "doctor_id": doc1_id}, headers={"Authorization": f"Bearer {admin_token}"}).json()["id"]
    pat2_id = client.post("/api/v1/patients", json={"name": "P2", "age": 20, "doctor_id": doc2_id}, headers={"Authorization": f"Bearer {admin_token}"}).json()["id"]

    d1_token = client.post("/api/v1/login", data={"username": "d1@x.com", "password": "password1"}).json()["access_token"]
    
    assert client.get(f"/api/v1/patients/{pat1_id}", headers={"Authorization": f"Bearer {d1_token}"}).status_code == 200
    assert client.get(f"/api/v1/patients/{pat2_id}", headers={"Authorization": f"Bearer {d1_token}"}).status_code == 403

def test_updates_and_deletes():
    admin_token = get_admin_token()
    # create doc
    doc_res = client.post("/api/v1/doctors", json={"name": "U1", "phone": "1111111111", "specialization": "S1", "email": "u1@x.com", "password": "password1"}, headers={"Authorization": f"Bearer {admin_token}"})
    doc_id = doc_res.json()["id"]
    
    # update doc
    up_res = client.put(f"/api/v1/doctors/{doc_id}", json={"name": "U2", "phone": "2222222222", "specialization": "S2"}, headers={"Authorization": f"Bearer {admin_token}"})
    assert up_res.status_code == 200
    assert up_res.json()["name"] == "U2"
    
    # create pat
    pat_res = client.post("/api/v1/patients", json={"name": "P1", "age": 10, "doctor_id": doc_id}, headers={"Authorization": f"Bearer {admin_token}"})
    pat_id = pat_res.json()["id"]
    
    # update pat
    pat_up = client.put(f"/api/v1/patients/{pat_id}", json={"name": "P2", "age": 15}, headers={"Authorization": f"Bearer {admin_token}"})
    assert pat_up.status_code == 200
    
    # create appt
    appt_res = client.post("/api/v1/appointments", json={"doctor_id": doc_id, "patient_id": pat_id, "appointment_date": "2026-06-02T10:00:00Z"}, headers={"Authorization": f"Bearer {admin_token}"})
    appt_id = appt_res.json()["id"]
    
    # update appt
    appt_up = client.put(f"/api/v1/appointments/{appt_id}", json={"status": "completed"}, headers={"Authorization": f"Bearer {admin_token}"})
    assert appt_up.status_code == 200
    assert appt_up.json()["status"] == "completed"
    
    # delete appt
    assert client.delete(f"/api/v1/appointments/{appt_id}", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 204
    
    # delete pat
    assert client.delete(f"/api/v1/patients/{pat_id}", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 204
    
    # delete doc
    assert client.delete(f"/api/v1/doctors/{doc_id}", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 204
