# Secure HITAM - Verified Campus Safety Web App

This version includes:

- Same dark green UI
- App name: Secure HITAM
- Email verification for Student, Mentor, and Guard accounts
- Student email format rule: `rollno@hitam.org`
- Login blocked until email is verified
- Guard dashboard role check display
- Activity log removed from guard dashboard
- Gate pass request and mentor approval
- Visitor entry/exit system
- Emergency alert system
- Student complaint/problem reporting

## Demo Verified Accounts

These accounts are already verified:

| Role | Username | Password |
|---|---|---|
| Student | student | student |
| Mentor | mentor | mentor |
| Guard | guard | guard |
| Admin | admin | admin |
| Student | 23cse001 | hitam123 |
| Mentor | faculty01 | mentor123 |
| Guard | security01 | guard123 |

## Run

```bash
cd Secure_HITAM_Verified_App
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

## Gmail Verification Setup

Open `app.py` and replace:

```python
app.config["MAIL_USERNAME"] = "your_email@gmail.com"
app.config["MAIL_PASSWORD"] = "your_gmail_app_password"
app.config["MAIL_DEFAULT_SENDER"] = "your_email@gmail.com"
```

Use Gmail App Password, not normal Gmail password.

If Gmail is not configured, the app will show a local verification link after registration so you can test it.


## QR Gate Pass Flow

1. Student requests gate pass.
2. Mentor approves it.
3. QR code is generated automatically.
4. Student dashboard shows the QR.
5. Guard scans the QR using phone camera or opens Verify link.
6. Verification page shows whether the pass is valid.
