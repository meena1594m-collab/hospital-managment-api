import httpx

# login as admin
with httpx.Client() as client:
    res = client.post("http://localhost:8000/api/v1/login", data={"username": "admin@example.com", "password": "adminpass"})
    token = res.json().get("access_token")
    print("Admin token:", token is not None)

    # create doctor
    headers = {"Authorization": f"Bearer {token}"}
    doc_data = {
        "name": "Dr. Test Request",
        "phone": "9999999999",
        "specialization": "Testing",
        "email": "testreq@example.com",
        "password": "testpassword"
    }
    doc_res = client.post("http://localhost:8000/api/v1/doctors", json=doc_data, headers=headers)
    print("Create doctor status:", doc_res.status_code, doc_res.text)
