# Healthcare Management System API

This is a FastAPI-based backend for a hospital management system.

## Modules Included

1. **Authentication:** Role-based JWT authentication (Admin/Doctor).
2. **Doctors & Patients:** Full CRUD with role-based access constraints.
3. **Appointments:** Appointment scheduling with collision handling.
4. **Billing & Payments:**
   - **Billing Generation:** Doctors can generate bills (`POST /api/v1/billings/`) mapping to specific patients, themselves, and optionally an appointment.
   - **Auto-calculations:** `total_amount` is automatically summed up from `consultation_fee` and `additional_charges`.
   - **Payment Tracking:** Payment statuses (`pending`, `paid`, `cancelled`) and payment modes (`cash`, `card`, `upi`).
5. **Reporting:**
   - **Revenue Reports:** Admins/Doctors can request revenue aggregations (`GET /api/v1/reports/revenue`).
   - Calculates total revenue exclusively for `paid` bills within optional date filters.

## How to Test the Billing Flow

1. **Log in:** Call `POST /api/v1/auth/login` with admin credentials (`admin@example.com` / `adminpass`) and get the token.
2. **Create a Doctor & Patient:** Use the respective POST endpoints.
3. **Generate a Bill:** Call `POST /api/v1/billings/` passing `doctor_id`, `patient_id`, and `consultation_fee`.
4. **Mark as Paid:** Call `PATCH /api/v1/billings/{id}` to set `payment_status` to `"paid"`.
5. **View Revenue:** Call `GET /api/v1/reports/revenue` and specify the `doctor_id` to see the live calculated revenue.

## Running the Application
```bash
python -m uvicorn main:app --reload
```
Navigate to `http://localhost:8000/docs` to view the Swagger API documentation.
