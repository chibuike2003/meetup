from flask import Flask, render_template, request, redirect, flash, url_for, session
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer as Serializer
import datetime

# --- 1. App Initialization & Configuration ---
app = Flask(__name__)
app.secret_key = 'meetup_secret_key'

# Database Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///meetup.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Email Configuration
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'collegiumunncourtesyportal@gmail.com'
app.config['MAIL_PASSWORD'] = 'fwbz fdyq vsav nsxz' 

# --- 2. Initialize Extensions ---
db = SQLAlchemy(app)
mail = Mail(app)

# --- 3. Security Utility Functions ---
def generate_reset_token(email):
    s = Serializer(app.secret_key)
    return s.dumps(email, salt='password-reset-salt')

def verify_reset_token(token, expiration=3600):
    s = Serializer(app.secret_key)
    try:
        email = s.loads(token, salt='password-reset-salt', max_age=expiration)
    except Exception:
        return None
    return email

# --- 4. Database Models (Placeholder) ---
# Your Admin and Meeting classes would go here...

# --- 5. Routes (Placeholder) ---
# Your @app.route functions would go here...
# 3. Database Models
class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(100))
    email = db.Column(db.String(120), unique=True)
    phone = db.Column(db.String(20))
    password = db.Column(db.String(200))

class Meeting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_name = db.Column(db.String(100), nullable=False)
    organization = db.Column(db.String(100), nullable=False)
    company_email = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=True)
    date_created = db.Column(db.DateTime, default=datetime.datetime.utcnow)

with app.app_context():
    db.create_all()

# 4. Helper Function: Send Email
def send_email(subject, recipient, body_html):
    try:
        msg = Message(subject, sender=app.config['MAIL_USERNAME'], recipients=[recipient])
        msg.html = body_html
        mail.send(msg)
    except Exception as e:
        print(f"Email failed to send: {e}")

# 5. Routes

@app.route('/')
def home():
    if 'admin_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'GET':
        return render_template('signup.html')

    if Admin.query.first():
        flash("Registration is closed. An admin account already exists.")
        return redirect(url_for('login'))

    data = request.form
    fullname = data.get('fullname')
    email = data.get('email')
    phone = data.get('phone')
    password = data.get('password')
    confirm_password = data.get('confirm_password')

    if not password or password != confirm_password:
        flash("Passwords do not match!")
        return redirect(url_for('signup'))

    hashed_pw = generate_password_hash(password)
    new_admin = Admin(fullname=fullname, email=email, phone=phone, password=hashed_pw)

    try:
        db.session.add(new_admin)
        db.session.commit()
        
        welcome_html = f"<h2>Welcome {fullname}</h2><p>Your admin account is ready.</p>"
        send_email("Account Created", email, welcome_html)
        
        flash("Account created! Please login.")
        return redirect(url_for('login'))
    except:
        db.session.rollback()
        flash("Email or phone already in use.")
        return redirect(url_for('signup'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')

    identifier = request.form.get('identifier')
    password = request.form.get('password')
    admin = Admin.query.filter((Admin.email == identifier) | (Admin.phone == identifier)).first()

    if admin and check_password_hash(admin.password, password):
        # Set Session Data
        session['admin_id'] = admin.id
        session['admin_name'] = admin.fullname
        
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        send_email("New Login Detected", admin.email, f"<p>Logged in at {now}</p>")
        return redirect(url_for('dashboard'))
    
    flash("Invalid credentials.")
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    # Authorization Guard
    if 'admin_id' not in session:
        flash("Please login first.")
        return redirect(url_for('login'))

    all_meetings = Meeting.query.order_by(Meeting.date_created.desc()).all()
    return render_template('dashboard.html', meetings=all_meetings, admin_name=session.get('admin_name'))

@app.route('/create_meeting', methods=['POST'])
def create_meeting():
    # Only logged-in admins can create meetings
    if 'admin_id' not in session:
        return redirect(url_for('login'))

    client_name = request.form.get('client_name')
    organization = request.form.get('organization')
    company_email = request.form.get('company_email')
    subject = request.form.get('subject')
    message_text = request.form.get('message')

    new_meeting = Meeting(
        client_name=client_name,
        organization=organization,
        company_email=company_email,
        subject=subject,
        message=message_text
    )
    
    try:
        db.session.add(new_meeting)
        db.session.commit()

        admin = Admin.query.first()
        admin_email = admin.email if admin else app.config['MAIL_USERNAME']

        # Notify Company
        company_html = f"<h3>Hello {organization}</h3><p>Meeting set: {subject}</p>"
        send_email(f"New Meeting: {subject}", company_email, company_html)
        
        # Notify Admin
        admin_html = f"<h3>Alert</h3><p>Meeting with {client_name} logged.</p>"
        send_email("Meeting Logged", admin_email, admin_html)

        flash("Meeting scheduled and emails sent!")
    except Exception as e:
        db.session.rollback()
        flash("Database Error.")
        
    return redirect(url_for('dashboard'))




# --- ROUTES ---

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'GET':
        return render_template('forgot_password.html')

    email = request.form.get('email')
    admin = Admin.query.filter_by(email=email).first()

    if admin:
        token = generate_reset_token(email)
        reset_url = url_for('reset_password', token=token, _external=True)
        
        reset_html = f"""
        <div style="font-family: sans-serif; padding: 20px; border: 1px solid #e2e8f0; border-radius: 10px;">
            <h2 style="color: #4f46e5;">Password Reset Request</h2>
            <p>Hello {admin.fullname},</p>
            <p>Click the button below to reset your password. This link expires in 1 hour.</p>
            <a href="{reset_url}" style="background-color: #4f46e5; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; display: inline-block;">Reset Password</a>
            <p>If the button doesn't work, copy and paste this link: {reset_url}</p>
        </div>
        """
        send_email("Reset Your Password", email, reset_html)
    
    flash("If that email is in our system, a reset link has been sent.")
    return redirect(url_for('login'))

@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    email = verify_reset_token(token)
    if not email:
        flash("The reset link is invalid or has expired.")
        return redirect(url_for('forgot_password'))

    if request.method == 'POST':
        new_password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if new_password != confirm_password:
            flash("Passwords do not match!")
            return render_template('reset_password.html')

        admin = Admin.query.filter_by(email=email).first()
        admin.password = generate_password_hash(new_password)
        db.session.commit()

        flash("Your password has been updated! Please login.")
        return redirect(url_for('login'))

    return render_template('reset_password.html')




@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully.")
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)